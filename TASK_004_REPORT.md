# Task 004 | Deterministic portfolio accounting

Local branch `task-004-portfolio-ledger` starts at reviewed commit `ee59d387a5bc32009dc1e6a6be099d6b57832bdf`. This is an offline accounting exercise. All instruments, cash flows, marks and results in the demo are synthetic. Portfolio names identify separate books. No agents generated the transactions.

## Reproduce the results

Use the [external Python 3.12 environment](TASK_002_REPORT.md) with standard-library SQLite and system timezone data for America/New_York. Run from the repository root.

```sh
python -B -m mad_trader portfolio | python -m json.tool
python -B -m mad_trader market-data
python -B -m mad_trader
python -B -m unittest discover -s tests -p test_accounting.py
python -B -m unittest discover -s tests -p test_market_hardening.py
python -B -m unittest discover -s tests
```

The portfolio command creates a temporary database and removes it on exit. It prints one JSON document with simulation mode, currency, coverage, portfolio histories, source references, balances, reconciliation and hashes. The library accepts a persistent path for restart and audit tests.

## Independent accounting example

All four books begin with USD 100.00. The fixture varies ETF size only. Results illustrate accounting mechanics and have no predictive value.

| Portfolio | ETF shares | Ending equity USD | Net P&L USD | Return |
|---|---:|---:|---:|---:|
| Conservative | 0.25 | 102.83 | 2.83 | 2.83% |
| Balanced | 0.50 | 103.33 | 3.33 | 3.33% |
| Aggressive | 0.75 | 103.83 | 3.83 | 3.83% |
| Consensus | 1.00 | 104.33 | 4.33 | 4.33% |

Combined equity of USD 414.32 is the sum of four independent simulations. Cash and holdings cannot be shared. Starting amounts can differ by portfolio through `Ledger.initialize`.

### Balanced book

1. A USD 10.00 hold leaves USD 90.00 available. Buy 0.40 PINE at 10 plus 0.01 and 0.35 at 12 plus 0.02. Release unused cash of 1.77. Buy 0.50 BASK at 20 plus 0.01 using a separate reservation.
2. Reserve 0.60 PINE, sell 0.50 at 14 less 0.03 and release 0.10 shares. Net proceeds are 6.97. FIFO removes 4.01 plus 2/7 of 4.22. Remaining stock basis is 211/70 dollars. Realized profit rounds to 1.75.
3. Cash is 100.00 - 8.23 - 10.01 + 6.97 = 88.73. A two-for-one split converts 0.25 PINE to 0.50. Aggregate cost stays fixed. Average stock cost per share becomes 211/35 dollars.
4. Ownership immediately before entitlement earns 0.50 × 0.20 = 0.10. Receipt increases cash to 88.83 and clears the receivable. Equity is unchanged at payment.
5. Raw prices of 7 and 22 give invested value 14.50. Unrealized profit is 14.50 - 10.01 - 211/70, displayed as 1.48. Equity is 103.33. Total fees of 0.07 are already included. Gross exposure is 14.50 / 103.33, or 14.03%.
6. Sampled equity progresses from 100.00 to 102.23, 104.23, 103.33 and 103.33. Maximum sampled drawdown is 0.90 / 104.23, displayed as 0.86%. Unsampled fluctuations are unknown.

## Accounting assumptions and controls

