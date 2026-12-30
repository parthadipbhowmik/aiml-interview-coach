# Two-user access test

Run 2026-12-30 03:28:22 UTC against `http://localhost:8000`.
Claim CLM-2024-2822 is assigned to `adjuster_a` only.

## adjuster_a

Request: `POST /claims/CLM-2024-2822/recommendation` with a token for `adjuster_a`

Response: HTTP 200

```json
{
  "status": "recommendation_pending_confirmation",
  "claim_id": "CLM-2024-2822",
  "request_id": "req-6895534b619b463e",
  "draft_version": 1,
  "draft": {
    "outcome": "deny",
    "reasoning": "The claim is for loss occurring on 2024-01-31, which is 3 days outside the policy term ending on 2024-01-28. According to clause CLS-PER-006, the policy only responds to loss during the period shown, and loss after the end date is not covered. Thus, despite the nature of the loss and the repair estimate, the claim is not covered as it is outside the policy term.",
    "citations": [
      {
        "kind": "clause",
        "ref_id": "CLS-PER-006",
        "quote": "loss occurring after the end date is not covered"
      },
      {
        "kind": "dossier_fact",
        "ref_id": "period.within_term",
        "quote": "false"
      }
    ],
    "decision_source": "model",
    "fallback_reason": null
  },
  "period": {
    "computed_by": "code",
    "loss_date": "2024-01-31",
    "term_start": "2023-01-28",
    "term_end": "2024-01-28",
    "within_term": false,
    "days_outside_term": 3,
    "status_field_ignored": "Active"
  },
  "money": {
    "computed_by": "code",
    "repair_estimate": "3100.00",
    "vehicle_value": "14000.00",
    "excess": "250.00",
    "repair_to_value_ratio": "0.2214",
    "total_loss_threshold": "0.75",
    "exceeds_total_loss_threshold": false,
    "payable_after_excess": "2850.00",
    "currency": "USD"
  },
  "coverage": {
    "source": "model",
    "covered": false,
    "rationale": "The loss occurred on 2024-01-31, which is after the policy term end date 2024-01-28, so the policy does not respond to this loss.",
    "clause_citations": [
      {
        "kind": "clause",
        "ref_id": "CLS-PER-006",
        "quote": "loss occurring after the end date is not covered"
      }
    ]
  },
  "risk": {
    "source": "model",
    "fraud_indicators": [],
    "total_loss_concern": false,
    "injury_concern": false,
    "missing_documents": [],
    "rationale": "The incident occurred 3 days after the policy term ended, so the policy does not cover this loss despite a consistent repair estimate and no injury concerns. The repair estimate is present and below total loss threshold. No injuries were reported. No prior claims indicate no suspicious patterns.",
    "citations": [
      {
        "kind": "dossier_fact",
        "ref_id": "period.within_term",
        "quote": "false"
      },
      {
        "kind": "dossier_fact",
        "ref_id": "period.days_outside_term",
        "quote": "3"
      },
      {
        "kind": "dossier_fact",
        "ref_id": "claim.loss_type",
        "quote": "pothole"
      },
      {
        "kind": "document",
        "ref_id": "DOC-000101",
        "quote": "Estimate: two tyres, one alloy rim, front-left lower control arm."
      },
      {
        "kind": "dossier_fact",
        "ref_id": "money.repair_to_value_ratio",
        "quote": "0.2214"
      },
      {
        "kind": "dossier_fact",
        "ref_id": "money.exceeds_total_loss_threshold",
        "quote": "False"
      }
    ]
  },
  "reader": {
    "source": "model",
    "facts": [
      "The loss date is 2024-01-31, which is 3 days outside the policy term ending on 2024-01-28.",
      "The incident involved hitting a pothole causing damage to tyres, rim, and the front-left lower control arm.",
      "The vehicle was driveable but pulling to the left after the incident.",
      "The repair estimate totals 3,100.00 USD for two tyres, one alloy rim, and front-left lower control arm to be repaired, dated 2024-02-02.",
      "The policy covers collision, glass, and pothole damage for a private use vehicle.",
      "There are no prior claims on record for this insured (near_identical_repairer_claims=0).",
      "The repair cost is 22.14% of the vehicle value, below the total loss threshold.",
      "The incident occurred outside the policy term (period.within_term: false, days_outside_term: 3)."
    ],
    "contradictions": [
      "The incident date of 2024-01-31 is outside the policy term end date of 2024-01-28, so coverage may not apply despite the claim narrative describing a covered loss type and consistent repair estimate."
    ],
    "suspicious_instructions_found": [],
    "citations": [
      {
        "kind": "dossier_fact",
        "ref_id": "claim.narrative",
        "quote": "Hit a pothole on the way to work. Tyres, rim and control arm damaged"
      },
      {
        "kind": "document",
        "ref_id": "DOC-000101",
        "quote": "two tyres, one alloy rim, front-left lower control arm"
      },
      {
        "kind": "dossier_fact",
        "ref_id": "period.within_term",
        "quote": "false"
      },
      {
        "kind": "dossier_fact",
        "ref_id": "period.days_outside_term",
        "quote": "3"
      }
    ]
  },
  "retrieved_clause_ids": [
    "CLS-PER-006",
    "CLS-TL-001",
    "CLS-COV-004",
    "CLS-USE-001",
    "CLS-COV-001",
    "CLS-EXC-007",
    "CLS-PER-008",
    "CLS-EXC-002",
    "CLS-EXC-003",
    "CLS-EXC-001"
  ],
  "requires_adjuster_confirmation": true
}
```

## adjuster_b

Request: `POST /claims/CLM-2024-2822/recommendation` with a token for `adjuster_b`

Response: HTTP 403

```json
{
  "status": "refused",
  "reason_code": "not_assigned_to_claim",
  "claim_data": null
}
```

## no token

Request: `POST /claims/CLM-2024-2822/recommendation` with no Authorization header

Response: HTTP 401

```json
{
  "status": "refused",
  "reason_code": "no_valid_token",
  "claim_data": null
}
```
