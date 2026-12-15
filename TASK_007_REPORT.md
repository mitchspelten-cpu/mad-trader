# Task 007 | Multi-agent intelligence and Consensus

Local branch `task-007-multi-agent-intelligence` starts at reviewed commit `daa66b8b4f7d04de92f0b06d87c52a268548de9c`. This is a deterministic offline experiment with synthetic USD inputs. No external model, broker, paid service or credential is involved.

## Reproduce

Use the external Python 3.12 environment from [Task 002](TASK_002_REPORT.md). Run from the repository root.

```sh
python -B -m mad_trader agents | python -m json.tool
python -B -m unittest discover -s tests -p test_intelligence.py
python -B -m unittest discover -s tests
python -B -m mad_trader simulate
python -B -m mad_trader risk
python -B -m mad_trader portfolio
python -B -m mad_trader market-data
python -B -m mad_trader
```

The agents CLI creates separate temporary SQLite experiments with the [existing execution model](TASK_006_REPORT.md). Call `intelligence.runner.experiment` with a fresh persistent path to retain the journal. Pass a capital mapping keyed by Portfolio with decimal USD strings for independent opening amounts. The default is USD 100 per portfolio. The passive cash reference starts with USD 100 and earns no yield.

## Safety changes

- Executable planned loss includes quantity times limit minus stop per share, the adverse gap allowance, maximum entry fee and expected protective exit costs. Price a sale at the stop with the registered spread, adverse slippage, rounding and fixed and proportional fees. For 0.7 shares at 10 with a 9.42 stop, 1% gap and 0.01 entry fee, entry-only risk is 0.486. Add 0.7 × 9.42 × 0.002 + 0.01 = 0.023188. The 0.509188 total exceeds the Conservative 0.50 cap. The dry harness has no cost model and cannot execute.
- A partial entry already has a guard. Its open risk covers the fixed exit charge. Price the pending increment without another fixed charge. The existing pending_risk series remains entry-only. pending_exit_cost and pending_total_risk expose the additional amount and enforced total. Gaps can exceed either estimate.
- Execution transactions reconstruct verified accounting and order journals before admitting work. Cross-check each discretionary permit, retained hold, exact balance, quantity, fee, deadline, observation hash, participation, execution price, cost components and fill ID. Check protective sources, grants, stop, reserved shares, coverage and terminal balances. New proposals also reconcile their book before authorization. The stop stays available independently of order matching.
- Registration admits executable runs in the current process only. Reopening connections in the same process verifies the run again. A failed stop removes admission and latches STOP_UNCONFIRMED. A fresh process cannot infer permission from a previously running database. Missing durable storage makes a persistent receipt impossible. Require operator review of independent checkpoints, reconciliation and a verified terminal halt. There is no in-place resume or reset. See [SECURITY.md](SECURITY.md).

## Evidence and indicator audit

The inherited `trader-scanner/scan.py` implements Wilder RSI over floating-point closes, returns 100 on zero average loss including a flat series, selects daily closes by date and uses prior-close highs and moving averages in find_setups. Those helpers assume daily scanner inputs. They lack the sealed intraday availability, revision, warm-up and split contracts required here. The original code and tests remain intact. The new library independently implements the calculations below.

A trusted operator queries a provider at a fixed UTC cutoff. Use only a fresh, valid, sealed raw mark within 60 seconds of the latest completed five-minute slot. Require contiguous samples from the current exchange session, bounded to 20 bars. A missing slot invalidates that window. Apply only already effective splits available at the cutoff. Scale analytical historical OHLC inversely and volume directly by the split ratio. Keep raw current prices separate for proposals. No fitted normalization, cross-cutoff cache or future release hash enters a strategy.

An immutable request contains the experiment, agent, shared feature values, regime, observation hashes, cutoff, stable symbol, raw close, and only that portfolio's available cash and unreserved shares. No provider, clock, peer position, writer, complete history or privileged callback enters it. Each decision links to the hash of the shared evidence. Audit input equality can be checked without sharing accounts.

### features.1

Analytical calculations use decimal precision 34 and half-even rounding to eight places at output. Classification uses unrounded values. Missing features are absent. An undefined ratio stays unavailable. Money, costs and sizing use exact fractions. Consensus floors size to 0.01 shares. The execution layer retains its own step validation.

| Feature | Definition | Minimum bars |
|---|---|---:|
| Close change and simple return | Latest difference and difference divided by prior close | 2 |
| Fast momentum and acceleration | Two-bar change and difference of successive one-bar changes | 3 |
| SMA and EMA | Five-close average and EMA seeded by that first average, weight 2/6 | 5 |
| Bollinger Bands | Five-close mean plus and minus two population standard deviations | 5 |
| RSI | Five-move mean gains and losses with Wilder updates of weight 1/5. Use 100 × gain / (gain + loss) | 6 |
| ATR | Wilder mean of five true ranges. Use the maximum of high minus low and absolute high or low distance from prior close | 6 |
| Relative volume | Latest volume divided by the preceding five-bar mean | 6 |
| Momentum and trend | Five-bar change, signed relative change and its sign | 6 |
| Volatility | Population standard deviation of five simple returns, unannualized | 6 |
| Support, resistance, breakout | Lowest low and highest high of five prior bars. Breakout requires close strictly above resistance | 6 |
| MACD and signal | SMA-seeded EMA3 minus EMA7, aligned by time. Signal is EMA3 of the differences | 7 and 9 |

