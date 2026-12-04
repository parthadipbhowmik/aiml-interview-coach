# Pricing Model

Version v0.1 draft, 2026-12-04. Follows the course worksheet: cost first, then price. **Every number is an assumption**, listed in §7 so it can be challenged.

## 1. Estimate (cost basis)

Low = bottom of the day range, no risk uplift. Expected = midpoint × risk. High = top of range × risk.

| Work item | Size | Day range | Risk × | Low | Expected | High |
|-----------|:----:|:---------:|:------:|----:|---------:|-----:|
| Discovery, SoW and design documents | S | 4–6 | 1.1 | 4.0 | 5.5 | 6.6 |
| Deterministic spine (entitlement, dates, money) | S | 2–3 | 1.2 | 2.0 | 3.0 | 3.6 |
| Synthetic data, clause corpus, retrieval | M | 3–5 | 1.3 | 3.0 | 5.2 | 6.5 |
| Four agents, typed outputs, orchestrator | M | 4–6 | 1.5 | 4.0 | 7.5 | 9.0 |
| Data-access service, auth, audit | M | 3–5 | 1.5 | 3.0 | 6.0 | 7.5 |
| Eval suite (150) and CI gate | L | 5–8 | 1.3 | 5.0 | 8.45 | 10.4 |
| AWS deploy, observability, incident drill | M | 4–6 | 1.4 | 4.0 | 7.0 | 8.4 |
| Frontend | S | 2–4 | 1.2 | 2.0 | 3.6 | 4.8 |
| Runbook, demo, handover | S | 2–3 | 1.1 | 2.0 | 2.75 | 3.3 |
| **Total person-days** | | | | **29.0** | **49.0** | **60.1** |

Risk multipliers are highest where the work is least certain: the agents (model behaviour) and the access layer (client controls).

**Blended day rate (cost):** $800 per person-day.

| | Low | Expected | High |
|---|---:|---:|---:|
| Labour (days × $800) | $23,200 | $39,200 | $48,080 |
| Cloud and model usage (AWS + OpenAI, pilot) | $1,500 | $1,500 | $1,500 |
| **Estimated cost before access buffer** | **$24,700** | **$40,700** | **$49,580** |

## 2. Access-politics buffer

Access and controls review is the top risk. Assumption: two weeks of delay on data-access or controls review, during which the two-person pod runs at half productivity (waiting, rework, workarounds):

2 people × 10 days × 50% = **10 person-days × $800 = $8,000**

Applies to the expected and high cases, not the low case.

| | Expected | High |
|---|---:|---:|
| Cost + access buffer | **$48,700** | **$57,580** |

## 3. The three pricing models

| Model | You bill on | Risk sits with | When to pick it |
|-------|-------------|----------------|-----------------|
| T&M with a cap | Hours, ceiling-bounded | Shared | Scope still fuzzy |
| Fixed price | A scoped deliverable | Vendor | Discovery was strong |
| Outcome-based | A business result | Shared, results-linked | The result is clean and measurable |

## 4. Price the pilot four ways

Bill rate assumption: $1,600 per person-day (2.0× cost).

| Model | Number | Notes |
|-------|-------:|-------|
| T&M with cap | $78,400 expected (49 d × $1,600); **cap $96,000** (60 d) | Client pays for time used. Cap equals the high case |
| Fixed price | **$84,000** | High-case cost $57,580 ÷ 0.70 (30% margin even in the high case). Margin at expected cost is 42%. Vendor carries all overrun |
| Outcome-based only | **$30 per confirmed claim, max $60,000** (2,000 claims) | At an 80% confirmation rate the revenue is $48,000, **below** expected cost $48,700. Rejected |
| Fixed floor + outcome bonus | **$60,000 floor + $12 per confirmed, in-SLA claim up to 2,000 ($24,000) = $84,000 ceiling** | Floor covers the high-case cost of $57,580 |

Bonus arithmetic at an 80% hit rate: 1,600 × $12 = $19,200, so total $79,200.

## 5. Recommendation

**Chosen model: fixed floor plus outcome bonus.**

- **Procurement** gets a hard ceiling of $84,000 and a defined floor.
- **The board** gets the alignment story: the bonus is paid only for claims the adjuster confirmed unchanged within the latency target, which is the exact result the client says it wants.
- **The floor** covers our high-case cost, so the access politics that I can't control don't put the engagement under water.
- It is chosen over fixed price because discovery was not complete (no baselines yet), so we shouldn't carry all the risk. It is chosen over outcome-only because the maths shows outcome-only loses money at a normal confirmation rate.

## 6. Margin check

| Case | Revenue | Cost + buffer | Margin | Margin % |
|------|--------:|--------------:|-------:|---------:|
| Floor only, expected cost | $60,000 | $48,700 | $11,300 | 19% |
| Floor only, high cost | $60,000 | $57,580 | $2,420 | 4% |
| Ceiling, expected cost | $84,000 | $48,700 | $35,300 | 42% |
| 80% bonus, expected cost | $79,200 | $48,700 | $30,500 | 39% |

**Revenue-per-engineer sanity check:** $84,000 ÷ 2 engineers over 5 weeks, annualised (× 52/5) ≈ **$437k per engineer per year**. That is **below** the $0.6–1.0M benchmark. Reading: the pilot clears cost, buffer and a positive margin, but it is priced as an entry to a production phase, not as a profit centre. To close the gap, either raise the bill rate or scope smaller (for example, drop the frontend polish and the incident drill extras). I have not done either, because the real question is what this client will bear.

## 7. Assumptions (all challengeable)

| # | Assumption | Value |
|---|------------|-------|
| 1 | Team | Two engineers for five weeks (50 person-days capacity). The expected case uses 49, so there is no slack at expected and the high case (60.1) overruns capacity, which the floor and the cap are meant to absorb |
| 2 | Blended cost rate | $800 per person-day |
| 3 | Bill rate | $1,600 per person-day |
| 4 | Cloud and model usage | $1,500 total for the pilot |
| 5 | Access delay | 2 weeks, at 50% productivity |
| 6 | Pilot claim volume | Up to 2,000 claims reach adjusters during the pilot window |
| 7 | Confirmation rate | 80% at target |
| 8 | Day ranges and risk multipliers | Judgment, not history. Re-estimate after the Week 3 build |
