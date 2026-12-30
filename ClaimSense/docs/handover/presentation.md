# ClaimSense: client presentation (15 minutes)

## 1. The problem
The adjuster is the integration layer across claims, policy and documents. Decisions vary and the reasons are not recorded. CLM-2024-2822: status says Active, the loss was 3 days after the term ended.

## 2. What we built
A first decision, its reasoning and the evidence, for the adjuster to confirm. Outcomes: approve, deny, flag (investigate), route (specialist or missing information).

## 3. The boundary that matters
Code decides who may see a claim, the dates and the money. A model reads wording and consistency. Code checks every quote the model cites against the source. If the check fails, a person gets the claim.

## 4. Live demo (about 6 minutes)
1. Sign in as adjuster_a, open CLM-2024-2822, get the recommendation: deny, CLS-PER-006.
2. Record the confirmation.
3. Run `scripts/two_user_test.py`: adjuster_b gets 403, no token gets 401, both audited.
4. Open a planted-instruction claim from the corpus and show the warning to the adjuster.
5. Run `scripts/ops_report.py`.

## 5. Evidence
See the table in the observation document. Say plainly which targets are met and which are not.

## 6. What is not ready
Fraud recall is below target, so this is not ready to triage fraud unaided. It is not hosted on AWS yet. All data is synthetic, and no client baseline exists.

## 7. Asks
A larger model on the project; permission for a container hosting service in AWS; real baselines; agreement on what `flag` and `route` mean.
