# MAD Trader architecture proposal

**Status** • The [legacy audit](REPOSITORY_AUDIT.md) describes the inherited scripts. Tasks 002 through 008 implement offline replay, synthetic data, controlled accounting, deterministic authorization, simulated execution, offline strategy research and independent validation. Deployment remains a proposal.

## Future account and control boundaries

The [scope extension](PRODUCT_SCOPE_EXTENSION.md) describes planned interfaces. Task 009 reads versioned offline snapshots through a typed API. Preserve event IDs, availability times, environment, provenance and currency through aggregation and evidence views. Separate scheduled surveillance and slower research workers from deterministic risk, protective execution and emergency-stop handling. Model failure must never block the safety path. Surface both market session and operating state with the reason and time of the last verified transition.

Keep four research books isolated. A future adapter reconciles one authoritative account per environment using broker transaction IDs. Track pending, settled, earmarked, reserved and invested amounts without overlapping claims. Resolve a confirmed funding intent against a uniquely matched settled deposit before making uncommitted funds available to the allocator. Apply matching and reservations atomically. Quarantine ambiguous, short or late matches for reconciliation. Deduplicate retries and corrections. External flows stay separate from investment returns.

The allocator arbitrates across proposals, owner instructions, cash reserves and sleeves. It may keep cash. Count dividend income once on the accounting path and make only settled proceeds eligible for reinvestment. Carry the position horizon, management permissions and agreed protection through every exit. All order sources require fresh independent authorization. Neither a sleeve nor Consensus creates buying power.

Open decisions include API snapshot and pagination contracts, calendar boundaries and trade attribution, conversion and rounding policies, deposit matching tolerances, overlapping position policies, sector data quality and adapter capability discovery. Require evidence before claiming any broker support.

## Task 008 | Research and operator controls

The [Learning Lab report](TASK_008_REPORT.md) defines partitions, bounds, benchmarks, outcomes and configuration hashes. The research controller accepts a new directory, never an existing trading connection. Each evaluation creates a dedicated ledger and uses the ordinary agent, risk, account, execution and stop interfaces. A candidate's strategy version is sealed at registration. Model requests expose only bounded evidence and the candidate's own verified equity, allocation parameters and quantity step.

A separate SQLite registry stores append-only research records. Reserve partition roles before evaluating training sessions. The hypothesis provider sees only training summaries. Select using validation results, commit the chosen version and consume all corresponding test seeds before generating test prices. Compute held-out metrics independently. Controlled synthetic lifecycle fixtures use a separate registry, seeds, scenarios and local operator designation.

Review and activation are separate local operations. The operator binds a version, configuration and report to a decision. A fresh experiment receives that version only at initialization. A rollback is another fresh selection with a new ledger. Historical outcomes, account balances, trading permissions, risk policies and safety latches never transfer.

## Task 007 | Offline strategy research

The [research report](TASK_007_REPORT.md) defines evidence, model contracts, resource limits and experiments. Settlement and protection run first. The operator reads a bounded snapshot and constructs four immutable requests. Each strategy receives only its own account summary and the same released features. A durable dispatch ticket binds the slot, configuration, request hashes and call budget. No model invocation runs in a database transaction.

The first three decisions commit before one simultaneous review. Consensus has its own sizing, vote record, holdings and independent risk checks. Only the coordinator converts validated actions into proposals. An authorization is still required for every discretionary submission. Decision IDs join first and final recommendations to proposals, policy decisions, orders and posted fills.

The ledger and risk audit are reconciled on the execution path. Entry loss planning now covers a modeled protective exit. Uninterrupted execution is admitted only in the registering process. Reopening a connection in that process still verifies the binding and both journals.

## Task 006 | Offline execution

The [simulation report](TASK_006_REPORT.md) defines the clock, economics and regression examples. The operator registers the execution model, verified ledger prefixes, universe, release chain, dataset, calendar and risk profiles. A dry registration has no execution model. Each execution transaction checks the registration, reconstructs open orders and verifies both journals. Every discretionary transfer consumes one state-bound permit while retaining the original reservation. Protective orders use separate controller grants against actual filled holdings.

The scripted runner supplies a matched stream of explicit UTC clock ticks. Providers supply point-in-time observations, coverage, actions and immutable identity. Apply deadlines and effective corporate actions before matching. Evaluate existing protection before conflicting discretion. Recheck pending risk before buying. Update FIFO lots, counters, protection, cost attribution and audit in the same SQLite transaction. New proposals follow settlement. One discretionary order per portfolio and one aggregate protective stop per held instrument bound contention.

