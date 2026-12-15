# Task 009 | Interactive Application & API

## Launch on macOS

Use Python 3.12 with venv and system timezone data, standalone Node.js 22.22.0 and npm 11.6.2. Run from the repository root. Setup downloads pinned packages once. The separate record command explicitly runs the seven synthetic demonstrations, including bounded simulated execution and research, to populate the local archive. Skip recording if you only want an empty workspace. The server never starts trading at launch.

```bash
bash web/mad setup
bash web/mad record
bash web/mad dev
```

Open [the local workspace](http://127.0.0.1:8765). The root opens Mission Control using a valid saved dataset or AI Agents by default. Choose AI Agents for equity and debate, Simulation for execution and risk, Portfolio for dividends and holdings, or Learning Lab for validation. A saved selection can reopen historical data. Under Learning Lab, Start simulation runs a fresh ten-step script and ends with a controller halt. Run research creates an isolated reproduction. Never enter private financial details or credentials.

The development command checks types, builds the current checkout and starts one same-origin local service. Restart it after editing sources. To serve the existing production bundle use `bash web/mad start`. Refresh the bundle separately with `bash web/mad build`. Stop with Control-C. Shutdown requests cancellation and waits for the worker. Research cancellation discards the result at the capture boundary and may take the remaining computation time. An interrupted simulation cannot resume.

The default private directory is `~/Library/Application Support/MAD Trader`. An absolute external `MAD_HOME` selects another workspace. It holds the virtual environment, copied web sources, npm tree, bundles, test artifacts, catalog, drafts and individual simulation databases. Keep it private. Do not share the directory with other operators. Missing commands require the indicated runtime or a fresh setup. A busy port or operator lock requires closing the previous instance. Use the same environment for every command.

## Verification

Run `bash web/mad test` for Python regressions, TypeScript and Node tests. Browser tests require installed Chrome. Use a disposable MAD_HOME with recordings and no drafts, run the server and invoke `bash web/mad browser` from another terminal with that same MAD_HOME. Browser tests change preferences, save and discard test drafts, stop a fresh synthetic simulation and capture desktop and mobile PNGs in the external web/screens directory.

Maintenance commit `dff413777eb5aba78f3daa1fb44fb2be13fc902a` corrected the Task 008 report and extended the explicit root inventory. The repaired baseline passed 503 tests in 78.576 seconds with a socket audit hook. Two runs of each historical CLI matched byte for byte. The recording command also reproduced these report identities.

```text
Original replay    351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
Market snapshots   5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
Portfolio          5d379a7f7473ac33eeb54719e432d2b7d9f64d5bd430a186a5269acef4099451
Risk               44dffb415ef002ab9aae14d737d2fd4a57a53030f3a20534d308bff16bd26f9c
Simulation         94f33712cd69f3c6feb887d85cf1084486808cf3cb5d6b41d05be7d4dcd7121a
Agents             1833eaaaa982bbcfd7eb9998aa8a39e84348be1e0191214d1ad8c7dc50c2154b
Learning Lab       f2d163e216b8dabeb67bdda2f8e0373ea6f68fedd42e1e5a590030ced0ee3a37
```

The final application run passed 521 Python tests in 98.322 seconds including 18 new tests, TypeScript checking and four Node tests. The test launcher verifies that the Python networking guard rejects Internet sockets while allowing asyncio local pairs. Chrome completed one end-to-end scenario across all eleven destinations, with full checks at 1440 and 390 px and additional width and stop visibility checks at 320, 768, 1024 and 1280 px. The 26 screenshots cover Mission Control, Trading Productivity, AI Agents and debate, Trading Floor, Portfolio, Capital Management, funding, dividends, risk, learning, research, instructions and settings at both main widths. They remain outside Git. Review identified and corrected wrapped chart ticks, an Enter key focus issue and a missing-history error when stopping before the first valuation. The final browser run passed. The persistent installation returned seven historical sources, no running workers, no drafts and no selected experiment.

## Implementation and scope

The eleven destinations use one typed API, a loopback-only process and external SQLite storage. No material changes were made to trading, ledger, agent, validation or risk modules. New application code lives under mad_trader/app and web. Static files and API commands share a single origin. The application rejects other browser origins, requires a local command header and limits command bodies to 8 KiB. Read OpenAPI at /openapi.json and service health at /api/v1/health. Use /api/v1/catalog for identifiers, /api/v1/snapshot/{key} for the bounded report, /api/v1/events/{key}/{group} for pages of at most 100 records and /api/v1/productivity/{key} for filtered metrics. Snapshot groups are capped at 500 rows. Ancillary evidence retains the source JSON shape.

Mission Control shows a comparison of independent books. It never credits their total to a single owner. The projection uses exact rational strings and ledger display rounding. Combined series require all four observations. D3 scales receive approximate numbers solely for chart drawing and cursor labels. Enter on the chart opens exact evidence. The chart supports equity, percentage return, Consensus and a flat cash reference. The flat line represents a no-yield comparison. Passive strategy comparisons come from the Learning Lab. No other benchmark price series is assumed.

Productivity uses calendar dates or a simulation-relative clock with local midnight boundaries. Opportunity count uses recorded final assessment slots per portfolio, including abstentions. Each agent decision ID counts once. Submitted orders use the submitted transition, executions use distinct order IDs with fills in the interval, and partial fills use remaining quantity after that fill. A return to flat closes a trade and assigns the ledger result to its closure time. A partial exit alone does not close a trade. Holding time begins at the first fill. Recorded latency averages use timed observations only. Volume is gross fill notional and turnover divides it by opening capital of the selected books. Earned dividends use entitlement time and receipt history uses payment time. Net and unrealized results require complete book coverage. End investment is a snapshot. Missing source events carry an unavailable reason. A pending mark problem is a quality warning even if there is still a valid cash valuation.

AI Agents shows recorded deterministic assessments and dissent. Trading Floor exposes lifecycle transitions, fills and ledger closures. Portfolio and Dividend Center expose actual synthetic balances and payments. Capital Management, Ask MAD and Executive Orders support reversible drafts only. The funding wizard has no broker or payment destination. A future-deposit instruction links through Add Funds on the saved instruction. Risk Center distinguishes historical evaluations and a validated halt receipt. The learning view isolates the favorable lifecycle fixture from natural results. User preferences do not mutate strategy versions or operational settings.

## Dependencies and operating costs

The application requires no subscription, API key, broker or paid data. Incremental service cost is USD 0 for local use, excluding hardware, power, storage and maintenance. Python dependencies are pinned transitively in web/requirements.lock. FastAPI and Pydantic use MIT licenses, Uvicorn, Starlette and HTTPX use BSD-3-Clause. React, React DOM, Vite and Prettier use MIT, D3 scale modules and Lucide React use ISC, TypeScript and Playwright use Apache-2.0. npm dependencies and integrity fields are in web/package-lock.json. The original MIT license and Jake Schincariol attribution remain unchanged.

## Changed files across the two commits

- Baseline maintenance changed TASK_008_REPORT.md and tests/test_repo.py.
- Documentation changed AGENTS.md, ARCHITECTURE.md, PRODUCT_SCOPE_EXTENSION.md, PROJECT_SPEC.md, ROADMAP.md, SECURITY.md, UI_SPEC.md and TASK_009_REPORT.md.
- Python packaging and service changed pyproject.toml and mad_trader/app/{__init__,api,jobs,record,store,views}.py.
- UI files are web/{common,dashboard,drafts,main,reports}.tsx, web/format.mjs, web/index.html and web/style.css.
- Setup files are web/mad, web/package.json, web/package-lock.json, web/tsconfig.json and web/requirements.lock.
- Verification uses tests/test_app.py, tests/test_repo.py, web/format.test.mjs, web/app.spec.mjs and web/offline/sitecustomize.py. The root inventory additions are limited to the approved scope document, web directory and this report. Source scans retain their original coverage.

## Limits and further review

This release assumes a trusted local machine. The loopback and browser controls do not authenticate other local processes. Free text is stored in the local catalog. Use only non-sensitive synthetic inputs. The interface serves a bounded set of fixed demonstrations. It does not stream partially verified portfolio values. A running experiment shows progress and publishes its financial snapshot only after completion or a verified halt. Research progress is coarse. Raw evidence may require horizontal table scrolling. Detailed ratios can appear as exact fractions. Some metrics are unavailable for partial periods, and market replay and risk-only demos have no portfolio chart. The launch command uses a single local process and no auto-reload. The approved visual reference image was unavailable. The written design tokens and UI specification guided the review.

Task 010 should first address authenticated operator roles, worker supervision, independent recovery checkpoints, command replay protection and a unified reconciled account with explicit reservation and position ownership. Keep external models and services gated. Verify account-specific funding capabilities in Task 011. Retain independent blind evidence custody, longer multi-session tests, realistic costs and liquidity, sizing isolation and recovery drills for Task 012. No activation, unattended deployment, payment initiation, real trading or strategy change is authorized.

## Task 009.1 | UX correction and publication review

**Branch** `task-009-interactive-application` continues the reviewed parent `ddfc8662dca0dc96f44d91f6ae1427f70de8cf96`, maintenance `dff413777eb5aba78f3daa1fb44fb2be13fc902a` and implementation `79def47445e578711e2ec2be8a25f330280d9b6e`. The follow-up preserves all three. No domain, risk or financial logic changed.

The default entry opens Mission Control directly. The header restores the last valid source or falls back to AI Agents. It labels all seven historical datasets in full. Learning Lab now owns Recorded experiments and both start commands. Other destinations emphasize their own evidence or local drafts. No automatic start, approval, external analysis, broker access or payment is enabled. The original mockup remains unavailable. Design review used the written specifications.

Pre-publication checks passed 521 Python tests under the external network guard, eight frontend unit tests, TypeScript checking, a production build and a Chrome workflow. Coverage includes an obsolete preference, reload, keyboard evidence, date filters, draft persistence during source switches, historical stop availability and a verified stop of a fresh offline simulation. All seven identities above matched. A final committed-version rerun is a publication gate.

The Chrome workflow visits all eleven destinations at 320, 390, 768, 1024, 1280 and 1440 pixels. It captures 16 review views at each of 1440 and 390 pixels, including header, archive, debate, funding and productivity. Images remain local in the disposable test environment under web/screens. Technical layout captures use web/layout. Important labels retain their names. Wide tables scroll inside their own container. No real account data is used. This is a Chrome review, with no certification of other browsers or assistive technology.

Changed files in this follow-up are AGENTS.md, ARCHITECTURE.md, DEPLOYMENT_READINESS.md, PROJECT_SPEC.md, ROADMAP.md, SECURITY.md, TASK_009_REPORT.md, UI_SPEC.md, tests/test_repo.py, web/app.spec.mjs, web/common.tsx, web/dashboard.tsx, web/drafts.tsx, web/format.mjs, web/format.test.mjs, web/main.tsx and web/style.css. The root inventory adds only the deployment guide.

The [deployment assessment](DEPLOYMENT_READINESS.md) includes measured Mac resource use, the proposed 4 GB Debian LXC trial, 8 GB shared-host budget, installation, backup, rollback and security gates. The Dell has not been tested or accessed. Linux Python 3.12 provisioning, operator identity, LAN access design, resource testing, recovery and dependency review remain open. No Task 010 work has begun.