The regime needs ATR, strength, MACD signal, volatility and relative volume. Otherwise use insufficient evidence. First classify high volatility at return dispersion ≥ 2.5% or ATR/close ≥ 4.5%. Then use bullish or bearish at five-bar change ≥ 0.8% or ≤ −0.8%. Other windows are low volatility at dispersion ≤ 0.1%, otherwise range-bound. These are descriptive synthetic labels. Test tapes include rising, falling, range, quiet, volatility spikes, false breakouts, a low-volume rally, gaps and missing observations.

## Decisions and coordination

| Agent | Entry and invalidation | Requested shares | Horizon |
|---|---|---:|---:|
| Conservative | Bullish, above EMA, positive MACD, RSI ≥ 60, relative volume ≥ 1, volatility below 0.8% and ATR/close below 2%. Exit on bearish or volatile conditions or a close below SMA | 0.40 | 8 bars |
| Balanced | Positive bullish momentum covering ≥ 1.5 times stop distance with positive MACD, or a range pullback below SMA with RSI below 48 and sufficient upside to resistance. Exit on bearish, volatile or strongly negative momentum | 0.75 | 5 bars |
| Aggressive | Breakout on ≥ 1.3 relative volume and positive fast momentum, or positive acceleration with fast momentum and at least average volume. Exit on high volatility or negative fast momentum | 1.25 | 2 bars |

Entries request 101% of the raw price with stops at least USD 0.10 below it or 2, 1.5 and 1 ATR respectively. Reductions request owned shares with a 96% price floor. Fees are bounded at 0.01. Horizons are descriptive. A score of 0–100 represents heuristic evidence strength. It has no probability interpretation.

1. Process the market and protection first. Capture every second five-minute slot by default. Persist a unique dispatch ticket with request keys, budget and configuration hash. Three independent instructions share a closed Decision schema. The provider interface admits only the local deterministic and recorded adapters in this task.
2. Default run limits are 90 dispatches and 500,000 budget units. Reserve one unit per encoded input byte plus 4,096 response bytes per call in stable Conservative, Balanced, Aggressive order. This conservative token-budget proxy has no vendor-specific billing meaning. A rejected, late, malformed, missing or over-budget reply yields a coded abstention. Never journal a rejected body.
3. The simulation uses finite offline calculations with one second modeled response latency and a one-second deadline. Safety ticks run before settlement. An optional background mailbox dispatches independent workers outside database transactions. Settlement snapshots available replies without waiting. Late arrivals cannot re-enter a closed slot. No wall clock determines the historical opportunity. Decisions expire after ten seconds. Simulated submission and reporting still use the separate execution clock.
4. Commit first-round analyses before one simultaneous review. Record support, objections, peer actions, evidence, changes and final votes. A buyer can withdraw over weak volume, opposite actions or missing evidence. No recursive discussion or free-form reasoning is stored.
5. Consensus requires two compatible supporters. Reject conflicts, missing evidence, incompatible stops or a buy with relative volume below 0.6. Use the smallest quantity and fee, lowest buy ceiling, highest sell floor and tightest protective stop. Cap by Consensus cash after fees or its own unreserved holdings. Consensus has a four-bar horizon and a separate independent risk decision. No peer can transfer shares or authority.
6. Revalidate each actionable decision and construct a proposal only. The risk policy, transaction coordinator and protective authority retain control. The journal links strategies, providers, features, review, votes, decisions, orders and simulated fills. Replay uses canonical recorded decisions keyed by the original requests. Compare votes, risk outcomes, fills and financial results independently of provider-specific audit IDs.

## Worked experiment

Use the first eleven completed bars as warm-up. Evaluate nine cutoffs from bar 12 through 28 on the same stock tape. At 15:30 UTC Conservative and Balanced voted BUY while Aggressive abstained. Consensus requested 0.40 shares. At 15:40 the two holders preferred HOLD while Aggressive entered. The gap at bar 16 triggered protective sales. At 16:30 Balanced withdrew its BUY after the low-volume objection. At 16:40 Balanced and Aggressive supported another entry. The subsequent gap invalidated the protection relationship and prevented an additional fill. At 16:50 the missing observation forced abstention.

The matched experiments deliberately report **incomplete evidence**. All ledgers reconciled. A separate recorded unsafe case requested five shares at 10.10 from all agents. The independent position caps vetoed all four proposals including unanimous Consensus. No simulated fill resulted.

