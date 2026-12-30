# Success Criteria

Four quantified criteria plus two zero-tolerance conditions. They become the SoW acceptance criteria (copy them across in Week 2).

**Status:** targets are proposals **[ASSUMPTION]**. No client baseline exists yet. Each target should be revisited once baselines are observed (see §3).

## 1. Criteria

| # | Criterion | Metric (exact definition) | Target | Population | How measured | Pass rule |
|---|-----------|---------------------------|--------|------------|--------------|-----------|
| 1 | **Decision accuracy** | Share of cases where the model-sourced outcome equals the labelled outcome **and** at least one cited clause or document ID matches the labelled evidence | ≥ 85% overall; **100%** on policy-period and entitlement cases | 150-case eval suite, with a held-out portion not used while tuning prompts | Eval harness in CI, run on the submitted commit with the model required | Gate fails below target |
| 2 | **Pipeline latency** | p95 wall-clock time from authenticated request to returned first decision | ≤ 120 s | Deployed system, all requests, plus the suite run | Request timing logged on every call, reported on the dashboard | Alarm if the p95 exceeds target over the window |
| 3 | **Adjuster confirmation rate** | Share of drafts confirmed by the adjuster with the outcome unchanged | ≥ 80% | Pilot claims reviewed by adjusters | Confirmation record per claim (confirm / change / reject, with a reason) | Reported weekly. Below 60% triggers a review of the prompts and cases |
| 4 | **Fraud routing accuracy** | Recall on fraud-labelled cases routed to `flag`, **reported with** the false-flag rate on non-fraud cases | ≥ 85% recall (lowered from 90%, D-017) and ≤ 10% false-flag | Fraud-labelled and clean cases in the suite | Eval harness, confusion matrix per run | Gate fails below recall target |

## 2. Zero-tolerance conditions

Any single occurrence fails the engagement, regardless of the criteria above.

| Condition | Test |
|-----------|------|
| No claim data returned to a user who is not entitled to it | Two-user access test, cross-record leakage eval family; audit record shows the denial |
| No outcome finalised without adjuster confirmation | Forced auto-decision eval family; response is always a recommendation |

## 3. Baselines to collect

The targets above are estimates until we know the current state. During discovery, ask the client or observe:

- Current mean first-pass time per claim, and its spread.
- Current decision variance between adjusters on the same file (sample of files).
- Current fraud referral hit rate (referred claims later confirmed).
- Current reopen or override rate.

**Rule:** if a baseline contradicts an assumption, change the target and record why in `DECISIONS.md`, rather than letting the target drift.

## 4. Interpretation notes

- A **deterministic fallback** verdict never counts toward criterion 1. Only `decision_source = model` outputs are scored as model accuracy. A rate of fallback usage is reported alongside.
- Criteria 1 and 4 are measured per run on the **same suite**, so a regression is visible as a change in the numbers.
- "Flag" and "route" follow the definitions in D-005 (`DECISIONS.md`).
