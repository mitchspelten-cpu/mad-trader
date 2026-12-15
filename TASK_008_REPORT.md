# Task 008 | Strategy learning and independent validation

Branch `task-008-strategy-learning` starts at reviewed commit `9276437375a0b48a51c355d95047ba95edb2276b`.

**Research decision | retain strategy.1.** Both selected variants lagged the baseline in their held-out sessions. Each had one held-out session and one closed trade. Both returned `INSUFFICIENT_EVIDENCE`. Neither received approval or activation. A separate controlled acceptance demonstration exercised the operator workflow using a deliberately favorable synthetic path and reduced sample thresholds.

## Reproduction

Use the [external Python 3.12 environment](TASK_002_REPORT.md) with standard-library SQLite and system timezone data. No additional dependencies, credentials, services or network operations are needed.

```sh
python -B -m mad_trader learn | python -m json.tool
python -B -m unittest discover -s tests -p test_learning.py
python -B -m unittest discover -s tests
python -B -m mad_trader agents
python -B -m mad_trader simulate
python -B -m mad_trader risk
python -B -m mad_trader portfolio
python -B -m mad_trader market-data
python -B -m mad_trader
```

The Learning Lab JSON contains the folds, hypothesis evidence, validation rankings, consumed partitions, full comparison reports, stress references, progress, experiment identities, activation history and deterministic replay verification. Use the evaluation hash to look up an immutable record under registry.evaluations. USD amounts and rates use exact rational strings. Unavailable metrics are null. The CLI uses temporary directories. To retain ledgers and progress, call `mad_trader.learning.lab.example` with a fresh directory, or use `Lab` for one configured research series. Keep the research registry for future reviews.

## Intelligence hardening

- Preserve the original strategy.1 decision path. Strategy.2 research versions bind a target portfolio, immutable parameter values, parent, hypothesis, creation time and features.1. Registration seals the exact version before the first tick. A different coordinator cannot insert it into an existing experiment.
- For a buy, cap quantity by the smallest of unreserved cash less fee divided by price, verified equity times the requested allocation divided by price, and equity times the requested loss fraction less fee divided by price-to-stop distance. Floor to the configured fractional increment. Missing equity or insufficient resources gives no entry. Consensus also retains the supporters' upper bound. Independent risk still applies entry fees, protective costs, adverse gap, policy and exposure checks. A USD 100 portfolio with 10% allocation, 0.5% requested loss, 10 limit, 9 stop and 0.01 fee requests 0.49 shares. A 0.25 step reduces this to 0.25.
- Successful recorded replies preserve canonical decisions. Failure records preserve the cause and observed latency without retaining untrusted output. The coordinator handles missing replies, malformed output, timeout, provider failure, late response and exhausted budgets conservatively. It records closed, unknown and unsupported sessions before requesting a strategy response.
- Existing historical demo outputs are preserved. The new passive and cash comparisons appear together in Learning Lab. The passive reference is separate accounting on the same observable tape. It targets a fully invested long holding from the first eligible close after the initial analysis and submission delay. It buys the largest affordable quantity on the step grid under participation and liquidity caps, with the same adverse spread, slippage and fee model. Unspent cash carries forward. A scheduled dividend uses pre-entitlement ownership. Ending value uses the final available mark, with no manufactured sale. Cash earns zero. The passive reference has different entry, risk, protection and exit rules from intraday strategies.

## Architecture and learning method

1. **Observe.** Each isolated ledger runs the ordinary Task 007 coordinator, risk policies, execution, accounting and reconciliation. Retrospective summaries report net returns, realized and unrealized P&L, maximum sampled drawdown, costs, absolute traded notional over initial equity, exposure, frequency, holding seconds, closed gains and losses, vetoes, rejection reasons, protective P&L, abstention, vote agreement and operational failures. A closed trade runs from the first purchase to flat. Attribute realized P&L to the regime visible on the entry proposal. Losses are observations and do not establish decision errors.
2. **Propose.** The hypothesis adapter receives only a training summary with portfolio, sample count, realized loss count, abstentions, training evidence hashes and cutoff. It cannot see validation or test providers. Fixed rules and recorded recommendations share one bounded output schema. Reject extra fields, executable text, booleans, out-of-range values and noncanonical JSON. Budget by calls and encoded bytes, reserving 512 response bytes. No external inference occurs.
3. **Construct.** Generate ideas for all four portfolios. Conservative can require 115% relative volume after a training loss. Balanced can require an evidence score of 70. Aggressive can require 140% volume participation relative to the preceding window. Consensus can require three supporters. These filters may avoid weak entries and can also miss gains. Every proposal has an evidence-bound ID, date, expected benefit, downside and validation requirements. The allowlist permits only allocation of 100–1,500 basis points, requested loss of 5–75 basis points, volume of 50–200% of the prior average, minimum score 50–95 and two or three votes. None of these modifies a risk policy.
4. **Compare.** The demo targets Conservative to keep the search bounded. Set the Lab target to another Portfolio for a separate, predeclared series. Two versions per fold use a 7% allocation and 30 bp loss request. The sensitivity variant raises minimum relative volume by five percentage points. The demo evaluates four natural candidates total. All other portfolios run their original individual logic. Consensus may respond to a changed peer vote.
5. **Select.** Prefer complete, safe validations and then the largest worst-case excess return over matched strategy.1 across validation conditions. Resolve ties by the declared order. Rejected alternatives never receive held-out evaluations. A frozen test winner is only a research selection. There is no automatic approval.
6. **Validate.** Reserve episode roles in a separate append-only registry before generating training data. Commit the selected version, validation evidence and all consumed test seeds in one immediate transaction before generating held-out prices. Only the baseline and frozen selection receive the fixed test conditions. A cache hit returns the original evaluation without another test. Retuning on a spent selection is rejected. Test observations cannot generate another hypothesis. Further tuning needs new independent seeds and holdout evidence.
7. **Review.** The validator reloads the immutable evaluation records and verifies version, stage, dataset, conditions, policy identities, exact comparison set and frozen validation evidence. Approval binds the version, configuration hash, validation report hash, local operator designation, timestamp and rationale. Approval, activation and rollback have separate records.

