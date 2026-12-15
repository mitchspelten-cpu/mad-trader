# Task 006 | Deterministic simulated execution

Branch `task-006-execution-engine` starts at approved Task 005 commit `dadc31a981a9c102f25ed88d107d0fc1feeca509`. All results below are synthetic USD examples. No network, broker, AI service, real order or investment recommendation is involved.

## Reproduction

Use the external Python 3.12 environment from [Task 002](TASK_002_REPORT.md) with SQLite and America/New_York timezone data. Run from the repository root.

```sh
python -B -m mad_trader simulate | python -m json.tool
python -B -m unittest discover -s tests -p test_execution.py
python -B -m unittest discover -s tests
python -B -m mad_trader risk
python -B -m mad_trader portfolio
python -B -m mad_trader market-data
python -B -m mad_trader
```

The CLI creates an isolated temporary database. It reopens that file after the first partial fill and again after the halt. Use `run_script` with a fresh persistent path to retain the journals. Pass a bound provider, explicit ordered pairs of simulation clocks and scripted proposals, and an immutable model. The JSON envelope contains the full report and SHA-256 of compact, sorted-key UTF-8 report JSON without a trailing newline. Exact financial amounts are strings such as `229/500` for USD 0.458. Null denotes an unavailable metric. All timestamps are UTC.

## Transaction and risk decisions

- Registration binds market content including in-memory supplements, release manifests, calendar session types and UTC bounds, timezone, freshness, four opening ledger sequence numbers and digests, policies and the execution model. Each execution transaction checks those bindings. A changed dataset, calendar or model cannot resume a run. Reproduce earlier experiments with their original commit and inputs. There is no migration of pre-binding risk databases.
- The controller checks a typed proposal after the current market tick. A single SQLite immediate transaction validates the active permit, intent, policy, snapshot, generation and ledger state, consumes the permit and persists the order with its existing hold. A dry consumption releases its hold and cannot be submitted. No strategy receives an accounting writer.
- The hash-linked risk log also serves as the execution journal. It records authorization, submission, pending, partial, filled, expired, rejected, triggered and canceled states. A duplicate submission cannot create another order. Tick replay cannot spend volume twice. Fill IDs derive from the order, instrument and completed slot. SQLite journal uniqueness and ordered transitions protect posting. Reconciliation checks the imported prefix, execution and accounting fill identities in both directions, working holds, protected quantity, fee and quantity totals and the ledger projection.
- One discretionary order per portfolio may coexist with independent protective orders. A partial buy debits actual price times quantity plus fees from the cash hold. The remaining hold retains any price improvement until terminal release. A sale debits reserved shares. Every fill, FIFO posting, fee, protection change and risk sample commits together. Transaction failure rolls back the entire tick.
- Risk uses the [approved policies](TASK_005_REPORT.md). A linked purchase and all its partial fills count once against the authorization's session entry limit. The prior close is a distinct optional reference. An unavailable opening mark blocks entries, even if a later price exists. The daily loss high-water mark persists across samples. Profits cannot enlarge the opening risk base.
- Sample on each tick, reservation, submission, cancellation and fill, including a check before increasing exposure. Record equity, marked exposure, concentration, pending notional and risk, open downside, session capacity, evidence, breaches and peak-to-trough drawdown. Pending purchase risk includes unfilled price-to-stop distance, gap allowance and unused fees. Subtract the estimated protected proceeds from full marked downside, allowing for gap, spread, slippage and fees. Triggered remainders and unprotected imported holdings retain full marked downside. Breaches can cancel pending entries and block new exposure. A breach alone never forces liquidation.
- The run-scoped master stop shares the writer lock. It invalidates permits, cancels working orders including protection, releases holds and commits the receipt without changing cash or positions. A fill committed earlier remains valid. An unsuccessful halt latches `STOP_UNCONFIRMED` in the active process across handles. See [security limitations](SECURITY.md). No reset or automatic restart exists.

## Execution assumptions

These illustrative settings are configurable per run. They have no verified relationship to broker terms.

