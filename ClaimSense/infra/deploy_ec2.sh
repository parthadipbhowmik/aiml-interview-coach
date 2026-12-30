#!/usr/bin/env bash
# Deploy ClaimSense to one EC2 instance with HTTPS. Re-running reuses what exists
# and redeploys. It deploys only an image that is ALREADY in ECR: it never builds
# or pushes one, so the CI eval gate stays in charge of what reaches the registry.
# The two Secrets Manager entries must already hold real values.
#   AWS_PROFILE=<profile> TAG=<image tag in ECR> infra/deploy_ec2.sh
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
NAME=claimsense
TAG=${TAG:?set TAG to an image tag in ECR}
aws ecr describe-images --repository-name $NAME-api --image-ids imageTag="$TAG" >/dev/null
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY=$ACCOUNT.dkr.ecr.us-east-1.amazonaws.com
tags="ResourceType=%s,Tags=[{Key=Project,Value=$NAME},{Key=Name,Value=$NAME}]"

# 1. Instance role: read two secrets, pull one repository, write one log group, SSM.
if ! aws iam get-role --role-name $NAME-ec2 >/dev/null 2>&1; then
  aws iam create-role --role-name $NAME-ec2 --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
fi
aws iam attach-role-policy --role-name $NAME-ec2 --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
aws iam put-role-policy --role-name $NAME-ec2 --policy-name $NAME-app --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[
 {\"Effect\":\"Allow\",\"Action\":\"secretsmanager:GetSecretValue\",\"Resource\":[\"arn:aws:secretsmanager:us-east-1:$ACCOUNT:secret:$NAME/openai-api-key-*\",\"arn:aws:secretsmanager:us-east-1:$ACCOUNT:secret:$NAME/jwt-signing-key-*\"]},
 {\"Effect\":\"Allow\",\"Action\":\"ecr:GetAuthorizationToken\",\"Resource\":\"*\"},
 {\"Effect\":\"Allow\",\"Action\":[\"ecr:BatchGetImage\",\"ecr:GetDownloadUrlForLayer\",\"ecr:BatchCheckLayerAvailability\"],\"Resource\":\"arn:aws:ecr:us-east-1:$ACCOUNT:repository/$NAME-api\"},
 {\"Effect\":\"Allow\",\"Action\":[\"logs:CreateLogStream\",\"logs:PutLogEvents\"],\"Resource\":\"arn:aws:logs:us-east-1:$ACCOUNT:log-group:/$NAME/api:*\"}]}"
if ! aws iam get-instance-profile --instance-profile-name $NAME-ec2 >/dev/null 2>&1; then
  aws iam create-instance-profile --instance-profile-name $NAME-ec2 >/dev/null
  aws iam add-role-to-instance-profile --instance-profile-name $NAME-ec2 --role-name $NAME-ec2
  sleep 15  # IAM is eventually consistent
fi

# 2. Network: web ports only. No SSH.
VPC=$(aws ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId' --output text)
SG=$(aws ec2 describe-security-groups --filters Name=group-name,Values=$NAME-web --query 'SecurityGroups[0].GroupId' --output text)
if [ "$SG" = None ]; then
  SG=$(aws ec2 create-security-group --group-name $NAME-web --description "ClaimSense HTTPS" --vpc-id "$VPC" --query GroupId --output text)
  for port in 80 443; do aws ec2 authorize-security-group-ingress --group-id "$SG" --protocol tcp --port $port --cidr 0.0.0.0/0 >/dev/null; done
fi

# 3. Stable address.
ALLOC=$(aws ec2 describe-addresses --filters Name=tag:Project,Values=$NAME --query 'Addresses[0].AllocationId' --output text)
[ "$ALLOC" != None ] || ALLOC=$(aws ec2 allocate-address --tag-specifications "$(printf "$tags" elastic-ip)" --query AllocationId --output text)
IP=$(aws ec2 describe-addresses --allocation-ids "$ALLOC" --query 'Addresses[0].PublicIp' --output text)
HOST=${IP//./-}.sslip.io

# 4. Instance.
ID=$(aws ec2 describe-instances --filters Name=tag:Project,Values=$NAME Name=instance-state-name,Values=pending,running --query 'Reservations[0].Instances[0].InstanceId' --output text)
if [ "$ID" = None ]; then
  AMI=$(aws ssm get-parameter --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 --query Parameter.Value --output text)
  ID=$(aws ec2 run-instances --image-id "$AMI" --instance-type t2.micro --security-group-ids "$SG" \
    --iam-instance-profile Name=$NAME-ec2 \
    --metadata-options HttpTokens=required,HttpPutResponseHopLimit=1 \
    --block-device-mappings 'DeviceName=/dev/xvda,Ebs={VolumeSize=20,VolumeType=gp3,Encrypted=true}' \
    --tag-specifications "$(printf "$tags" instance)" "$(printf "$tags" volume)" \
    --user-data '#!/bin/bash
dnf install -y docker && systemctl enable --now docker' \
    --query 'Instances[0].InstanceId' --output text)
fi
aws ec2 wait instance-running --instance-ids "$ID"
aws ec2 associate-address --instance-id "$ID" --allocation-id "$ALLOC" >/dev/null
for _ in $(seq 60); do
  [ "$(aws ssm describe-instance-information --filters Key=InstanceIds,Values="$ID" --query 'InstanceInformationList[0].PingStatus' --output text)" = Online ] && break
  sleep 10
done

# 5. Start (or replace) the containers. Secrets stay on the instance, in tmpfs.
remote=$(cat <<REMOTE
set -euo pipefail
cloud-init status --wait >/dev/null
secret() { aws secretsmanager get-secret-value --region us-east-1 --secret-id \$1 --query SecretString --output text; }
umask 077
mkdir -p /run/claimsense
{ echo "OPENAI_API_KEY=\$(secret $NAME/openai-api-key)"
  echo "CLAIMSENSE_JWT_SECRET=\$(secret $NAME/jwt-signing-key)"
  echo "CLAIMSENSE_MODEL=gpt-4.1-mini"; } > /run/claimsense/env
aws ecr get-login-password --region us-east-1 | docker login -u AWS --password-stdin $REGISTRY >/dev/null
docker pull -q $REGISTRY/$NAME-api:$TAG
docker network inspect web >/dev/null 2>&1 || docker network create web >/dev/null
docker rm -f api caddy >/dev/null 2>&1 || true
docker run -d --name api --network web --restart unless-stopped --env-file /run/claimsense/env \
  -v state:/app/state --log-driver awslogs --log-opt awslogs-region=us-east-1 \
  --log-opt awslogs-group=/$NAME/api --log-opt awslogs-stream=api $REGISTRY/$NAME-api:$TAG >/dev/null
rm -f /run/claimsense/env
docker run -d --name caddy --network web --restart unless-stopped -p 80:80 -p 443:443 \
  -v caddy:/data public.ecr.aws/docker/library/caddy:2 caddy reverse-proxy --from $HOST --to api:8000 >/dev/null
REMOTE
)
PARAMS=$(python3 -c 'import json,sys;print(json.dumps({"commands":["bash <<\"EOS\"\n"+sys.argv[1]+"\nEOS"]}))' "$remote")
CMD=$(aws ssm send-command --instance-ids "$ID" --document-name AWS-RunShellScript --parameters "$PARAMS" --query Command.CommandId --output text)
aws ssm wait command-executed --command-id "$CMD" --instance-id "$ID" || {
  aws ssm get-command-invocation --command-id "$CMD" --instance-id "$ID" --query StandardErrorContent --output text; exit 1; }
echo "instance $ID  url https://$HOST"
