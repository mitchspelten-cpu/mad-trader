# Task 005 | Independent deterministic risk controller

Local branch `task-005-risk-controller` starts at reviewed commit `aa0fdb3ca10b1bbb0dd109fdfbec1cdd11661c80`. This offline exercise authorizes synthetic intents and then releases their reservations. The harness produces **zero orders and zero fills**. The settings below are illustrative test policies with no investment recommendation or performance claim.

## Reproduce from the repository root

Use the [Python 3.12 environment](TASK_002_REPORT.md) with standard-library SQLite and system America/New_York timezone data. No installation, account, credential or external service is required.

```sh
python -B -m mad_trader risk | python -m json.tool
python -B -m mad_trader portfolio
python -B -m mad_trader market-data
python -B -m mad_trader
python -B -m unittest discover -s tests -p test_risk_controller.py
python -B -m unittest discover -s tests -p test_dividend_evidence.py
python -B -m unittest discover -s tests
```

The risk command creates a temporary database, writes its evidence, restarts the controller against that file and emits a JSON report. It removes the temporary database at exit. Use a persistent ledger path when inspecting a journal across processes. Monetary metrics are exact rational strings in USD. For example, `8/25` means USD 0.32. Times are UTC.

## Version 1 operator profiles

| Portfolio | Single instrument | Gross exposure | Trade risk | Session loss | Entries |
|---|---:|---:|---:|---:|---:|
| Conservative | 10% | 40% | 0.50% | 1.0% | 3 |
| Balanced | 20% | 70% | 1.00% | 2.0% | 6 |
| Aggressive | 30% | 90% | 2.00% | 4.0% | 12 |
| Consensus | 15% | 60% | 0.75% | 1.5% | 5 |

Ratios use integer basis points. The operator fixes an ID, version, restrictions and canonical SHA-256 per profile at run registration. The four registered profiles are immutable. Changing them requires separate approval and a new experiment. No proposal field can override them. The instrument universe is the intersection of the opening book, effective listings and policy permissions. Only long-only USD stocks and nonleveraged ETFs are eligible.

### Limit arithmetic and assumptions

1. **Time and price evidence.** The trusted caller injects a monotonic simulation clock. Use the exchange-local session date, inclusive open and exclusive close with optional delay and early cutoff in seconds. Both offsets default to zero. Check the latest completed five-minute raw bar, its availability, revision, sealed release and relevant actions. The default maximum age is 60 seconds from bar end, inclusive, subject to the provider's own freshness rules. Unknown sessions and missing marks block authority.
2. **Opening equity.** Reconstruct the verified journal before the first session transaction, including initial capital when opened exactly at the session open. Mark it at the opening instant. A book initialized later or an overnight holding without a valid opening mark has no verified baseline. Block entries. Use the lesser of verified opening and current marked equity as the entry risk base. No intraday gains can raise that base.
3. **Bounds and cash.** Require positive exact quantity and price, a maximum fee and an entry stop strictly below both mark and price bound. The limit is a maximum buy price or minimum reduction price. The default maximum fee is 1% of bounded notional. Reserve quantity times the buy limit plus the declared fee, rounded up to whole cents. Existing holds are already excluded from available funds. The optional cash buffer uses the entry risk base and defaults to zero. No leverage, negative balances or uncovered sales are permitted.
4. **Post-entry concentration and exposure.** Value added shares at the greater of limit and mark. Add existing marked holdings and pending purchases for the instrument and the portfolio respectively. Compare each total to its profile fraction of the entry base reduced by the proposed fee and adverse price difference above the mark. This deliberately conservative test gives no credit for a favorable entry or a pending sale. Limits allow equality.
5. **Trade risk.** Planned loss equals shares times (maximum entry price minus stop), plus the declared fee and 1% of bounded notional as the default adverse gap allowance. Compare with the profile trade fraction of the entry base. A protective stop is a proposal requirement. No stop order is placed and an actual gap could exceed the estimate.
6. **Session risk.** Session budget equals verified opening equity times the daily loss fraction. Track the largest of zero, prior recorded usage, opening equity less current equity, and gross realized loss increments plus current underwater position shortfalls. Do not separately subtract fees already in basis or proceeds. Imported holdings lack verified executable protection, so count their full remaining marked value as open downside. Remaining capacity is the nonnegative budget less usage, open downside and outstanding entry risk. Do not count cash reservations as additional losses. Capacities are sampled on evaluations. There is no continuous market monitor.
7. **Frequency and pending work.** Count distinct imported buy reservations with postings in the session and every successful entry authorization, including expired and canceled grants. Never count the later dry consumption again. A new exchange day starts a separate count. One pending permit per portfolio protects the exact state binding. A second request is still evaluated for aggregate violations, including pending exposure and risk. Independent portfolios can each hold one permit.
8. **Reduce-only.** Require current evidence, a positive minimum price, bounded fees, an active session, sufficient unreserved shares and a valid stop generation. Exempt genuine reductions from entry-only budget, stop-distance, frequency and concentration checks. They cannot overdraw shares or bypass a master halt.

## Authority, audit and failure handling

The [implementation](mad_trader/risk/controller.py) and [transaction design](ARCHITECTURE.md) separate typed proposal data, risk evaluation, accounting holds and the dry harness. SQLite serializes competing writers with an immediate transaction. The risk journal records proposed and terminal outcomes, reason codes, explanations, applicable policy, time, ledger version, available evidence and exact metrics. A veto or evidence block creates no permit or new reservation. The policy snapshot and verified chain reconstruct active permissions after restart.

An approval binds the complete proposal and intent ID, experiment, portfolio, symbol ID, direction, quantity, price, fee, stop, reservation, policy hash, post-reservation state sequence and digest, market fingerprint, issue time, exclusive expiry and generation. Permits expire after 30 seconds by default or earlier at the policy session cutoff. An ID is a lookup key, never authority by itself. A caller-supplied object from the original Authorization contract is rejected.

