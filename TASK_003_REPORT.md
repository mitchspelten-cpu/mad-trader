# Task 003 | Point-in-time market data engine

Local branch `task-003-market-data-engine` starts at approved commit `0dcc3760147eb134d670c2709d0fd8e2344dc13c`. This task is limited to offline research with synthetic data. Original application scripts, license and attribution are preserved.

## What changed

The engine can answer which observations were usable at a particular instant and reproduce that answer after loading later releases. It separates arrival time from market time, stock identity from ticker, raw from adjusted prices, and a missing observation from a zero value. The [architecture](ARCHITECTURE.md) specifies revision ranking, session coverage, integrity checks and adjustment arithmetic.

| Files | Purpose |
|---|---|
| `mad_trader/market/__init__.py`, `pyproject.toml` | Package the new module using the existing Python 3.12 project and no new dependencies |
| `mad_trader/market/contracts.py` | Provider protocol, provenance, membership, corporate actions, quality, snapshots and exact split adjustments |
| `mad_trader/market/calendar.py` | Calendar interface, local session fixtures, DST conversion and explicit unknown coverage |
| `mad_trader/market/repository.py` | Read pinned releases and check manifests, hashes and availability windows |
| `mad_trader/market/provider.py` | Discover eligible instruments, retain raw history, select observations and diagnose quality |
| `mad_trader/data/market-1.jsonl`, `mad_trader/data/market-2.jsonl` | Synthetic stock and ETF, anomalies, late arrivals, membership changes and corporate actions |
| `mad_trader/market/demo.py`, `mad_trader/__main__.py` | Add fixed market-data checkpoints without changing the existing replay output |
| `tests/test_market.py`, `tests/test_repo.py` | Add 19 tests and one exact root allowlist entry for this report |
| `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `TASK_003_REPORT.md` | Record scope, design, review gates, results and limitations |

## Reproduce locally

Use the [external virtual environment instructions](TASK_002_REPORT.md) with CPython 3.12 and the system America/New_York timezone database. From the repository root run the following commands.

```sh
python -B -m mad_trader market-data
python -B -m mad_trader
python -B -m unittest discover -s tests -p test_market.py
python -B -m unittest discover -s tests
```

The first command fixes a March 6, 2026 observation window from 14:30 to 15:00 UTC. Six information cutoffs yield seven snapshots because the first also includes the ETF. The output shows session status, price revisions, adjustments, quality findings and hashes. The market-data demonstration uses fixed checkpoints. The original demonstration still supports `--as-of`.

| UTC checkpoint | Expected evidence |
|---|---|
| March 6, 15:00 | PINE closes at USD 100 in its first five-minute bar. Identical repeats collapse. A conflicting BASK ETF slot is excluded. Both series report gaps and stale marks. |
| March 6, 15:01 | Revision 2 changes that PINE close to USD 104. The original remains in history. |
| March 6, 15:02 | A late 14:35 bar fills one gap. Other missing prices remain absent. |
| March 9, 14:00 | The two-for-one split yields adjusted USD 52. Historical PINE retains its original symbol despite a later rename to FIR. |
| March 10, 14:00 | A USD 0.25 cash dividend is visible without a cash posting or price change. |
| March 11, 14:00 | Late availability of a one-for-four reverse split yields adjusted USD 208. The raw corrected close remains USD 104. |

## Verification

CPython 3.12.14 passed **347 tests** comprising 315 inherited, 13 foundation and 19 market-data cases. A temporary Python audit hook aborted on socket operations during the full suite and both demonstrations. The new CLI regression test independently blocks sockets in its subprocesses. No external API, credential or paid service was required.

Two invocations of each demonstration produced byte-identical output. Tests pin the original replay, first stock snapshot and aggregate market snapshot hashes. Loading the second release preserved earlier history, diagnostics and canonical snapshot bytes. A backdated append with a valid content checksum was rejected. Coverage includes both DST changes, holiday and early-close handling, corrupt content, broken release ancestry, missing and stale prices, conflict exclusion, metadata rejection and the effective and availability boundaries of corporate actions.

```text
snapshots_sha256=5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
events_sha256=351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

## Limits and review decisions

- The attachment contained text only. No dashboard image was available to preserve or compare. The two existing visual specifications remain unchanged. No replacement image or frontend was created.
- The calendar is a sparse synthetic XNYS fixture. Unlisted weekdays are unknown. System timezone rules must be available locally. There are no extended sessions or inferred holiday schedules.
- The repository reads small, trusted local releases into memory. SHA-256 provides integrity checking, not publisher authentication. Reproduction requires the same code, source files, calendar rules, interval, availability cutoff and freshness tolerance. For final historical results choose a release sealed through the requested cutoff. Beyond the seal, coverage is provisional.
- Only USD stocks and nonleveraged ETFs are modeled. The default freshness threshold of five minutes is an engineering choice for these fixtures. Invalid reference envelopes stop loading. Invalid bar payloads with known receipt times are reported. Raw history is audit data and can contain duplicates or off-session observations.
- Only share splits adjust historical OHLC. Volume remains raw. Dividend events carry cash per share. No accounting, holdings changes, trading, external feeds or strategy evaluation occurs.

**Recommended next review.** Agree on freshness tolerances, valuation and rounding rules and expected treatment of incomplete sessions. A subsequent offline task could specify a deterministic portfolio ledger with reconciliation tests for fractional positions, splits and dividends. No further task has started.