## Synthetic data and fold boundaries

The generator rotates PINE and CEDAR stocks and BASK and GROVE nonleveraged ETFs across independent sessions. Per-session seeds set reproducible opening offsets. Each release includes generation parameters, observation availability, a content checksum, dataset identity and calendar hash. The overnight example compares consecutive same-instrument closes and opens, including the opening bar's availability. Session experiments restart capital and do not carry positions, features or trade labels across boundaries.

Use an illustrative New York weekday calendar with regular exchange hours. No claims are made about actual trading holidays. Session-local windows prevent future adjustment and cache leakage. Each tape has 14 five-minute slots. Nine completed bars warm the feature engine. The first decision follows slot 10 and the second follows slot 12. The episode ends at slot 14 with open exposure marked. The outcome window is bounded to the episode. Require at least 60 minutes from its end to the next warm-up start. Shuffling, repeated seeds, reordered sessions and overlapping horizons are rejected.

| Fold | Training 60% | Validation 20% | Held-out 20% |
|---|---|---|---|
| 1 | March 2–4, 2026 · rising, gap, range | March 5 · reversal | March 6 · false breakout |
| 2 | March 9–11, 2026 · falling, quiet, dividend | March 12 · rising | March 13 · reversal |

These are two disjoint chronological walk-forward blocks. The second training period never incorporates the first test outcome. Split counts and embargo are configurable. The demo starts from seed 1907 and adds 7919 per session index. Other diagnostic tapes include volatility spikes, reduced liquidity, missed bars, late revisions, model failures, timeouts, an extreme gap, an emergency stop and loss of process admission. Only a later tick can see a corrected observation. A missing slot is never interpolated.

## Results and gates

Each result below is the Conservative portfolio's percentage return after modeled costs from an independent USD 100 book. The passive reference uses the same capital. Cash returned 0% throughout.

| Fold and stage | Baseline | Selected candidate | Passive |
|---|---:|---:|---:|
| 1 validation | −0.180480% | 0.000000% | −3.541539% |
| 1 held-out | −0.200488% | −0.313293% | −3.409501% |
| 2 validation | +0.029704% | +0.056504% | +0.944881% |
| 2 held-out | −0.180432% | −0.284713% | −3.554386% |

The selected versions improved both validation results but underperformed on both subsequent tests. Mean held-out excess was −0.108543 percentage points. Zero of two folds had positive excess. Fold 1 avoided the validation reversal by abstaining. Higher participation on the false breakout allowed a larger losing entry. Fold 2's stronger validation result did not carry over to the reversal. These observations cannot establish causation or select a profitable strategy.

- All matched pairs share the exact tape, calendar, capital, availability, execution assumptions, analysis deadline and policy set. Compare normal individual policies, doubled spread and slippage, and a common Balanced policy. In the common-policy run the target portfolio's held-out results matched its normal run. The two versions isolate volume sensitivity at fixed sizing. Comparisons with strategy.1 can reflect both the sizing change and signal filters.
- Higher costs raise the spread from 20 to 40 bp and slippage from 10 to 20 bp. The selected held-out returns fell to −0.340086% and −0.311827%. Separate diagnostics increase fixed fees, limit volume, delay analysis and submission, and exercise failures and safety paths. These post-selection diagnostics never feed back into ranking.
- Gates.1 requires complete reconciled evaluations, no recorded safety breaches, at least three independent held-out sessions, three closed trades, at least two conditions including increased costs, positive excess over the baseline under every matched condition, nonnegative normal held-out return, and at most 20 bp of drawdown deterioration or cost drag. Missing observations or metrics cannot produce eligibility. These are illustrative research gates.
- The two runners-up were REJECTED during selection. Both selected versions were INSUFFICIENT_EVIDENCE. Each also failed HELD_OUT_RETURN and NO_ROBUST_EXCESS. The validator retains all failed reasons. With sufficient samples, a failed gate produces VALIDATION_FAILED. Average trade outcome is unavailable with no closed trades. Profit factor is unavailable without gross losses. No Sharpe ratio, Sortino ratio or statistical significance is inferred.