The coordinator validates persisted bindings before consuming or canceling. Expired and invalidated holds are released transactionally on the next relevant operation or explicit clock sweep. Consuming releases the hold because the dry harness has no execution handoff. A duplicate request cannot consume again. A changed caller intent is rejected without using the legitimate permit.

The run-scoped master stop invalidates active grants, releases all four books' local reservations, preserves cash and positions, and records generation one and a durable receipt. Concurrent operations are ordered by the SQLite transaction. A consumption committed first precedes the stop. No consumption can commit after it. There is no reset, automatic liquidation or automatic restart. Missing, locked or inconsistent safety state fails closed. Storage failures may prevent writing an outcome. A failed stop is unconfirmed until a receipt commits.

## Accounting hardening

The synthetic payment calendar supplements the sealed Task 004 data without changing that release. A2 earns USD 0.20 per eligible share at March 10, 2026 13:30 UTC, payable at 13:36 UTC. The scheduled writer checks visible authority, dates and rate and rejects early payment, unknown notices and unsupported corrections. Valuation verifies both expected and reported income, including sold positions. Cash-only valuations expose source coverage and become unavailable beyond the seal.

Historical unscheduled late reports remain readable in the isolated legacy fixture path. They do not establish authoritative income. A book with such unsupported income fails valuation and cannot obtain authorization. Verified historical ending equities remain USD 102.83, 103.33, 103.83 and 104.33. The portfolio hash changed from `e95a52b8d6005e9983a01fee4af4225cbe1a5ebe2385adac13104abe9522516e` because declarations, payment timing and derived event and state digests now include schedule evidence. Existing test expectations were retained.

## Worked decisions

| Scenario | Outcome |
|---|---|
| 1.5 PINE shares at USD 12 maximum, stop 11.50 and fee 0.01 | Planned loss is 0.75 + 0.18 + 0.01 = 0.94. Balanced and Aggressive allow an 18.01 hold. Conservative and Consensus veto for position size and trade risk. |
| 0.5 shares with the same bounds | Conservative authorizes a 6.01 hold. Risk is 0.25 + 0.06 + 0.01 = 0.32. Dry consumption succeeds once. Replay is rejected. |
| 4 shares at 12 and a stop of 11.99 | USD 48 exceeds the Conservative exposure cap. Both position and planned-risk violations are recorded too. |
| 10 shares at 12 and fee 0.01 | USD 120.01 exceeds cash. Additional breaches include exposure and daily capacity. |
| 0.5 shares at 12 and stop 8 | USD 2.07 planned loss exceeds both the USD 1.00 session budget and USD 0.50 trade cap. |
| 61 seconds after the bar end | Evidence blocked for stale data. No permit. |
| Two simultaneous identical requests | One reservation. The other request records pending and duplicate identity violations. |
| Halt and reopen | The remaining reservation is released. The reopened run blocks new authorization. |

## Verification

CPython 3.12.14 passed **418 tests** including all 376 prior cases, 35 controller cases and 7 dividend and coverage cases. The full suite and all four commands ran with Python socket operations blocked. Each demonstration repeated byte for byte. Tests cover exact thresholds, tampering, lock contention, competing writers, stop races, injected rollback, restart, journal reconstruction, unmatched income and unknown baselines.

```text
Risk report        59b997c15b42e437f565499305b3858a1069ff67612db885ba5b58db97d9bb9e
Risk audit chain   ec2d09aa8b52d2b319497534b603229925e85e360cf49eeb66766cb3ea3b8e37
Portfolio report   5d379a7f7473ac33eeb54719e432d2b7d9f64d5bd430a186a5269acef4099451
Market snapshots   5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
Original replay    351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

## Changed files

| Files | Scope |
|---|---|
| `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `SECURITY.md`, `TASK_005_REPORT.md` | Authorization, design, review gates, trust boundary and evidence |
| `mad_trader/accounting/model.py`, `mad_trader/accounting/postings.py`, `mad_trader/accounting/journal.py` | Scheduled income, payment validation, evidence checks and controlled writer restrictions |
| `mad_trader/accounting/evidence.py`, `mad_trader/accounting/demo.py`, `mad_trader/accounting/valuation.py` | Synthetic payment calendar, scenario, two-way income checks and cash-only coverage |
| `mad_trader/market/contracts.py`, `mad_trader/market/provider.py` | Scheduled dividends and point-in-time announcements |
| `mad_trader/risk/__init__.py`, `mad_trader/risk/policy.py`, `mad_trader/risk/evaluation.py` | Proposal, policy profiles and deterministic rules |
| `mad_trader/risk/controller.py`, `mad_trader/risk/store.py` | Permission lifecycle, transaction coordination, audit reconstruction and stop |
| `mad_trader/risk/demo.py`, `mad_trader/__main__.py`, `pyproject.toml` | Local risk demonstration, CLI routing and packaging |
| `tests/test_risk_controller.py`, `tests/test_dividend_evidence.py`, `tests/test_repo.py` | Regression tests and one explicit report allowlist entry |

## Limits and next review

This is a trusted local harness. No strategy receives writer access. Python private methods and database hashes do not isolate arbitrary code with the same filesystem privileges. The ledger and risk log are replayed in full, intended for small fixtures. A missing opening mark blocks new exposure. A stop does not calculate an executable exit. No execution, fill simulation, AI, external service, reset path or dashboard has been added.

The next review should validate the loss, concentration, reservation and session assumptions. Before any simulated execution, specify an isolated, authenticated handoff with one-use authority, retained reservations, stop-race behavior, reconciliation and recovery. No Task 006 implementation has started.