| Setting | Default and rule |
|---|---|
| Observation | Five-minute completed raw bar. The fixture makes it available one second after close. No open or intrabar data reaches an earlier decision. |
| Submission | Two seconds after submission. Use the first subsequent eligible completed close, strictly after submission. A newly activated guard starts with the next bar. |
| Reporting | One second after observation availability. Post only at the report tick. Preserve modeled bar end, availability and posting separately. |
| Expiration | Exclusive 900 seconds from submission, clipped at the policy session cutoff. |
| Spread and slippage | Half of a 20 bp spread plus 10 bp slippage, adverse on each side. Round buy prices up and sell prices down to eight decimal places. |
| Fees | USD 0.01 once per order on first fill plus zero bp by default. Round each proportional charge up to eight places. Reject a discretionary remainder exceeding the cumulative fee bound. |
| Size | Minimum USD 1 of bounded discretionary notional and steps of 0.01 shares. |
| Liquidity | Floor the smaller of 10 shares and 10% of printed volume to the step. One budget per portfolio, instrument and bar. A later revision cannot replenish it. |
| Bounds | Defer an unfavorable discretionary price. Reject an entry at or below its stop or with uneconomic protection. Missing observations cannot supply prices. |

Use explicit report ticks, empty-slot ticks for missing data, split boundaries and dividend entitlement and payment checkpoints. Skipped report times are rejected. At a shared instant, process portfolios in enum order, sweep deadlines, reconcile actions, sample risk, then visit instruments with protection first and stable instrument ID ordering within each group. Protection preempts conflicting discretion. Settle and sample before evaluating scripted intents. Concurrent commands serialize at the database writer boundary.

A controller grant binds protected shares to entry fills, policy, symbol, portfolio, generation and stop. One aggregate stop per instrument uses the tighter stop on additions. Partial exits resize it. A flat position cancels it. When a completed bar low reaches the trigger, cancel competing discretion and use the bar low with adverse costs as a conservative ambiguous-path assumption. The trigger never caps losses. A triggered remainder waits for liquidity, even on a recovery. Zero or uneconomic proceeds cannot create an uncovered debit.

At an effective split, invalidate affected authority, cancel discretion, transform lots and scale the protection quantity and inverse stop. Unsupported precision or a missed split boundary blocks processing. Scheduled dividends use verified pre-entitlement ownership and a separate payable instant. Mismatched or unsupported actions stop the transaction. No arbitrary corporate-action corrections are inferred.

## Independently worked financial examples

Each portfolio begins with USD 100. At 10% participation, two bars of 2.5 shares each permit 0.25 shares per bar for each portfolio independently.

1. PINE buys cost 0.25 × 10.02 + 0.01 = 2.515 and 0.25 × 10.02 = 2.505. The original 5.06 reservation leaves 2.545 after the first posting. The second fill releases the unused 0.04. A sale at 11 × 0.998 produces 0.5 × 10.978 − 0.01 = 5.479. **Closed gain equals 0.459.**
2. BASK planned risk is 0.5 × (8.10 − 7.50) + 0.0405 + 0.01 = 0.3505. Entry costs 0.5 × 8.016 + 0.01 = 4.018. A gap to 5 crosses the 7.50 stop. Net proceeds equal 0.5 × 4.99 − 0.01 = 2.485. **Closed loss equals 1.533**, exceeding planned risk by 1.1825.
3. Net realized P&L equals −1.074. Conservative and Consensus breach session limits. Balanced and Aggressive let a low bid expire, reject a sub-minimum request and later buy another 0.5 PINE for 5.02. Slot nine is missing. No fill occurs there. Slot ten supplies the final mark of 10. The stop cancels remaining protection and preserves the open holdings.

| Portfolio | Cash | PINE | Equity | Realized | Unrealized | Fees | Spread | Slippage | Fills | Max sampled drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Conservative | 98.926 | 0 | 98.926 | −1.074 | 0 | 0.04 | 0.017 | 0.017 | 5 | 1.5466% |
| Balanced | 93.906 | 0.5 | 98.906 | −1.074 | −0.020 | 0.05 | 0.022 | 0.022 | 6 | 1.5665% |
| Aggressive | 93.906 | 0.5 | 98.906 | −1.074 | −0.020 | 0.05 | 0.022 | 0.022 | 6 | 1.5665% |
| Consensus | 98.926 | 0 | 98.926 | −1.074 | 0 | 0.04 | 0.017 | 0.017 | 5 | 1.5466% |

