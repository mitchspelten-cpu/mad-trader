# MAD Trader security and safety

## Future operator and service boundaries

Apply the [owner mandate](PRODUCT_SCOPE_EXTENSION.md) through separate typed permissions for read-only research, configuration, investment instructions and safety actions. Authenticate the operator and require appropriate confirmation for sensitive changes. Preserve independent, immediate stop access. Fail closed on missing safety state. No model dependency, automatic liquidation, automatic restart or implicit stop reset is permitted.

Treat external news, documents, retrieved text and model outputs as untrusted data. Isolate research workers from credentials, command dispatch, policy writes and order submission. Validate interpreted requests against typed schemas and permissions. Natural language cannot change a risk limit or submit an order. Test hostile instructions, replayed confirmations and stale identity sessions.

Bind confirmation to the owner, immutable instruction version, listing, currency, maximum spend including costs, funding source, expiry and position policy. Changed terms require new confirmation. Verify settlement, eligibility, market restrictions, permissions and the independent risk decision before submission. Never initiate bank transfers. Log transitions, evidence and vetoes with sensitive fields protected and credentials excluded. Reconcile uncertain outcomes before retrying.

Operator identity assurance, confirmation expiry, audit retention and deployment isolation require design review. No external service, broker access or real funds are authorized by this specification.

## Task 008 | Research isolation

Keep the registry and research ledgers in an isolated operator-controlled directory. Never point an evaluation at an active experiment. The only approved adapters for hypotheses are finite rules and recorded data. Their input is an aggregate training summary. Validate the entire allowlisted response before registration. A candidate cannot supply executable code, alter risk limits, approve itself, access a held-out provider, change a running strategy or clear a stop.

Local approval checks a capability held by trusted operator code. A designation is an audit label. It provides no independent identity authentication. Protect registry files with OS access controls. SQLite triggers and digests detect ordinary inconsistency but cannot resist unrestricted filesystem replacement. The disposable acceptance demonstration uses its own operator and a separate fixture registry. Do not treat its decisions as human approval for research candidates.

A consumed test cannot be unspent after cancellation, interruption or an unfavorable result. Retain the selection registry and independent evidence. Regenerating a synthetic test with a different process or directory repeats that test and supplies no independent evidence. Any further tuning needs a new, independently seeded holdout.

## Task 007 | Interrupted runs and untrusted decisions

A running executable experiment requires volatile admission in the registering process. If that process exits, a fresh process must refuse execution even when the last durable state says running. Forked workers cannot inherit permission through a copied registry. An unsuccessful stop also removes admission and latches the path and experiment locally. A storage outage can make a durable stop receipt impossible.

After an interruption, isolate writers and retain the original store. The operator must compare the verified ledger and risk journal to independent checkpoints, inspect open orders, grants and balances, and verify or retry the terminal halt with a monotonic operator clock. A new approved experiment requires a distinct identity. There is no automatic admission, reset or in-place continuation of an interrupted run.

Only allow trusted local deterministic code and recorded response data. Supply a bounded immutable evidence value and an individual account summary. Never supply providers, execution callbacks, credentials, clocks or database handles. Reject unknown response fields and unsupported reason codes. Persist validated structured outputs and failure codes only. Threads and frozen objects are cooperative boundaries. Do not load arbitrary model code into the process.

## Task 006 simulation boundary

Use only a trusted, single-process local operator and a dedicated experiment database. Untrusted proposals cannot supply fill prices, volumes, stop grants, order states or policy changes. Only the trusted simulated coordinator can transfer a verified permit and reserve actual shares against a controller-owned protective grant. Do not expose its clock, database or provider to a strategy. Do not run competing processes on the same experiment.

The master stop atomically cancels discretion and protection, invalidates permits, releases holds and writes its receipt. A failed stop returns `STOP_UNCONFIRMED` through the execution interface. All local handles for that path and run must remain frozen. Isolate the storage, verify the journal and retry the halt to obtain a durable receipt. The process latch cannot survive process loss or coordinate another host. After an uncertain shutdown require explicit operator reconciliation before any further use. There is no resume or reset command.