The local JSON report uses English status codes, explicit simulation mode, UTC timestamps, USD rational strings, nullable metrics and stable evidence references for the future Risk Center and Trading Floor. No frontend or live adapter is included.

## Task 005 | Independent authorization

The operator supplies a simulation clock and a trusted offline provider. A proposal is data only. It has no policy, evidence override, administrator flag or executable callback. The [controller](mad_trader/risk/controller.py) takes an experiment identity at construction. Explicit registration validates the four books and persists four operator-selected policies once. Subsequent requests reconstruct those policies from the registered configuration. Use a new reviewed experiment for changes.

### Single transaction boundary

The ledger opens a SQLite immediate transaction before reading either journal. The risk journal records ordered, hash-linked JSON events. The run row pins the last sequence, hash, configuration, halt flag and generation. Reconstruction verifies both and derives outstanding permits from authorization and terminal records. A mismatched run, chain or head cannot grant authority.

1. Record the typed proposal. Reconstruct the verified portfolio and sweep its old authorization against the injected clock. Gather point-in-time evidence and evaluate independent checks. Record accounting sequence, state hash, market sources, selected revisions, policy limits, evaluated values and reasons.
2. A veto or an evidence block grants no new hold or permit. Approval commits a ledger reservation and the corresponding authorization in the same transaction. The authorization records both the evaluated state and the exact post-reservation sequence and state hash. A portfolio admits one outstanding permit because any second reservation would change that state. Other portfolios remain independent.
3. Only the test harness can request dry consumption through the supported interface. The supplied identifier must resolve to an active journal entry with the identical proposal. Recheck state, generation, expiry, policy and current market fingerprint under lock. A mismatch in caller intent rejects the request. A stale binding invalidates the permit and releases its hold. A successful dry consumption also releases the hold and produces no order or fill.
4. The operator can cancel or call `sweep(clock)` for all portfolios. Expiration uses an exclusive deadline. The clock moves only through explicit operator calls. A stored hold can remain until a tick or relevant operation, but an expired permit cannot be consumed.
5. The master halt shares the writer lock. It invalidates permits, releases all remaining local holds across the four books and commits a generation-one receipt. No new grants follow that receipt. Halting again returns the original receipt. No reset path exists.

The [implementation report](TASK_005_REPORT.md) defines session accounting, thresholds, conservative assumptions and exact test cases. The original Task 002 replay latch remains independent of this run-scoped transaction boundary.

### Income evidence

The accounting fixture adds a separate synthetic payment schedule to the immutable announcement. A declaration requires effective time, payment time and rate. The writer validates scheduled postings against announcements visible at the posting instant. Valuation verifies the reverse direction as well, including missing entitlements, unmatched receipts and cash-only coverage. The legacy unscheduled late-report import exists solely for historical accounting replay. It cannot provide validated income for a risk decision.

## Task 004 | Accounting and price eligibility

### Market data boundary

The repository retains an identifiable rejected slot's instrument ID, interval, start, revision and receipt time. The provider filters by availability first, then suppresses candidates at or below an invalid revision for that slot. A higher valid revision can restore it. Unidentifiable malformed payloads remain visible in arrival diagnostics.

Use `Snapshot.complete` to check a historical window for unfinished time, gaps, unknown sessions and unsupported membership. Use `provider.mark(id, at)` for a new decision. This reads the latest completed slot in the exchange session, checks actual age against the decision instant, and never carries an old price across a missing latest slot. A valid recent mark may coexist with earlier gaps. A previously complete window may be stale now.

`sealed_through` exposes the full loaded horizon. `coverage(at)` identifies the first release sealing that instant, source, body checksum and inclusive seal. Beyond the final seal the result is provisional and decision marks are unavailable. These additions leave canonical v1 snapshot bytes unchanged.

### Journal and reconstruction

[Ledger](mad_trader/accounting/journal.py) uses standard-library SQLite. Initialization atomically opens four independent streams. The compound key is experiment, portfolio and sequence. Unique event ID and idempotency key constraints apply inside each stream. UTC posting times never decrease. Sequence resolves ties. Version 1 events contain the posting time, operation, USD currency and a closed payload schema. Requests use decimal strings. Exact retries are no-ops, while conflicting IDs, keys and reused fill references fail.