- **Precision.** USD only. Starting balances and cash reservations accept up to two decimal places. Positive prices and shares, fees, ratios and dividend rates accept up to eight, with up to 16 integer digits. Floats, nonfinite values and unsupported scales fail validation. Internal rational arithmetic retains sub-cent products and repeating lot allocations exactly.
- **Settlement.** For these fixtures fills settle immediately. This deliberately simplifies settlement and does not model broker rules. Round cumulative cash to cents with ties to even. Carry exact cash less settled cash as a signed residual. For example, 99.995 settles to 100.00 with a residual of -0.005. Include that residual once in equity. Available funds use the lesser of exact and settled cash less holds, floored at zero. Exact cash must cover every hold. Monetary display uses nearest cent with ties away from zero.
- **FIFO and fees.** Allocate a purchase fee into its lot and dispose of basis in proportion to exact shares. Sale fees reduce proceeds once. A reasoned fee correction posts the difference to current cash and realized P&L without changing past lot postings. This is a simulation policy, not tax accounting.
- **Corporate actions.** Announcement does not create cash. Entitlement uses holdings strictly before its effective instant even when recorded later. Payment transfers income once. Corrections replace a rate in the derived projection and compensate cash if already paid. Splits change each remaining lot's shares and inverse unit cost. Release active reservations first. Reject quantities beyond eight fractional places without discarding shares. No cash-in-lieu model exists.
- **Late changes.** Late splits and ratio corrections require a separate reasoned reconciliation event. Intervening trades, subsequent splits or affected entitlements that make the simple correction unsafe block it. Complex restatement requires offline review. Preserve original history and pin sequence as well as time to reproduce same-time snapshots.
- **Persistence.** A SQLite immediate transaction serializes writers before state validation. Each event and its idempotency key belong to one experiment and portfolio. Exact retries are safe. Changed requests, reused fill identifiers, negative cash, overselling and corrupted projections fail closed. The event chain and deterministic reconstruction detect inconsistent local records. They cannot authenticate a database rewritten in full by a privileged owner.

## Market data review findings

An identifiable malformed newer revision suppresses older candidates once available. A later valid higher revision can restore the slot. Unidentifiable invalid records remain diagnostics. Historical window completeness, decision-time mark quality and sealed dataset coverage are separate checks. New valuations use only available raw prices on the matching split basis. Out-of-coverage, stale, missing or unreconciled holdings yield unavailable performance values with reasons. A sold position may still require dividend reconciliation.

## Verification

CPython 3.12.14 passed **376 tests** comprising 315 inherited, 13 foundation, 19 original market data, 6 market hardening and 23 accounting tests. All three commands produced byte-identical results on repeat runs with a temporary Python audit hook blocking socket operations. No original golden hashes changed.

```text
portfolio report SHA-256  e95a52b8d6005e9983a01fee4af4225cbe1a5ebe2385adac13104abe9522516e
market snapshots SHA-256  5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
original replay SHA-256   351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

Tests include competing writers, failed batch rollback, forced process exit before commit, restart, independent database reconstruction, duplicate and conflicting requests, damaged state, exact FIFO examples, sub-cent residuals, historical ownership and valuation failures.

## Changed files

| Paths | Purpose |
|---|---|
| `mad_trader/market/contracts.py`, `mad_trader/market/provider.py`, `mad_trader/market/repository.py` | Coverage, rejected-slot tracking and decision marks |
| `mad_trader/accounting/__init__.py`, `mad_trader/accounting/model.py` | Package, event schema, exact amounts and positions |
| `mad_trader/accounting/journal.py`, `mad_trader/accounting/postings.py` | Atomic journal, reconstruction and accounting rules |
| `mad_trader/accounting/valuation.py` | Historical valuations, returns, exposure and drawdown |
| `mad_trader/accounting/demo.py`, `mad_trader/data/portfolio/market-1.jsonl` | Synthetic posting scenarios and sealed market fixture |
| `mad_trader/__main__.py`, `pyproject.toml` | CLI command and package inclusion without new dependencies |
| `tests/test_accounting.py`, `tests/test_market_hardening.py`, `tests/test_repo.py` | New tests and one explicit report allowlist entry |
| `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `TASK_004_REPORT.md` | Scope, technical decisions, review gates and results |

## Remaining limits and proposed next review

The journal replays each small stream on every access. There is no production scale benchmark, remote persistence, exchange connectivity, real settlement, execution, dashboard or risk authorization. Only trusted offline fixtures may submit records. No strategy has a ledger writer. See the [future authorization boundary](ARCHITECTURE.md) for the controls required before any agent integration.

Recommended next review for Task 005 is independent deterministic authorization with one-use permits, stop generation checks, state-bound reservations and adversarial veto tests. Review settlement and correction policies first. No Task 005 implementation has started.