A valid SHA-256 chain cannot defend against a writer capable of replacing an entire database. Retain independent reviewed checkpoints before introducing untrusted workloads. The current simulation has no live endpoint, credentials, order transport or external price feed.

## Task 005 offline trust boundary

Only the trusted local coordinator owns the database, provider, run registration and clock. Treat proposal contents as untrusted. Do not expose the accounting writer, synthetic harness, policy initialization or database connection to strategies. The supported fixture writer refuses postings after registration. Neither Python private methods nor deterministic permit identifiers defend against arbitrary code running with the same filesystem access. Hashes detect inconsistent records but do not authenticate a maliciously rewritten database.

Before introducing untrusted execution, isolate the controller and writer at the process and operating-system level. Provide authenticated, portfolio-scoped commands and independent audit checkpoints. No agent or operator override, stop reset or remote API exists in this task.

A locked, missing or inconsistent safety store cannot authorize or consume. If the stop transaction fails, treat the stop as unconfirmed, suspend the caller, isolate workers and retry after storage recovery. Verify a committed receipt before asserting a durable halt. An already committed consumption may precede a stop in the serialization order. The harness creates no execution side effects.

Task 001 • Proposed controls and review gates

## Current exposure

The [audit](REPOSITORY_AUDIT.md) identifies mutable JSON state, manual approvals, optional paper configuration and separate portfolio and log writes. The inherited broker example contains placeholders and describes an external connector. A user-supplied reply or local digest cannot authenticate an operator. The original CLI assumes a trusted local user. No compromise was established.

**Current boundary.** Offline simulation only. Do not request, store or use API credentials, install broker connectors, access live accounts or initiate real transactions. Do not run inherited setup instructions. No external model dependency is required.

## Threats, required controls and verification

| Threat | Proposed control | Required negative test |
|---|---|---|
| An agent, operator client or retry bypasses risk | Expose proposal contracts only. Restrict ledger writes to controller and simulation engine. Revalidate exact intent and state under lock. | Unanimous vote over budget, altered quantity, expired approval and concurrent last-dollar requests cannot exceed limits. |
| Stop races with queued work | Persist a monotonic stop generation and check it at admission and dispatch. Default halted on unreadable state. | Stop between approval and dispatch, restart and replay the old permit. No new order is accepted. |
| Corrupt, late or fabricated data | Validate provenance, sequence, timestamps, finiteness, units and schema. Quarantine suspect records. | Missing source times, future bars, NaN, stale prices and conflicting duplicates block affected entries. |
| News text steers a model or dashboard | Treat text as untrusted data. Strip active content, escape rendering, constrain output schema and evidence IDs, deny model tools and privileged writes. | A headline asking for policy changes has no side effects. Invalid output results in abstention. |
| Malicious archives, PDFs or dependencies | Bound download, expansion, CPU, time and memory. Sandbox parsers without network or secrets. Pin and review dependencies and scan additions in CI. | Oversized and malformed fixtures fail closed without partial imports. |
| Duplicate fills, log loss or tampering | Unique fill IDs, atomic postings, append-only permissions, protected backups and independently stored digest checkpoints | Replay a duplicate, interrupt a commit, alter a snapshot and restore. Verify balances, detect mismatch and block resume. |
| Unauthorized dashboard access | Loopback by default. Before hosting require TLS, authenticated operator and viewer roles, origin checks, CSRF safeguards, rate limits and audited access. | Viewer cannot reset, start or mutate runs. Cross-origin commands fail. |

The model boundary follows [OWASP guidance on prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html). Process separation is required before accepting untrusted third-party agent code. A local database owner can rewrite local history. Independent checkpoints are necessary for stronger tamper detection.

## Data handling and future paper integration

Minimize stored text, redact personal identifiers and exclude secrets, account details and private holdings from prompts, exports and telemetry. Track rights and retention by source. Add ignore rules and secret scanning before generating local state. Retain decision evidence, policy versions, model output and transaction links under restricted access. Never log hidden model reasoning. Store concise reasons and cited evidence.

