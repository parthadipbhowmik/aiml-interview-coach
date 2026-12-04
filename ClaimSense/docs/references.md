# References extracted from course templates

Sources: `Pricing_Model_Template.pdf`, `SoW_Template.pdf`, `security-questionnaire.pdf`.

**Caution:** the templates use a different engagement (Forgepoint AI, Meridian Bank, dispute-resolution agent, Reg E 10-business-day clock, Type-A/Type-B triage, MCP, ServiceNow, core banking). Treat them as structure only. Replace every domain term with the ClaimSense equivalent. Their numbers are placeholders, not targets.

Note the milestone numbering clash: the SoW template uses M1-M4 (SoW+Architecture, Agent in CI, Access-controlled, Capstone). The ClaimSense brief uses M1-M5 over five weeks. The SoW should use the brief's numbering.

## 1. Term mapping (template to ClaimSense)

| Template | ClaimSense |
|---|---|
| Forgepoint AI (vendor) | My consultancy name (choose; not yet decided) |
| Meridian Bank (client) | Motor insurer (name TBD, synthetic) |
| Dispute-resolution agent, pilot | Claims adjudication co-pilot, pilot |
| Reg E 10-business-day clock | No equivalent given. Pick a claims SLA to state (for example, first decision within N minutes) |
| Type-A / Type-B triage | Four outcomes (approve / flag / route / deny) |
| Analyst | Licensed adjuster |
| Core banking, ServiceNow | Claims management, policy administration, document store |
| MCP + RBAC layer | Data-access service with auth (brief, M4) |
| 150-case golden set | 150-case eval suite (brief, M5) |

## 2. SoW template (two pages, brief M2 item 1)

Sections to fill: 1 Background & objectives (problem, who feels it, cost, hard constraint, no solution language) · 2 Scope & deliverables (deliverable / description / milestone) · 3 Acceptance criteria (criterion / metric / threshold / population, copied from M1 success criteria) · 4 Out of scope · 5 Timeline & milestones (target date, sign-off) · 6 Pricing & payment (model, pilot fee, outcome bonus, payment schedule such as 30/40/30) · 7 IP & licensing (ownership per artifact class: agents, prompts, fine-tunes/weights, embeddings/derived data) · 8 Data annex (data / where it lives / retention / deletion / subprocessors) · 9 Security & compliance · 10 Change control · 11 Assumptions & dependencies · 12 Exit & offboarding · 13 Signatures.

Reusable content:
- **Acceptance criteria shape** (template examples; replace the numbers with mine):
  - Auto-triage rate at a citation accuracy, on a golden set. The template uses ≥80% @ ≥95% on 150 cases. ClaimSense analogue: decision accuracy on the 150-case suite.
  - Agent-caused regulatory breaches = 0. ClaimSense analogue: cross-record leaks, or unconfirmed auto-decisions, = 0.
  - Error rate vs human baseline (template ≤2%).
  - Low-confidence cases routed to a human within a time bound (template <1 hour). ClaimSense analogue: flagged-claim escalation time and fraud routing accuracy.
- **Security boilerplate (SoW §9, reusable almost verbatim):** synthetic data only until a controls review passes · the agent acts under the end user's identity (OAuth2 on-behalf-of) · access scope enforced in the integration layer (RBAC), not the model · every action audited with the acting identity. This matches D-001 in `DECISIONS.md`.
- **Dependencies prompt:** access/data-access politics is named as the top risk. It belongs in the risk register and SoW §11.
- The SoW must also cover **IP and data-handling terms**, which brief M2 item 1 requires.

## 3. Pricing worksheet (brief M2 item 3)

Work top to bottom: cost first, then price. The price has to clear the cost.