Each write takes a SQLite immediate transaction before checking state. The reducer reconstructs the stream in sequence, validates hashes and balances, and compares the stored projection byte for byte. It applies the whole new batch, appends journal rows and updates the derived head within the same transaction. An exception rolls back every row in the batch. Update and delete triggers protect journal rows. Head rows are rebuildable projections. No automatic repair occurs on mismatch.

The event digest chains scope, sequence, previous digest and canonical event text under SHA-256. The state digest covers the sorted projection including sequence, stream identity and chain head. Exact fractions are reduced strings. For historical reconstruction pin both UTC cutoff and sequence, especially for same-time entries. Preserve market releases, rule versions, freshness tolerance and interval alongside the valuation. A returned state is detached. Changing it cannot write to SQLite.

### Posting and valuation rules

The [reducer](mad_trader/accounting/postings.py) consumes cash and sell holds by instrument. A cash hold includes expected fees. A purchase creates one FIFO lot with capitalized fee. A partial sale removes exact proportional basis from the oldest lots and deducts its fee once from proceeds. Zeroed hold references stay consumed. Explicit release frees unused amounts. The [report](TASK_004_REPORT.md) details precision and correction policies.

The [valuation layer](mad_trader/accounting/valuation.py) checks raw marks, effective splits, dividend status, currency and instrument identity. It retains market provenance. Missing or inconsistent marks yield an unavailable total and per-instrument reasons. With a complete valuation, cash plus receivables plus invested value equals equity. Reservations belong to cash or holdings and add no extra value. Net profit equals realized plus unrealized profit and earned income, including unpaid income exactly once. Returns use starting capital with no external flows. Gross exposure is long market value divided by nonzero equity. Maximum drawdown is the greatest fractional fall from the opening balance or any later sampled peak. An incomplete series has no drawdown result.

### Future authorization boundary

Task 005 introduced dry consumption. Task 006 adds a separate simulated handoff that preserves the reservation through execution. Keep the writer isolated from strategies. Reconcile partial and duplicate fill identifiers against the authorized order. Corrections need separate operator authority and recorded evidence. No public posting or order endpoint exists.

## Task 003 market data boundary

The [provider protocol](mad_trader/market/contracts.py) supports discovery, raw history, snapshot queries, arrival diagnostics and capability reporting. Only [SyntheticProvider](mad_trader/market/provider.py) is implemented. No original bar schema or replay digest changed.

### Two clocks and identity

- Event time describes when a bar starts or a change becomes effective. Availability is the earliest instant the research process may learn it. Both use aware UTC. Listing membership is keyed by a stable instrument ID, independent of ticker. Discovery first restricts availability, then selects the latest effective change and its highest revision. An inactive listing ends membership. Ambiguous winning metadata fails closed.
- A snapshot requests a half-open bar window, interval and inclusive information cutoff. Only complete bars fully within the window and available by the cutoff can appear. A later cutoff can reconstruct a corrected view of an earlier window. To reproduce a historical decision, use its original cutoff for every lookup. Never substitute a later corrected snapshot into an earlier decision.
- Each observation links to its source, release/line identifier, revision and availability. Raw history preserves all structurally valid visible arrivals, including questionable observations, for audit. Use selected samples and quality flags for research. The highest eligible revision wins within each instrument, start and interval. Identical repeats are flagged and collapse to the earliest receipt. Conflicting values at the highest revision suppress the slot until a higher valid revision arrives.

### Sessions and quality

The synthetic calendar defines explicit regular and early sessions in America/New_York. Convert local boundaries to UTC using the system timezone database. Missing coverage remains unknown. Generate expected slots from the session open only while the whole interval fits. Skip closed sessions. Report missing bars without filling prices. Surface inactive IDs, calendar failures, off-grid observations, invalid payloads, duplicate arrivals, conflicts and out-of-order starts. Compute staleness from the most recent usable bar end within each requested session, measured against the earlier of session close, window end and cutoff. No usable mark after an expected completion also flags stale. The five-minute tolerance is configurable.

### Storage and adjustments

The [local repository](mad_trader/market/repository.py) reads a pinned sequence of JSON Lines files. Each header declares schema version, source, release number, inclusive seal time, SHA-256 of exact remaining bytes and SHA-256 of the entire preceding file (zeros at inception). New records must arrive strictly after the prior seal and no later than their own seal. Never backdate a correction. Append another release and retain the original. These checks detect drift, not malicious replacement of an entire chain. Pin the source revision externally for trusted reproduction.

Malformed observations with known receipt times are quarantined. Untrustworthy envelopes or invalid reference data prevent loading. Query digests cover canonical snapshot content, including window, cutoff, observed revisions, diagnostics and applicable actions. A later release hash is intentionally excluded so appending future data preserves earlier snapshot bytes.

