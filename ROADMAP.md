# MAD Trader development roadmap

**Current gate.** Task 009.1 prepares the interactive branch for independent review. The [home server assessment](DEPLOYMENT_READINESS.md) proposes a 4 GB single-workload trial, then an 8 GB upgrade before sharing with a separate Home Assistant VM. No installation or access changes are authorized. Each subsequent task needs separate approval.

## Task 009 | Interactive Application & API

Build the React and TypeScript application and typed backend API over recorded offline data. Follow the [visual system](DESIGN_SYSTEM.md) and [eleven destinations](UI_SPEC.md). Deliver Mission Control with period-filtered Trading Productivity, portfolio and transaction evidence, agent analysis and debate, Risk Center and Learning Lab. Include Capital Management, Dividend Center, Ask MAD, Executive Orders and Settings. Verify that missing capabilities display explicit planned or unavailable states and that synthetic data remains clearly labeled.

## Task 010 | Autonomous Portfolio Management & AI Integration

Prepare isolated server workers and scheduling, model interfaces, research orchestration, fundamental and news contracts, operator authentication and resource limits. Design and test the unified account, sleeves, allocation, position policies, reinvestment and Executive Orders together offline. Demonstrate resilience under failure. External services and unattended deployment need separate approval.

## Task 011 | Broker Integration & Paper Trading

Verify broker capabilities, account eligibility and instrument support before integrating an Alpaca paper adapter behind a broker-independent interface. Require separate approval for connections and market data. Isolate credentials and reconcile deposits, withdrawals, settlement, positions, dividend events, orders and fills. Test capital deployment, reinvestment and confirmed instructions against supported paper features. Mark unsupported capabilities explicitly. Live trading remains prohibited.

## Task 012 | End-to-end Validation & Production Readiness

Require larger independent datasets, longer held-out tests across instruments and horizons, sizing isolation, realistic costs and liquidity, multi-session and overnight validation. Verify operator identity, authorization, security, recovery, restart, reconciliation and emergency stops. Define explicit readiness criteria and assess costs and paper results against them. Success establishes neither profitability nor authority to use actual funds.

## Task 001 | Repository audit and foundation

Retain the [audit](REPOSITORY_AUDIT.md), original attribution, safety boundaries and [cost assumptions](COST_ESTIMATE.md). Earlier estimates predate the extended scope.

## Task 008 | Review gate

Review the [research report](TASK_008_REPORT.md), version bindings, held-out consumption, benchmark assumptions and separation of acceptance fixtures. The reviewed baseline remains in place. Independent replication and stronger operator controls are mandatory validation work for Task 012. Task 009 prioritizes the interactive application.

## Task 007 | Review gate

Review the [matched experiment](TASK_007_REPORT.md), entry cost changes, protective reconciliation, interrupted-process handling and evidence boundaries. No optimization, live access or model service is authorized.

## Task 002 | Offline contracts and regression baseline

See the [implementation report](TASK_002_REPORT.md). The approved scope uses the standard library with no third-party dependencies to lock. The test command runs locally. Hosted CI remains deferred.

1. Preserve original skill folders and attribution. Update the exact-root assertion to test required legacy assets while permitting documented additions. Keep safety assertions. Establish an offline test command, package metadata and ignore rules.
2. Define versioned instrument, bar, clock, run manifest, proposal, risk decision, authorization and fill contracts. Separate module dependencies and document event ordering, rounding and idempotency.
3. Create a minimal synthetic stock and ETF fixture, an injected clock and a deterministic replay test that emits ordered input events only. No broker, web UI, external model or order placement.
4. Demonstrate identical input digests twice, rejection of invalid amounts and future records, no outbound calls and preservation of the upstream regression suite. Submit evidence and remaining design questions for review.

## Task 003 | Point-in-time market data

The [implementation report](TASK_003_REPORT.md) covers synthetic releases, effective membership, session boundaries, quality diagnostics, revisions and split-adjusted prices. This phase excludes external sourcing and financial postings. Review fixture coverage and the release cutoff policy before expanding beyond synthetic data.

## Task 004 | Offline portfolio accounting

The [accounting report](TASK_004_REPORT.md) covers the journal, reservations, fixture fills, FIFO, split and dividend accounting, data eligibility and point-in-time valuation. These operations are for trusted synthetic tests.

## Task 005 | Independent risk control

The [risk report](TASK_005_REPORT.md) covers the independent veto, durable decisions, single-use permits, atomic reservations, master halt and dividend evidence. Its dry harness remains available.

## Task 006 | Deterministic simulated execution

The [execution report](TASK_006_REPORT.md) covers atomic handoff, bounded fills, protective exits, risk sampling, verified restart and the scripted four-portfolio backtest. Review event timing, missing-price handling, stop races, cost assumptions and reconciliation independently before authorizing any follow-up work.

## Decisions before expansion

Confirm data licensing, privacy, cost ceilings and operator permissions before approving services. Before hosting, complete the [security checklist](SECURITY.md) and test restore and stop persistence. Any future use of actual investment funds requires a separate owner decision and explicit authorization.

## Task 009 review and funding gates

Review the [local app](TASK_009_REPORT.md) before further work. Task 010 remains gated on separate approval. Task 011 must verify each broker-hosted funding capability, fallback, destination and reconciliation mechanism. Task 012 must additionally verify independent custody of blind evidence and recovery checkpoints. Preserve all prior validation requirements.

## Task 009.1 | Review sequence

Verify Mission Control, restored preferences, the compact selector and Learning Lab archive. Review the [proposed LXC trial](DEPLOYMENT_READINESS.md) before any deployment. Task 010 retains worker isolation, authenticated controls, recovery and allocation work. Task 011 remains gated paper integration with verified funding capabilities. Task 012 retains independent validation, recovery drills and readiness assessment.

## Task 010 | Independent review gate

Review TASK_010_REPORT.md, the offline evidence, worker termination, reporting corrections and restore procedures. Before expanding beyond the fixture, require independent security review, an independently retained recovery witness, actual Linux amd64 staging and measured resource bounds. Keep blind learning, strategy activation, live data, paid models, payments and broker access disabled. A possible Task 011 begins with separately authorized paper adapter contracts and read-only reconciliation fixtures. No activation is implied.