1. **Estimate:** a table of milestone / T-shirt size / day range / risk multiplier / days (low, expected, high). Template examples: M = 8-12 days at ×1.2, L = 15-25 at ×1.5, XL = 30-50 at ×1.3. Then give a blended day rate and an estimated cost (low / expected / high).
2. **Access-politics buffer:** weeks of data-access or controls-review delay, and what they cost. The template calls this "the buffer juniors forget".
3. **Three models:**
   - T&M with a cap: bills hours up to a ceiling, risk shared, use when scope is fuzzy.
   - Fixed price: bills a scoped deliverable, vendor holds the risk, use when discovery was strong.
   - Outcome-based: bills a measurable result, risk shared and linked to results, use when the result is clean.
4. **Price the pilot four ways:** T&M-cap, fixed, outcome-based, and fixed floor plus outcome bonus. The floor-plus-bonus option is the template's suggestion for a nervous regulated client.
5. **Recommendation:** the chosen model, justified in the client's terms. Procurement gets a ceiling, the bonus is the board alignment story, and the floor protects against access delays.
6. **Margin check:** price − cost − access buffer = margin. Sanity-check against revenue per engineer of about $0.6-1.0M per year. If it can't clear cost + buffer + margin, scope smaller.

ClaimSense analogue for the outcome bonus: per claim first-passed within the SLA and confirmed by the adjuster (replaces "per dispute auto-resolved within Reg E").

## 4. Security questionnaire (15 items)

Format: in class, six of 15 are put to a named student, who answers as the vendor within two minutes. Passing means naming a **concrete control**. "We'll figure that out during the build" fails.

| # | Domain | Most relevant ClaimSense evidence |
|---|---|---|
| 1 | Data residency & segregation | AWS region choice, per-client isolation (decision pending) |
| 2 | Classification & minimization | Fields ingested per system, with a justification for each |
| 3 | Synthetic vs production data | Whole project is synthetic only (brief constraint 3) |
| 4 | Identity & agent authorization | The agent acts under the adjuster's identity, never its own broader one |
| 5 | Access control & least privilege | RBAC in code at the service boundary, before any agent (D-001), plus the two-user test |
| 6 | Auth & secrets management | AWS Secrets Manager, no keys in git or prompts (`.env` is gitignored) |
| 7 | Encryption | In transit and at rest on AWS, with key ownership stated |
| 8 | Audit logging | Audit record per call, granted or denied, with user/action/resource (M4) |
| 9 | Prompt injection & untrusted content | Injection eval family (M5), documents treated as data, no authority in documents |
| 10 | Model & output governance | Citations to retrieved clauses, typed output, source labelling (D-003) |
| 11 | Human-in-the-loop limits | Adjuster confirms every outcome (D-004), forced auto-decision eval family |
| 12 | SDLC & vulnerability management | CI with eval gate blocking image push, dependency scanning |
| 13 | Incident response & breach notification | Incident drill and report (M5), contractual notification window, named contact |
| 14 | Subprocessors & model providers | OpenAI and AWS, with each one's retention and training-use policy to be verified |
| 15 | Exit, deletion & IP | SoW §7 and §12, deletion of derived artefacts (embeddings, prompts) |

The domains most likely to be probed because they decide grades are 4, 5, 8, 9, 10 and 11, which map onto grading area D (trust boundary) and area E (evidence).

## 5. Where each reference lands

| Brief deliverable | Use |
|---|---|
| M1 success criteria (4 quantified) | SoW §3 table shape and example thresholds |
| M2 SoW | SoW template, §9 boilerplate |
| M2 pricing model | Pricing worksheet (all six sections) |
| M2 risk register | Access-politics, injection, model-outage risks seeded from the questionnaire |
| M4 / M5 trust boundary and evidence | Questionnaire items 4, 5, 8, 9, 11, 12 |
| Final observation document | Questionnaire as a self-check before submission |

## 6. Gaps the templates leave open (my decisions)

- Vendor and client names, and the SLA that replaces the Reg E clock.
- Day-rate, T-shirt sizing and access-delay assumptions. These are inputs I must estimate; none are provided.
- Whether to propose floor plus bonus for ClaimSense, or another model, based on how strong discovery turns out to be.
