# MAD Trader | Repository audit

Task 001 • 14 December 2026 • Review required before implementation

**Decision recommended:** Keep the research algorithms and regression fixtures. Build a new simulation ledger, execution boundary and independent risk controller before introducing model calls. The current pack supports interactive research. Its local records cannot establish that an order was safe at execution time.

## Verified baseline

The physical working directory and Git root both resolved to `~/Projects/mad-trader`. The initial tree was clean on `main` at `3d0f4ef6986f4984b7c6bd46f7ff4f87744c3abd`. Both origin URLs were `https://github.com/mitchspelten-cpu/mad-trader.git`. The [plugin](.claude-plugin/plugin.json) identifies [Jake Schincariol's day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill) v2.0.0. Preserve the [MIT notice](LICENSE), copyright (c) 2026 Jake Schincariol.

Inventory of all 85 tracked files at that revision

| Area | Count | Evidence and role |
|---|---:|---|
| Root and plugin | 4 | LICENSE, README.md, .claude-plugin/{plugin,marketplace}.json describe distribution and installation |
| Skill folders | 27 | 11 Python scripts (8,601 lines), 11 SKILL.md workflows, JSON examples for alerts, metrics, broker setup, budget configuration and targets |
| Tests | 13 | [Dynamic loader](tests/_load.py), one unittest module per script and [repository checks](tests/test_repo.py) |
| Fixtures | 41 | 41 total under tests/fixtures including compressed charts, symbol directories, quotes, SEC records, news, orders, plans and a House archive |

All Python files parsed, JSON including gzipped samples decoded and the ZIP passed its CRC check. On Python 3.9.6, `python3 -B -m unittest discover -s tests` passed **315/315** in 30.906 seconds before documentation. This is a local snapshot review with targeted code tracing and fixture tests. No provider uptime measurement, broker exercise, statistical validation of returns or full history secret scan was performed.

## Verified inventory and recommended disposition

Each row links the implementation. Dispositions apply to a future approved migration. Preserve legacy files during characterization.

| Module | Current behavior | Recommendation |
|---|---|---|
| [scanner](trader-scanner/scan.py) | Nasdaq directory filters, daily breakouts, flags, MA reclaim, Wilder RSI and two-stage opening range breakout (ORB) confirmation | Extract indicators and range checks. Replace present-day membership and metadata ranking. classify currently excludes ETFs. |
| [entry](trader-entry/entry.py) | Completed-bar ORB or level triggers, optional volume multiple, watch and watchlist polling | Keep evaluate as a reference. Inject clock and validated bars. parse_chart substitutes close for some missing extremes. |
| [exit](trader-exit/exit.py) | Decimal stop/target calculations, ATR, reward multiples and flat-by plans | Port compute and rounding examples. Separate plan from enforced simulated exits. |
| [timemachine](trader-timemachine/timemachine.py) | Seeded time-slot bootstrap, fan chart, historical ORB replay and verdict | Retain exploratory scenarios and golden tests. Replace fills and performance accounting. |
| [budget](trader-budget/size.py) | Stop-distance sizing, cash buffer, position caps, bracket proposals and weighted allocations | Extract sizing and rounding tests. Centralize money and policy. Defer allocation workflow. |
| [risk](trader-risk/check.py) | Order format, account, time, duplicate, stop, loss, batch limits and optional day-trade checks | Preserve rule examples and negative tests. Replace authority and state model. |
| [broker](trader-broker/ticket.py) | Renders tickets, parses approvals, prints connector arguments, records results, changes portfolio and proposes flattening | Retain lifecycle examples. Retire chat approval and manual fill writes from runtime. |
| [alerts](trader-alerts/alerts.py) | Session clock, quote snapshots, plan-derived rules and deduplicated alerts | Reuse rule evaluation. Replace polling and local state. |
| [news](trader-news/news.py) | Yahoo RSS, SEC Atom, price moves, ticker tagging, deduplication and seen state | Retain parser fixtures. Add first-seen timestamps and independently evaluated sentiment. Mention matching alone gives no sentiment score. |
| [analyst](trader-analyst/facts.py) | SEC company facts, quarterly derivation, growth, margins, filings and earnings exhibits | Keep metric tests. Add filing-vintage selection before historical use. |
| [pelosi](trader-pelosi/ptr.py) | House disclosure index, member filtering, PTR text parsing and watchlist | Defer optional alternative data. Isolate PDF extraction and review data rights. |

### Coupling and quality

All eleven SKILL.md files reference `CLAUDE_SKILL_DIR`. The manifests handle discovery. Claude interprets instructions, chains commands, requests confirmation and invokes external tools. The [broker workflow](trader-broker/SKILL.md) describes Alpaca MCP and an IBKR handoff. The Python ticket script itself prints instructions. No embedded model SDK or broker transport is required for its calculations. House PDF conversion can invoke external pdftotext.

Typical file handoff under `trader/` runs through watchlist.json, entry.json, plan.json, orders.json and a risk report, followed by local state and portfolio records. This is a convention across CLIs. There is no standalone scheduler, service API, agent debate, controlled training pipeline, transactional database or web dashboard.

Strengths include offline fixtures, explicit time overrides, seeded draws, readable functions and tests spanning ticket and risk behavior. Debt includes repeated Eastern time and HTTP code, finite holiday tables (scanner covers 2026-27), duplicated fingerprint definitions, mixed float and Decimal arithmetic, loosely typed JSON, imports by path and no tracked build manifest, dependency lock, CI workflow or ignore file. The source compatibility test searches text for syntax patterns. It does not execute a version matrix.

## Findings and consequences

Severity describes the impact **if reused for unattended simulation**. These are engineering findings, with no evidence of an incident.

| Priority | Verified behavior | Consequence and required change |
|---|---|---|
| Critical | ticket.risk_verdict matches date and a truncated digest of selected order fields. status_of reads a local PASS. cmd_approve accepts a reply argument. | A same-day change in policy, cash, market time or quote can leave the prior decision usable. Bind a one-use decision to current state and revalidate atomically. |
| Critical | check.py lines 389-396 skip missing placed loss with a warning. Lines 574-588 accept a plan-only stop with a warning. Daily totals use planned losses. | Missing exposure can understate risk. Planned loss can also outlast closed exposure. Require complete accounting, enforce simulated protection and monitor actual equity separately. |
| High | check.py lines 495-506 include a stale fallback. load_prices can use fetch time. size.py has a 15-minute freshness window. | A new fetch can contain old prices. Require trusted source times and explicit freshness by feed and interval. |
| High | ticket.cmd_fill and cmd_result update portfolio and log separately. Fills can be supplied manually. | Retries, concurrent writers or crashes can duplicate or lose changes. Deduplicate execution IDs and commit ledger and events together. |
| High | Paper is configurable. The [desktop example](trader-broker/claude_desktop_config.example.json) uses placeholder secrets and an unpinned uvx package. | Keep connectors outside the initial runtime. See [security controls](SECURITY.md). |
| Medium | tests/test_repo.py asserts exact root contents, marketing text, skill count and Python syntax conventions. | Adding the seven required files breaks test_root_matches_the_reel. After approval, scope legacy layout checks to legacy assets and retain safety and attribution checks. |

## Data reliability and latency

Code establishes the request paths below. Actual delivery lag, availability, correction rates and redistribution rights remain unverified. A bar interval measures aggregation time, not delivery latency.

| Source | Evidence and limitations | Recommended use |
|---|---|---|
| Yahoo chart and spark | Scanner batches 20 symbols and caps confirmations at 200 by default. Entry polls charts. Time Machine requests 60 days of five-minute bars. Alternate hosts share a provider. | Exploratory fixtures. Measure missing and truncated responses, throttling and scan duration. Never assume a synchronized market snapshot. |
| Yahoo quotes and Stooq CSV | alerts.py labels quotes delayed and unofficial. Timestamp semantics and session coverage may differ. | Display source and age. Quarantine unknown times and avoid silent substitution. |
| Nasdaq Trader directories | Current listing files with heuristic exclusions. No historical membership store. | Version snapshots and effective dates. Acquire historical delistings and symbol changes before broad comparisons. |
| Yahoo RSS and SEC 8-K Atom | Polling adds delay. Syndication, edits and duplicate stories complicate publication times. | Record first observation and revisions. Never infer feed arrival from a headline date. |
| SEC submissions and Companyfacts | [SEC API documentation](https://www.sec.gov/edgar/sec-api-documentation) reports typical processing under a second for submissions and under a minute for XBRL after dissemination, with peak delays. These figures do not cover Atom polling. | Cache by accession and enforce provider access rules. Separate economic period, filing and availability. |
| House Clerk ZIP and PDF | Reported transactions precede or coincide with disclosure. Index polling and conversion add unknown delay. | Exclude from initial intraday signals. Use first availability if revisited. |
| Future Alpaca | [Market data plans](https://docs.alpaca.markets/docs/about-market-data-api) list Basic real-time IEX, 30 streamed symbols, 200 historical calls/min and a latest-15-minute historical restriction. [Paper documentation](https://docs.alpaca.markets/docs/paper-trading) specifies IEX for paper-only accounts and simulation limitations including market impact and queue position. | Validate entitlements separately. A single venue can change volume and ORB signals. Keep provider paper results separate from local fills. |

**Proposed qualification experiment.** After authorization, observe the same stock and ETF sample across at least 20 sessions including opens and closes. Log source event, bar end, receive, normalize and decision times in UTC. Report p50/p95/p99 arrival lag from bar end, processing delay, coverage against expected bars, duplicate and correction rates, outages, throttles and cross-feed differences by venue. Test disconnect and backfill. Exclude stale symbols and record exclusions. Require agreed thresholds before unattended use.

## Research validity and missing tests

1. **Look-ahead.** full_sessions excludes the plan date and entry uses completed bars, both valuable safeguards. However scan.py lines 553-556 and 705 can use snapshot price or volume after an earlier replay cutoff. facts.periods favors later restatements. Freeze membership, metadata, corporate actions, news and filing vintages as known at each decision. Append future records and verify identical earlier decisions, including candidate ranking.
2. **Selection and overfitting.** Time Machine excludes incomplete and short sessions. Independent slot draws weaken intraday correlation and volatility clustering. Ten thousand paths reuse a small sample. Historical replay tests a breakout rule without the full scanner, portfolio constraints and entry filters. Track all parameter trials, use chronological walk-forward folds with overlapping labels purged, freeze a final holdout and compare against simple baselines across regimes. Report distinct days, rejected sessions and uncertainty using session blocks.
3. **Execution optimism.** history_replay enters at the close that establishes the signal, even on the last eligible bar. Both simulations prioritize the stop on a dual touch but score a stop as exactly minus one risk unit. Model next eligible execution, gaps through stops, spread, fees, latency, partial fills, halts, volume limits and canceled sibling orders. Stress adverse costs and report ambiguous bars.
4. **System verification.** Add end-to-end replay, duplicate and reordered event tests, simultaneous reservations, crash recovery, nonfinite amounts, early closes, missing quotes, splits, delisting, stop races, hostile news and model outages. Verify equal budgets and independent agent ledgers. Existing test counts cannot establish strategy profitability or operational readiness.

## Assumptions and open decisions

Scope assumes one operator, US equities and ETFs and offline five-minute research first. Data permissions, sample coverage, risk ceilings, target latency and acceptable costs require review. See [specification](PROJECT_SPEC.md), [design](ARCHITECTURE.md), [costs](COST_ESTIMATE.md) and [roadmap](ROADMAP.md). No migration has begun.

## Executive summary

The existing pack can scan, plan, estimate risk and replay individual setups. Preserve indicator, sizing and parser logic with fixture tests. Replace mutable ticket records and same-day approvals before unattended use. Reconstruct point-in-time data and model fills after signal availability before comparing strategies.

Start with a modular Python simulator, an independent deterministic risk controller, a transactional ledger and immutable datasets. Add the API dashboard, bounded model debate and external paper integration in stages. The first local slice is estimated at 6-10 person-weeks and the full plan including paper at 16-28. Estimated incremental monthly services range from $0 offline to about $20-30 on a small server with free data or $131-141 with paid data and higher model usage. Additional data licenses and labor are excluded.

After adding the documents, the same suite ran 315 tests in 30.800 seconds. **314 passed. Only test_root_matches_the_reel failed** because the root contains seven additional Markdown files. No tests or application files were changed. Review Task 001 before authorizing Task 002, the offline contracts and regression baseline.