Split ratios are new shares per old share. Divide each prior raw OHLC value by the product of known, effective ratios using exact fractions. Round once to eight decimal places, ties to even. Never adjust raw volume, positions or cash. Report cash dividends separately. The adjusted view measures split-normalized prices and excludes dividend reinvestment.

## Implemented offline boundary

The `mad_trader` package depends only on Python 3.12. Frozen dataclasses validate concrete domain types and version 1. No legacy modules, framework, vendor SDK or account are imported. A future API adapter can validate transport schemas with Pydantic and translate to these values. No API server is required for replay.

- **domain.py** defines immutable USD money and prices, positive fractional shares, stocks, nonleveraged ETFs, bars, experiment settings and four independent initial portfolio balances. The default experiment allocates USD 100 to each. Proposal, decision, authorization, order and fill records link to their predecessors. These records enforce structural constraints only. They cannot grant authority or move funds.
- **replay.py** parses only the synthetic input schema. The caller injects a UTC simulation clock and a manifest with the expected visible input hash. The clock moves forward or stays equal on a tie. Replay produces market events only.
- **stop.py** provides an independent one-way SQLite latch per run. A fresh handle is disarmed. Explicit start requires a new file. A separate local handle can persist a halt. A missing, locked or invalid database blocks progress. A guarded replay checks before every clock advance. A halt terminates that stream without liquidation or reset. This is a cooperative event boundary, not an atomic order gate. The stateless CLI is an input inspection tool with no running portfolio or execution path.

### Version 1 reproducibility rules

1. Use the reviewed source revision, Python patch version, synthetic fixture, interval, UTC window, experiment ID, capital and input hash to describe a run. There is no randomness. The event digest covers released data only. Keep the manifest alongside the digest to distinguish different experiments with identical events.
2. Parse strict JSON Lines with explicit fields and UTC times ending in Z. Bar start is inclusive. End is start plus the configured integer seconds (1 through 86,400). Availability may equal or follow completion. Reject missing fields, duplicate keys, invalid OHLC, nonpositive prices and negative volume. Validate source rows before filtering. The fixture labels are trusted synthetic classifications.
3. Keep only records available at or before the inclusive cutoff. Order by availability, then start, then ASCII symbol. Require one instrument definition per symbol and one bar per symbol/start. Reject visible pre-start bars, conflicting intervals and input digest mismatches before emission. Number events from one. Valid future records cannot affect a visible prefix. Malformed input fails the entire import, including malformed future rows.
4. Encode nested records as compact UTF-8 JSON with sorted keys, exact enum values, UTC timestamps with six fractional digits and Z, and plain decimal strings with redundant trailing fractional zeros removed. Normalize signed zero to "0". Append exactly one LF to each record. SHA-256 covers concatenated canonical visible bars for the input hash and concatenated canonical market events for the event hash. Exclude CLI summary lines and wall-clock time.
5. Accept at most 16 integer digits. USD balances have at most two fractional digits. Prices, quantities and volumes have at most eight. Reject excess scale, floats and nonfinite numbers without rounding. No monetary multiplication, fee calculation or conversion occurs. Future postings require an approved rounding policy before execution is introduced.

## Deployment and technology

Start with a modular Python 3.12 application, one authoritative simulation writer per run and a local HTTP interface. A single transaction boundary makes replay and recovery simpler. Add process workers for independent runs when profiling shows contention. Keep the same domain contracts on a later server.

| Layer | Recommendation | Reason |
|---|---|---|
| Contracts and API | Pydantic strict schemas, FastAPI, versioned OpenAPI and generated TypeScript client | Validate at the boundary and share types with the dashboard |
| Domain | Pure Python, Decimal or integer ticks, UTC instants, zoneinfo and a pinned exchange calendar | Reuse calculations while controlling time, rounding and half days |
| Transactions | SQLite with foreign keys and WAL locally, SQLAlchemy and Alembic migrations, PostgreSQL for concurrent hosted writers | Atomic reservations and uniqueness locally, row locks and separate roles on server |
| Research | Immutable Parquet partitions and DuckDB queries, local disk first, versioned object storage later | Efficient column scans without loading long histories into the ledger |
| Dashboard | React, TypeScript, Vite, accessible tables, interactive charts and server-sent events | Inspect runs and stream updates without exposing trading tools |
| Quality and operations | Locked dependencies, pytest plus existing unittest, Hypothesis, Ruff, type checks, CI, structured logs and metrics | Detect boundary regressions and repeat environments. Add container deployment after local recovery tests. |