Spread and slippage are already reflected in fill prices. Each return to flat closes one trade per instrument, accumulating realized FIFO results of all partial exits. Wins have positive P&L, losses negative. Break-even trades count in the denominator. Each portfolio closed two trades with one win and one loss. Open positions are excluded. Without a closed trade the win rate is null. Drawdown uses the initial balance and sampled marks, including pre-fill marks. Missing required equity makes the full drawdown unavailable.

The demo ends halted with all four ledgers reconciled. The runner also reports complete, incomplete and failed outcomes. A halt takes precedence over earlier missing evidence. Pending discretion, unavailable valuations or blocked observations can leave a run incomplete. A failed run reports the error and fabricates no summary. Ending a tape never forces a sale.

## Verification

CPython 3.12.14 passed 453 tests including the 418 existing tests and 35 new execution cases. Python socket operations were blocked with an audit hook and a deliberate socket probe verified the guard. All five commands repeated byte for byte. The original risk demo was also run directly from the approved parent. Its decision statuses, metrics and reasons matched. Registration now includes verified books, data, calendar and execution settings, changing the risk chain, derived identifiers and risk report digest from `59b997c15b42e437f565499305b3858a1069ff67612db885ba5b58db97d9bb9e`. Portfolio, market and original replay digests remain unchanged.

```text
Simulation report  5d94be27d98f050336970736e68286ca08f0f6764b83a03a238209c97731de38
Simulation audit   8a22ea24d4aec0ecb502e5ad3b108951140543275d01ba99c8806da3efab3578
Simulation dataset f7598c55cc988ae6fa10926c624d3b370d6bb4e79d01019d79e4166db3514235
Risk report        44dffb415ef002ab9aae14d737d2fd4a57a53030f3a20534d308bff16bd26f9c
Risk audit         9545630a9a6fc08a941c501f4d12cb53f2fd09f2716bff7e1e8ce11270712d1e
Portfolio report   5d379a7f7473ac33eeb54719e432d2b7d9f64d5bd430a186a5269acef4099451
Market snapshots   5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
Original replay    351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

## Changed files

| Area | Paths |
|---|---|
| Authorization and review | `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `SECURITY.md`, `TASK_006_REPORT.md` |
| CLI and packaging | `mad_trader/__main__.py`, `pyproject.toml` |
| Provider identity | `mad_trader/market/contracts.py`, `mad_trader/market/provider.py` |
| Authority, lifecycle and risk | `mad_trader/risk/controller.py`, `mad_trader/risk/evaluation.py`, `mad_trader/risk/store.py` |
| Atomic execution | `mad_trader/execution/__init__.py`, `mad_trader/execution/engine.py`, `mad_trader/execution/book.py`, `mad_trader/execution/model.py` |
| Monitoring and reporting | `mad_trader/execution/monitor.py`, `mad_trader/execution/report.py` |
| Scripted data and runner | `mad_trader/execution/scenario.py`, `mad_trader/execution/runner.py` |
| Tests | `tests/test_execution.py`, `tests/test_repo.py` (one report allowlist addition) |

## Limits and recommended review

The engine trusts local code, filesystem permissions and explicit clock scheduling. The stop failure latch is process-local. Independent oversight is needed after uncertain storage failure. Full journal replay favors small fixtures. Aggregate protection, deterministic bar-low exits, fixed cost parameters and independent liquidity are modeling choices. There is no tick-level price path, exchange queue, autonomous worker or real execution capability.

Review the new registration digests, partial-fill economics, aggregate stop policy, timing and restart tests independently. Before expanding the simulator, decide how to handle unavailable overnight baselines, larger histories and independently authenticated safety checkpoints. No Task 007 work is authorized here.
