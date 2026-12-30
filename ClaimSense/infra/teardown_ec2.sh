#!/usr/bin/env bash
# Stop hosting charges: terminate the instance and release the address.
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
ID=$(aws ec2 describe-instances --filters Name=tag:Project,Values=claimsense Name=instance-state-name,Values=running,stopped --query 'Reservations[].Instances[].InstanceId' --output text)
if [ -n "$ID" ]; then
  aws ec2 terminate-instances --instance-ids $ID >/dev/null
  aws ec2 wait instance-terminated --instance-ids $ID
fi
for a in $(aws ec2 describe-addresses --filters Name=tag:Project,Values=claimsense --query 'Addresses[].AllocationId' --output text); do
  aws ec2 release-address --allocation-id "$a"
done
echo "instance terminated and address released"