## Separate controlled acceptance example

An isolated fixture registry uses seed 7341, a deliberately constructed dip and rebound, one candidate, and reduced sample minima of one session and one trade. All remaining economic and reconciliation checks operate on real simulated ledger events. Its held-out baseline earned 0.123072% and the candidate earned 0.219646%. It reached ELIGIBLE_FOR_REVIEW. These results have no weight in the research folds.

The disposable operator.fixture demonstration explicitly calls approve, selects the approved version in fixture-new and then selects strategy.1 in fixture-rollback. The two fresh books have different identities. No natural research candidate is approved or activated. No human approval is implied by the fixture. The baseline and older approved versions are preserved. A superseded selection does not invalidate historical records.

For trusted local use, the operator obtains the exact candidate and report hashes from the retained registry, checks the supporting records and calls `Registry.approve` with the original operator capability. Only a separate `Registry.activate` with a fresh run ID and later episode can apply a reviewed version. Rollback uses that same interface with `rollback=True`, a prior version, rationale and timestamp. It records the prior selection and evidence. No balance, risk override, permit or stop state is copied. See [SECURITY.md](SECURITY.md) for the local trust boundary.

## Resource bounds and reproducibility

Defaults per Lab are six candidates, 80 evaluations and 1,200 observation slots. The natural series used four candidates, 71 evaluations including a fresh deterministic training replay and 996 counted slots including revisions. The controlled series used 18 evaluations plus two explicit operator books. The overnight illustration uses two additional short tapes. Cancellation checks run at evaluation and clock boundaries. Progress records include phase, ordinal, episode, version, result hash and data usage. Reuse verified results via the registry without invoking strategies again.

A measured Python 3.12.14 run of the full example took 13.95 seconds and occupied 21,016,576 bytes across temporary SQLite files. Compact report JSON was 562,489 bytes before the envelope. Machine-dependent measurements are excluded from the canonical digest. The tested environment used no additional packages or paid APIs.

Before the last report edit, the Python 3.12.14 regression run passed all 503 cases in 75.744 seconds, including the 482 inherited cases and 21 new cases. The published commit then passed 502 of 503 tests because the edited report introduced prohibited punctuation. Task 009 maintenance removes that punctuation and adds the subsequent product scope document to the explicit root list. A socket audit hook blocked Python networking and a deliberate probe verified the guard. All seven demos ran twice and matched byte for byte. The original MIT license and attribution remain unchanged.

The CLI reports SHA-256 over sorted, compact UTF-8 JSON. It replays every primary hypothesis through the recorded provider and repeats one completed training evaluation on a new ledger. The historical strategy.1 agent demo and all five earlier CLI digests remain unchanged.

```text
Learning Lab       f2d163e216b8dabeb67bdda2f8e0373ea6f68fedd42e1e5a590030ced0ee3a37
Agents             1833eaaaa982bbcfd7eb9998aa8a39e84348be1e0191214d1ad8c7dc50c2154b
Simulation         94f33712cd69f3c6feb887d85cf1084486808cf3cb5d6b41d05be7d4dcd7121a
Risk               44dffb415ef002ab9aae14d737d2fd4a57a53030f3a20534d308bff16bd26f9c
Portfolio          5d379a7f7473ac33eeb54719e432d2b7d9f64d5bd430a186a5269acef4099451
Market snapshots   5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
Original replay    351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

## Changed files

| Area | Paths |
|---|---|
| Documentation | `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `SECURITY.md`, `TASK_008_REPORT.md` |
| Packaging and CLI | `pyproject.toml`, `mad_trader/__main__.py` |
| Versioning, replay and sessions | `mad_trader/intelligence/coordinator.py`, `mad_trader/intelligence/providers.py`, `mad_trader/intelligence/runner.py`, `mad_trader/intelligence/strategy.py`, `mad_trader/risk/controller.py` |
| Research inputs and decisions | `mad_trader/learning/__init__.py`, `mad_trader/learning/data.py`, `mad_trader/learning/candidates.py` |
| Performance and experiments | `mad_trader/learning/analysis.py`, `mad_trader/learning/experiment.py`, `mad_trader/learning/lab.py` |
| Validation and operator records | `mad_trader/learning/validation.py`, `mad_trader/learning/registry.py` |
| Regressions | `tests/test_learning.py`, `tests/test_repo.py` (report allowlist only) |

## Limits and recommended Task 009 review

The small deterministic families, independently reset sessions and single-instrument episodes cannot demonstrate real-world profitability. Realistic overnight portfolio carry, wider universes, larger blind samples and independent custody of sealed tests remain open. Local capabilities and append-only triggers depend on trusted operator code and filesystem control. Recreating a disposable directory reproduces prior data and supplies no independent new evidence.

Recommend separately authorizing independent replication on fresh held-out families, a larger predeclared sample, explicit comparison of sizing-only effects and operator identity hardening. No Task 009 work has started.