A future paper connection requires a separate scope decision, approved credential handling outside this repository, endpoint allowlisting, paper-account verification, least privilege and an isolated adapter. Reject arbitrary base URLs and live modes. Test against a fake transport first. Unknown remote state blocks further submissions until reconciled. The current task authorizes none of this connectivity.

## Incident procedure

1. Latch the stop, isolate affected workers and disable outbound access. If storage is unavailable, stop the process and keep restart disabled.
2. Preserve restricted logs, run manifests and checksums. Identify affected runs, last trusted sequence and outstanding reservations. Report privately to the project owner with sanitized reproduction details.
3. Reconcile from the last verified checkpoint. Record corrections as events, invalidate compromised results and test the failure case.
4. Require documented operator review and explicit reset. Never resume on a timer or model recommendation.

**Open decisions** include a private reporting channel, retention periods, recovery objectives and hosting identity provider.

## Task 009 | Local trust and funding

The application accepts loopback Host values on port 8765. Browser commands must originate from that exact HTTP origin with an explicit local action header, JSON content type and bounded body. No cross-origin access is enabled. Trust depends on the local operator and private filesystem. Other local processes can supply those headers. Production authentication, independent evidence custody and remote access remain out of scope. Never enter secrets or personal banking details into free-text drafts.

MAD Trader must never receive money, collect payment cards or bank credentials, initiate a payment or transfer, or trust arbitrary redirects. Task 009 accepts no payment URL or operational method. Before a future handoff, validate the actual broker, account, jurisdiction, exact HTTPS host and permitted path. Reject arbitrary destinations, unverified redirects and invented payment details. Neither browser return nor payment callback proves settlement. Reconcile broker identifiers once against settled funds. Stop processing remains independent of all funding workflows.

## Task 009.1 | Self-hosting gate

The proposed Proxmox guest must keep the same loopback restrictions. Deny inbound service access. Authenticated operator controls, a reviewed private access gateway, trusted restore checkpoints, dependency review and Linux isolation tests are prerequisites to LAN or remote use. Preserve emergency intervention during disconnection. Never infer permission to resume after a power cycle, deployment or restore. Consult the [home server guide](DEPLOYMENT_READINESS.md) before considering any infrastructure work.

## Task 010 | Owner and recovery

Enroll once at a private terminal. No web bootstrap or default password. Python scrypt uses N 131072, r 8, p 1, a random 32-byte salt and one concurrent derivation. Five unsuccessful admissions in five minutes block further attempts. A successful login resets the counter. This local throttle can deny availability during abuse. Protect physical and OS access. Random session tokens are hashed in SQLite. An opaque HttpOnly SameSite Strict cookie lasts one hour. Logout revokes the row. The UI holds its CSRF value in memory. Private HTTPS mode uses a Secure host-only cookie. Local HTTP depends on a trusted host and cannot isolate another service sharing its hostname. Never use development mode for remote access.

The API checks Host, Origin, cookie, command allowlist, CSRF, size and strict request schemas. The single owner holds read, display, research, draft, confirmation, simulation, stop and recovery capabilities. Strategy promotion and unrestricted operational changes are disabled. The audit stores command IDs, UTC times, actor, route, target references where available, request hash, authorization and HTTP outcome. Repeated IDs conflict. A pending result needs evidence review before a retry. Authentication bodies are never journaled. Do not enter secrets in notes or drafts. The catalog contains private owner data and is not an immutable external audit service.

Stop acknowledgement requires a durable independent risk receipt. Loss of communication is uncertain. An interrupted worker cannot restart. Risk Center can terminally halt an intact interrupted ledger and verify released holds. It cannot reset a halt or authorize further activity. A corrupt control history, unavailable receipt or rollback requires quarantine. A local witness does not defend against an administrator restoring all storage together. See DEPLOYMENT_READINESS.md. Keep the application loopback only.
