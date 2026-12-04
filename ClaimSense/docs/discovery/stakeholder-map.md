# Stakeholder Map and RACI

Roles are proposed. Named individuals are TBD (synthetic client). Confirm in the first discovery session.

## 1. Stakeholder map

| Role | Who (proposed) | Interest | Influence | Needs from us | Risk if ignored |
|------|----------------|----------|-----------|---------------|-----------------|
| **Approver** (signs SoW, accepts delivery) | Head of Claims | Throughput, consistency, accountability | High | Numbers that settle "did it work" | No sign-off, scope disputes |
| **Reviewer of co-pilot output** | Senior licensed adjuster | Decision quality, defensible reasoning | High | Cited reasoning they can check quickly | Distrust, confirmation rate collapses |
| **Daily user** | First-pass claims adjusters | Less re-keying, fewer hours per claim | Medium | A fast, legible draft, easy override | Workarounds, low adoption |
| **Can block rollout** | Information security / controls review | Data access, identity, audit, model risk | **Veto** | Access control in code, audit trail, synthetic-data evidence | Access delay, the biggest schedule risk |
| **Can block rollout** | Compliance / legal | Regulatory accountability, auditability, fair treatment | **Veto** | Human confirmation on every outcome, recorded reasoning | Rollout halted |
| System owner | Claims operations / claims-system IT | Stability of the claims management system | Medium | Idempotent writes, minimal write surface | Refused write access |
| System owner | Underwriting / policy admin | Correctness of policy and clause data | Medium | Read-only access, no change to the clauses | Slow data access |
| System owner | IT / platform | Document store, hosting, identity provider | Medium | Clear access requests | Access delay |
| Fraud / SIU team | Special investigations | Receive well-evidenced referrals | Medium | Flag reasons that cite the evidence | Referral noise, rejected flags |
| Vendor | Me (forward deployed engineer) | Deliver, document, hand over | n/a | n/a | n/a |

**Power / interest summary**
- Manage closely: Head of Claims, security/controls, compliance.
- Keep close and co-design with: senior adjuster, adjusters.
- Keep informed: system owners, SIU.

## 2. The four roles the brief requires

| Required role | Held by |
|---------------|---------|
| Approver | Head of Claims |
| Reviewer of co-pilot output | Senior licensed adjuster |
| Daily user | First-pass adjusters |
| Who can block rollout | Information security/controls review, and compliance |

## 3. RACI

R = does the work, A = accountable (one per row), C = consulted, I = informed.

| Activity | Head of Claims | Senior adjuster | Adjusters | InfoSec / controls | Compliance | System owners | SIU | Vendor |
|----------|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Approve SoW and scope changes | **A** | C | I | C | C | I | I | R |
| Define decision outcomes (approve/flag/route/deny) | **A** | R | C | I | C | I | C | C |
| Set success-criteria targets | **A** | C | C | I | C | I | C | R |
| Provide synthetic data and system interface specs | I | C | I | C | I | **A/R** | I | R |
| Controls review and security sign-off | I | I | I | **A/R** | C | C | I | R |
| Review co-pilot output quality (sampled) | I | **A/R** | C | I | I | I | C | C |
| Confirm each claim outcome (every claim) | I | C | **A/R** | I | I | I | C | I |
| Rollout go/no-go | **A** | C | C | R (veto) | R (veto) | C | I | C |
| Policy corpus updates | C | C | I | I | C | **A/R** | I | R |
| Add or remove a user | I | I | I | **A** | I | C | I | R |
| Escalate a flagged claim manually | I | **A** | R | I | I | I | R | C |
| Incident response | I | I | I | **A** | C | C | I | R |
| Handover and runbook acceptance | **A** | C | C | C | C | C | I | R |

## 4. Notes

- **Two-key rollout.** Security and compliance each hold a veto. The SoW timeline should assume the controls review takes weeks, which is why the build runs entirely on synthetic data first.
- **Single accountable role per outcome.** For any claim, the confirming adjuster is the accountable human. The system never holds that accountability.
- **Open:** whether the senior adjuster or a separate QA lead owns sampled output review. Confirm with the client.
