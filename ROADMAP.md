# MAD Trader development roadmap

**Review gate.** Task 007 was reviewed. Task 008 covers bounded synthetic research and independent validation. Further implementation requires separate approval.

## Task 008 | Review gate

Review the [research report](TASK_008_REPORT.md), version bindings, held-out consumption, benchmark assumptions and separation of acceptance fixtures. The reviewed baseline remains in place. Consider a separately authorized Task 009 for independent scenario replication, larger samples and stronger operator controls.

## Task 007 | Review gate

Review the [matched experiment](TASK_007_REPORT.md), entry cost changes, protective reconciliation, interrupted-process handling and evidence boundaries. No optimization, live access or model service is authorized.

## Planning assumptions

One experienced full-time engineer, a single operator, permitted historical inputs and a local development machine. Ranges are person-weeks of engineering including tests and documentation. They exclude procurement, review delays and time waiting for market sessions. No phase authorizes live trading.

| Phase | Effort | Deliverable and exit evidence |
|---|---:|---|
| 0. Review | Current task | Accept or revise scope, safety boundaries, data assumptions and [cost scenarios](COST_ESTIMATE.md). Record open decisions. |
| 1. Offline foundation | 1-2 | Task 002 below. Legacy tests and deterministic contract checks pass without network access. |
| 2. Point-in-time data | 2-3 | Calendar, stock and ETF fixtures, immutable manifests, normalized bars, corporate actions and adapter tests. Future data cannot change earlier features or rankings. |
| 3. Risk, ledger and simulation | 3-5 | One baseline strategy through independent veto, reservation, modeled execution and accounting. Demonstrate emergency stop, duplicate handling, crash recovery and identical replay. |
| 4. Comparative research | 2-4 | Extract scanner, entry, exit and sizing functions. Compare three independent strategies and consensus with matched capital, walk-forward tests, adverse fills and locked holdout. |
| 5. News and controlled learning | 2-3 | Timestamped news, sentiment evaluation, bounded critiques, model replay and cost meter. Candidate changes remain offline until human approval. Test hostile text and model failure. |
| 6. API and dashboard | 2-4 | Implement the versioned contracts, run controls, comparison views, decision drill-down and stop workflow. Verify permissions, accessibility and event reconnection. |
| 7. Server readiness | 2-3 | Supervised worker, backups, restore, monitoring and isolated deployment. Pass failure drills and an unattended simulation soak test. |
| 8. Optional Alpaca paper | 2-4 | After separate authorization, qualify data and test a paper-only adapter, partial fills, reconnects and reconciliation. Document differences from local simulation before continued use. |

**Complexity estimate.** A first trustworthy local vertical slice through phase 3 takes 6-10 person-weeks. Phases 1-7 total 14-24. Including optional paper integration gives **16-28 person-weeks**. Highest uncertainty lies in historical data quality, fill fidelity, concurrent accounting and remote recovery. Re-estimate after phase 3. Backtest performance is never a substitute for passing safety tests.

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

Before real historical ingestion select data rights and history depth. Before phase 3 approve simulation limits and emergency behavior. Before phase 4 freeze benchmarks and evaluation rules. Before external services agree on cost ceilings and privacy. Before hosting complete the [security checklist](SECURITY.md) and test restore and reset.