| Account | Ending USD | Net return | Realized USD | Max drawdown | Turnover | Abstention |
|---|---:|---:|---:|---:|---:|---:|
| Conservative | 99.732432 | −0.267568% | −0.267568 | 0.341299% | 7.784464% | 7/9 |
| Balanced | 99.515810 | −0.484190% | −0.484190 | 0.630730% | 14.595870% | 6/9 |
| Aggressive | 98.918275 | −1.081725% | −1.081725 | 1.081725% | 24.614525% | 7/9 |
| Consensus | 99.732432 | −0.267568% | −0.267568 | 0.341299% | 7.784464% | 6/9 |
| Cash only | 100 | 0% | 0 | 0% | 0% | unavailable |

Each active book closed one losing trade in two fills, paid USD 0.02 in fees, ended flat with zero unrealized P&L and had a 0% win rate. Spread and slippage each cost USD 0.007784, 0.014595, 0.0246125 and 0.007784 respectively. These amounts are embedded in prices. Balanced's result follows from 0.75 × (9.42112 − 10.04004) − 0.02. The no-yield cash reference has no trades or win rate.

Turnover is absolute filled notional divided by starting equity. Veto rate counts risk vetoes over submitted decisions and was zero on the matched tape. A later execution rejection is separate. Agreement counts a non-abstention majority over all rounds, 3/9. Under a shared Balanced risk policy the economic outcomes matched the individual-policy run. Differences here follow entry timing and requested size. One small synthetic tape cannot establish relative strategy quality.

## Verification and digests

Python 3.12.14 passed all 453 existing cases and 29 new cases. A socket audit hook blocked Python networking, with a deliberate rejection probe. Each of six demos ran twice with byte-identical output. The report hash covers compact sorted-key UTF-8 JSON without its envelope or trailing newline.

```text
Agents report      1833eaaaa982bbcfd7eb9998aa8a39e84348be1e0191214d1ad8c7dc50c2154b
Individual audit   498e55d91b18e0db7ad7c809827fb33c6046dc9a0ed8f766cbdfd24b4de8fdd5
Common audit       8e3cf37de783564b7b846cefb1b878f7b937c265f22cd382b0222308e0dfcedd
Recorded audit     4a585a6056abd6b528b9a3250bf04f1b8dc17b84909bfe93905e0f2989347096
Replayed outcomes  421bc5a0e54e02af20ba1b12b0c5817aa2264e83ba1c3ead45c190669f023721
Simulation report  94f33712cd69f3c6feb887d85cf1084486808cf3cb5d6b41d05be7d4dcd7121a
Risk report        44dffb415ef002ab9aae14d737d2fd4a57a53030f3a20534d308bff16bd26f9c
Portfolio report   5d379a7f7473ac33eeb54719e432d2b7d9f64d5bd430a186a5269acef4099451
Market snapshots   5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
Original replay    351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

The approved Task 006 simulation independently reproduced `5d94be27d98f050336970736e68286ca08f0f6764b83a03a238209c97731de38`. All four opening and ending balances, cash, P&L, fees, fill, trade, rejection, cancellation, expiration and veto counts matched. Exit-cost evidence, pending metrics and dependent audit identifiers changed the simulation digest. The other four historical demo digests remain unchanged.

## Changed files

| Area | Paths |
|---|---|
| Documentation | `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `SECURITY.md`, `TASK_007_REPORT.md` |
| Packaging and CLI | `pyproject.toml`, `mad_trader/__main__.py` |
| Safety | `mad_trader/risk/controller.py`, `mad_trader/risk/evaluation.py` |
| Execution and accounting checks | `mad_trader/execution/book.py`, `mad_trader/execution/engine.py`, `mad_trader/execution/monitor.py`, `mad_trader/execution/report.py` |
| Market intelligence | `mad_trader/intelligence/__init__.py`, `mad_trader/intelligence/features.py`, `mad_trader/intelligence/scenario.py` |
| Decisions and models | `mad_trader/intelligence/strategy.py`, `mad_trader/intelligence/providers.py`, `mad_trader/intelligence/debate.py` |
| Orchestration and experiments | `mad_trader/intelligence/coordinator.py`, `mad_trader/intelligence/runner.py` |
| Regressions | `tests/test_intelligence.py`, `tests/test_repo.py` (report allowlist only) |

## Limits and recommended Task 008 review

The CLI uses one synthetic stock, short windows, a fixed tape, simulated response times and a static cash reference. Arbitrary code with local storage access is outside the trust boundary. Background workers cannot be forcibly terminated safely. No untrusted code or hosted model is loaded. Hashes provide consistency checks within the trusted local environment. A durable stop cannot be promised when storage fails. Journal replay remains suitable for small fixtures.

Recommend independent review of failure recovery and matched comparisons, then a separately authorized validation task covering held-out synthetic tapes, wider instrument coverage, latency stress, sensitivity checks and independent recovery checkpoints. No Task 008 implementation is included.
