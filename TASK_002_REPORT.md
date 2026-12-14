# Task 002 | Offline architecture foundation

- Local review branch `task-002-offline-foundation`
- Reviewed base `62560f7db8814f5198d69561315cd6c8148c8abc`

The package replays synthetic market inputs. It never submits an order. The original MIT license and Jake Schincariol attribution remain intact. No legacy application code changed.

## Reproduce from the repository root

Use CPython 3.12 with standard-library SQLite support. The verification environment used 3.12.16. If `python3.12` is absent from PATH, set `PYTHON312` to an existing interpreter's absolute path. Create the environment outside the repository to keep the strict root check effective.

```sh
"${PYTHON312:-python3.12}" -m venv --without-pip "$HOME/.venvs/mad-trader-002"
. "$HOME/.venvs/mad-trader-002/bin/activate"
python -V
python -B -m unittest discover -s tests
python -B -m mad_trader
python -B -m mad_trader --as-of 2026-01-05T14:35:01Z
```

There are no third-party runtime or test packages to resolve. Run directly from the checkout. No package installation, keys, downloads, account or local server are needed. The two example commands use the same synthetic source. The first prints four JSON events and two hash lines. The second releases just the two bars available at the cutoff, FUND before SYN.

## Verification

| Check | Result |
|---|---|
| Inherited regression cases | 315 passed, including original safety and attribution-related checks |
| Foundation cases | 13 passed covering exact values, contract relationships, clock and availability, duplicate data, replay, CLI and stop handling |
| Combined run | 328 passed. A temporary Python audit hook configured to abort on socket operations also passed the suite and demo subprocesses. |
| Repeatability | Two independent CLI calls compared byte for byte. Reversing the input preserved the event digest. |
| Future data | Appending valid later releases preserved earlier output and the visible input digest. Direct premature observation raised an error. |
| Emergency stop | A separate handle halted a guarded stream before the next release. Reopening did not arm it. Missing and corrupt files failed closed. |

Expected full demo hashes

```text
input_sha256=48d89ae5a70721bdb6a5bac8c69095de5bb08afcb66667dfd1d7dc2ac7ad643d
events_sha256=351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
```

The cutoff example has event digest `54e13ed5fefd722a8a2a71ec3a3c1cfef542aae9b0f9daba3b974ffa79cb8764`. Hashes cover canonical records rather than raw fixture bytes. The CLI derives the input hash from its bundled fixture. The regression test independently pins both hashes. See [architecture](ARCHITECTURE.md) for the byte format and ordering.

## Changed files

| Path | Change |
|---|---|
| `.gitignore` | Ignore local state, environment files, caches and build artifacts |
| `pyproject.toml` | Declare Python 3.12 package, data inclusion and empty dependency set |
| `mad_trader/__init__.py` | Isolate the package from the original skill folders |
| `mad_trader/__main__.py` | Provide the local demo and UTC cutoff |
| `mad_trader/domain.py` | Define validated version 1 financial, portfolio and lifecycle contracts |
| `mad_trader/replay.py` | Parse synthetic data, order events, advance the injected clock and calculate hashes |
| `mad_trader/data/synthetic.jsonl` | Supply one fictional stock and one fictional ETF with two five-minute bars each |
| `mad_trader/stop.py` | Store an independent one-way stop in a local SQLite file |
| `tests/test_foundation.py` | Add offline regression and rejection tests |
| `tests/test_repo.py` | Change only the root expectation to enumerate approved additions. Exclude only the Git metadata entry. |
| `AGENTS.md` | Record authorization and verification commands |
| `PROJECT_SPEC.md` | Record portfolio, asset, currency, interval, stop and service decisions |
| `ARCHITECTURE.md` | Specify replay boundary, precision and canonical serialization |
| `ROADMAP.md` | Update the review gate and approved scope |
| `TASK_002_REPORT.md` | Record verification, limitations and proposed next work |

## Limits and open decisions

- The four balances are independent experiment starting values. There is no holdings ledger, strategy, risk engine, fill processing or check against available holdings. A reduce-only record expresses intent. No record can execute a trade.
- USD is the only supported currency. The chosen precision limits are engineering defaults. Approve posting rules for sub-cent amounts, fees and fractional instruments before implementing accounting.
- The standalone CLI inspects a small in-memory dataset. A caller managing a run can inject the persistent stop. The stop check is cooperative between events. Storage write errors propagate and require operator intervention. Atomic dispatch, reconciliation, recovery and manual reset remain outside scope.
- There is no exchange calendar, ingestion of real market data, external API, dashboard or model integration. Session selection, historical membership, data provenance and correction policy remain unresolved.

**Recommended Task 003, subject to approval.** Add a point-in-time synthetic data layer with session boundaries, instrument membership, gaps, revisions and split fixtures. Verify that late corrections cannot change decisions at earlier cutoffs. Continue to defer trading and external connections.
