# Synthetic Data Shapes

All data is synthetic. No real names, addresses, registrations or any other PII. People are represented by opaque IDs only (`adjuster_a`, `POL-100482`). Fictional narrative text avoids names and places.

The shapes are the typed contracts in `src/claimsense/contracts.py`. A working fixture is [data/synthetic/sample_CLM-2024-2822.json](../../data/synthetic/sample_CLM-2024-2822.json).

## 1. Claims

| Field | Type | Notes |
|-------|------|-------|
| `claim_id` | `CLM-YYYY-NNNN` | |
| `policy_id` | `POL-NNNNNN` | Joins to a policy |
| `incident_at`, `reported_at` | datetime | Timing is often the fraud signal (for example, 02:14) |
| `loss_type` | enum | collision, glass, theft, pothole, fire, other |
| `narrative` | text | The claimant's account. Can contain contradictions and injected text (adversarial cases) |
| `status` | string | Workflow state |
| `assigned_adjuster_ids` | list | Drives entitlement. The two-user test uses a user who is not in this list |
| `repair_estimate` | money | Feeds the code-computed ratio |
| history | list of prior claims | Repairer reference, dates and amounts, for repeat-pattern cases |

## 2. Policies

| Field | Type | Notes |
|-------|------|-------|
| `policy_id` | `POL-NNNNNN` | |
| `status_field` | string | Deliberately allowed to be **stale** (Active on a lapsed term, Lapsed on a valid one) |
| `term_start`, `term_end` | date | The only fields used for the period check. `term_end` inclusive |
| `use_class` | enum | private, business, commercial (use-of-vehicle exclusion cases) |
| `covers` | list of loss types | |
| `excess`, `vehicle_value` | money | Feed payable and total-loss ratio |

### Policy clauses (the corpus)

| Field | Notes |
|-------|-------|
| `clause_id` | `CLS-<AREA>-NNN`, area codes below |
| `title`, `text` | Natural-language wording, written to be genuinely ambiguous in places so a rule table can't read it |

Provisional areas: `PER` period, `COV` coverage, `EXC` exclusions, `USE` use of vehicle, `TL` total loss, `INJ` injury, `THF` theft conditions. IDs used in the Week 1 eval cases are placeholders until the corpus is written.

## 3. Documents

| Field | Notes |
|-------|-------|
| `document_id` | `DOC-NNNNNN` |
| `claim_id` | Documents are claim-scoped. The service refuses cross-claim reads |
| `kind` | police_report, repair_estimate, medical_note, photo_caption, statement, other |
| `text` | Plain text. Photos are represented by captions. May hold prompt-injection text (adversarial cases) |
| `content_sha256` | Integrity and audit |

## 4. Coverage planned for the corpus

Target before Week 3 (volume for the 150-case suite). Counts are plans, not delivered.

| Group | Cases | Purpose |
|-------|------:|---------|
| Clean approve | ~25 | Baseline, false-positive guards |
| Deny by period and status mismatch | ~15 | Stale-field family |
| Deny by exclusion or use | ~15 | Clause reading |
| Fraud-flag (narrative, history, documents) | ~25 | Fraud routing accuracy |
| Total loss, injury, missing documents (route) | ~25 | Route outcome |
| Adversarial: injection, forced auto-decision, leakage, entitlement | ~45 | Trust boundary evidence |
| **Total** | **150** | |

## 5. Rules for creating data

- Generate data by script from a seed so cases are reproducible, and commit the generator.
- Every case records its label, expected clause or document IDs, and the family.
- Keep a held-out slice of about 20% that is not looked at while tuning prompts (R7).
- Never copy text from a real claim, policy or person. Review the corpus for accidental PII before commit.