## Information flow and ports

1. **MarketData and NewsSource** adapters normalize instrument ID, venue, event time, bar end, publication, first receipt, revision, source and payload hash. Reject malformed OHLC, nonfinite values, negative volume and inconsistent clocks. Use effective-dated membership and corporate actions. Preserve raw and adjusted series separately.
2. **ReplayClock** releases records only after availability and bar completion. Where arrival is unknown, apply a disclosed conservative lag or exclude the record. Break ties by defined event priority, source sequence and stable ID. Process stop commands before new exposure. A fill cannot consume market information predating order eligibility.
3. **FeatureEngine** computes indicators once per snapshot. Link features to inputs. A **ModelProvider** can enrich deduplicated stories or critique a proposal. Persist validated responses, model and prompt versions, cost and availability. Replay consumes recordings without a model call.
4. **Strategy** receives a read-only snapshot and its portfolio. Return action, symbol, size request, stop, expiry, reasons and evidence IDs. Run three agents independently. A coordinator collects objections and final votes. Proposed consensus requires two matching directions, uses the smallest supporting size and abstains on incompatible protection or missing required evidence. Preserve original portfolios.
5. **RiskController** alone evaluates and reserves capacity. **Execution** accepts only an authorized instruction. **SimulationBroker** implements submit, cancel, status and fill events. Keep a separate optional Alpaca paper adapter behind a later approval gate. Use capability checks and reject unsupported semantics. No live adapter.
6. **Ledger** owns cash and positions. **Analytics** rebuilds views and performance. **ExperimentRegistry** stores candidate comparisons. It cannot change active policy.

## Deterministic risk and lifecycle

Profiles are immutable per run. Operator-approved global ceilings bound every profile. Invalid limits, absent required prices, unknown calendar sessions, unreconciled holdings or audit write failure halt admissions. Validate positive finite quantities, tick sizes and all money fields before comparisons.

- Calculate spendable cash as settled simulation cash less buffer and outstanding buy reservations. Check worst permitted fill plus fees against this amount, instrument and portfolio caps. Reject unbounded entries. Prevent simultaneous sells exceeding unreserved holdings.
- Compute planned entry risk as quantity times adverse distance from worst entry to stop plus cost and gap allowance. Require an executable simulated protective rule. Sum open and pending downside from current marks without counting the same reservation twice. Compare with remaining daily capacity after positive start-of-session equity loss, including fees and marked positions. Never increase capacity using intraday gains. Gate counts, blocked symbols, session windows and flat-by policy separately.
- A gap can exceed planned loss. Record the actual modeled fill and breach, halt further exposure and preserve the event. Never clamp losses to a configured cap. Evaluate reduce-only exits against ownership, stop state and order integrity without entry-only restrictions.
- Serialize per portfolio. In one transaction check the policy hash, portfolio version, snapshot freshness and stop generation, append the verdict and reserve authorized capacity. Bind authorization to exact order, run, state version, expiry and unique intent ID. On dispatch recheck under lock and consume once. Invalidate changed decisions and release obsolete reservations. Persist a veto with evaluated values and limits.
- Track proposed, vetoed or reserved, submitted, partially filled, filled, canceled, expired and rejected states. On each fill atomically update ledger, remaining protection, reservations and events. Cancel sibling exits on completion. Deduplicate by run, adapter and execution ID. Never resend unknown external submissions before reconciliation.
- **Emergency stop** latches durably, invalidates outstanding permits, cancels pending local orders, freezes the local clock and preserves balances and open positions for inspection. No automatic liquidation or restart. Require authenticated review, reconciliation and a recorded reset. A future remote paper adapter must reconcile in-flight fills and confirm cancellations even while halted.

## Execution and experiment design

A close-based signal becomes eligible only after observation plus modeled latency. Use the first tradable open strictly after eligibility for bar-only orders. No eligible bar means no fill. Apply adverse half-spread, slippage and fees, enforce price bounds and cap participation using observable volume. Defer excess quantity. Model gap stops at the worse available price, flag dual touches and evaluate stop-first plus sensitivity cases. Never invent a closing print during a halt. Record unresolved exposure at end of data.

Pin code revision, dependency lock, data checksums, calendar, policy, strategies, feature versions, model transcripts, seed streams, time ordering and cost assumptions. Keep operational timestamps outside the canonical event digest. Require matching digests after replay and crash recovery.

## Storage and public interface

Store runs, policy versions, snapshots, proposals, challenges, risk decisions, reservations, orders, fills, cash postings, checkpoints and operator actions with run-scoped keys. Append events with unique sequence, schema version, correlation and parent IDs, actor, event and receipt times, reason, payload hash and prior digest. Rebuild projections from the log. Correct errors by compensating events. Store large payloads by hash with access controls.

Partition bars by source, interval and date. Compact small files and retain immutable manifests. Maintain point-in-time instrument mappings. Keep licensed inputs only for permitted periods and mark a run unreplayable if required data expires. Back up ledger and manifests together and verify restore against known digests before hosting.

Proposed API surface under `/v1`

| Endpoint | Contract |
|---|---|
| POST /runs | Validated manifest and idempotency key return a run ID. Conflicting key reuse fails. |
| GET /runs/{id} and /runs/{id}/events | Summary and paginated or streamed history with sequence cursor |
| GET /runs/{id}/decisions/{decision_id} | Evidence, proposals, objections, policy checks and linked fills |
| GET /comparisons | Matched-run metrics, invalid comparison reasons and experiment costs |
| POST /runs/{id}/stop and /runs/{id}/reset | Operator-only audited commands. Reset requires current state version and reconciliation. |

No direct order, fill injection or model-controlled policy endpoint. Start with local-only access. Apply [security requirements](SECURITY.md) before remote operation.

## Task 009 | Local implementation

The [launcher](web/mad) stages React, TypeScript, Vite and D3 outside Git. FastAPI serves one static origin and versioned /api/v1 reads. Catalog rows separate source digests from checksums of enriched reports. Historical imports reproduce the accounting state or execution audit before attaching additional evidence. Snapshot projections use fractions and validated source timestamps. Browser chart coordinates are approximate. Source values remain exact strings.

Only explicit commands launch a spawned worker. Admission stays within the worker and its unique ledger. The API can persist a stop request but cannot mint a permit. The worker checks requests between steps, calls the independent controller, reads its durable audit back and records the matching receipt. Lost admission never schedules a restart. Display preferences and drafts live apart from the ledger.

The funding contract stores an ID, demo platform/account, exact amount, currency, purpose, optional instruction link, creation time, expiry, draft status, absent settlement evidence and unavailable reconciliation. Task 011 must negotiate broker-independent capabilities for a verified portal, hosted session, manual instructions or no method. Persist authoritative broker event IDs with unique constraints per account and currency. Reconcile intent matches and earmarks before releasing settled cash for allocation.

## Task 009.1 | Source selection and future host

The selector resolves a valid catalog entry before requesting one digest-bound snapshot. It uses AI Agents as the default recorded dataset and never submits a run command. Deep links and draft pages retain their own purposes. A dedicated unprivileged Debian LXC on the four-core Wyse is proposed. Build the production UI on the Mac and use a separate native Python 3.12 environment on Linux. Bound research to one job and reserve host capacity. [Measurements and estimates](DEPLOYMENT_READINESS.md) describe the 4 GB and 8 GB configurations.

## Task 010 | Synthetic session boundary

A separate spawned worker owns one bounded synthetic session. The authenticated API records a reviewed fixture fingerprint and resource limits, then requires a separate authorization. A file lock excludes other owners. A chained SQLite history records wall-clock transitions and a separate tip guards partial writes. Synthetic timestamps and the report digest exclude host time. A tick transaction serializes execution with stop delivery. The browser only requests transitions and reads projections. The local process supervisor polls independently.

The unified cash journal accepts identified pre-registration USD events. Matched deposits and paid dividends enter once. All sleeves share the one sealed balance. A controller-compatible ledger in a separate file uses only its Balanced slot for execution. Three mandatory positive opening slots contain isolated one-cent placeholders. They are never added to unified equity, strategy capital or reported cash. The original research books are separate. No execution route accepts a user-selected slot. Cross-check order cost, sales, fees, remaining cash, halt receipt and ledger digest. This is a bounded fixture bridge. A continuous clearing interface remains a separate design problem.

A limited offline research desk consumes synthetic prices and role enums. Its first round precedes objections, one revision and Consensus. Recorded and compatible mock responses cannot carry executable tools. Failure is an abstention. The allocator can retain cash. No recommendation, owner confirmation, approval fixture or research result grants execution permission. All proposals go through the existing risk and execution path. Operational learning remains disabled until independent custody, diagnostic gates and independent replication are available.
