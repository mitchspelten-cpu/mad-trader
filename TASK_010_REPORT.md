# Task 010 | Local verification

This branch is for independent offline review only. The approved parent is 27f1fdb5f492de3621d4940bd8c80afc2fe2b656. No deployment, publication, broker, payment, paid AI or operational trading is authorized.

## Reproduce

Use the external Python 3.12 environment and web lockfiles from Task 009. On Linux set MAD_HOME explicitly. Use an isolated private directory outside the checkout. The following commands assume the environment is already installed. On a new development machine use the setup procedure in TASK_009_REPORT.md first. Setup requires package access. Tests and synthetic inference require none.

```sh
bash web/mad test
bash web/mad build
PYTHONPATH="$PWD/web/offline" bash web/mad record
PYTHONPATH="$PWD/web/offline" bash web/mad integrated
bash web/mad enroll
bash web/mad start
```

The integrated command isolates its own temporary catalog, enrolls a random disposable identity, logs in via the ASGI test client and separately confirms and authorizes. It runs a real child and verifies the durable halt after reopening. Do not enroll the test owner in personal storage. For the interactive application use a private terminal for enrollment and http://127.0.0.1:8765 for sign-in. Never enter brokerage information. Under Executive Orders review the synthetic PINE terms and confirm, then explicitly authorize. One session per workspace. Closing the tab leaves the worker running. An emergency stop never triggers liquidation. Review evidence under Mission Control and Risk Center.

For Chrome use a different newly prepared MAD_HOME with only seven recorded demonstrations, the installed dependencies and a production build. Create an empty browser-test-only marker there. Set MAD_TEST_PORT=8766 and MAD_HOME in both shells. Run bash web/mad start and then bash web/mad browser. The browser harness enrolls a disposable random owner and writes screens and layout directories under the external web folder. It intentionally consumes one session. Never reuse that directory as owner storage.

## Interpretation

The demo opens with 75 USD. A pending promise adds nothing. The settled deposit adds 20 USD once even after duplicate delivery. A synthetic previous entitlement pays 6 USD gross less 1 USD withholding. Registration therefore seals 100 USD. Of this, 20 USD belongs to the reviewed instruction and 5 USD to reinvestment. The run purchases PINE for 2.014 USD, BASK for 1.6132 USD and owner-directed PINE for 2.014 USD. The protective sale of BASK returns 0.988 USD. Purchase costs and proceeds include the modeled fees. The report retains the loss.

Cash equals 95.3468 USD. Remaining dividend cash is 3.3868 USD and owner funds are 17.986 USD. Unassigned cash is 73.974 USD before the discretionary reserve. Holds, pending deposits and receivables end at zero. The remaining 0.4 PINE has basis 4.028 USD and market value 4 USD. Equity equals 99.3468 USD. Realized loss is 0.6252 USD, unrealized loss is 0.028 USD and session return is -0.6532%. The four fills include a protective sale. The risky instruction probe is vetoed. A mock timeout abstains. The bounded worker surrenders admission, requests a halt, checks the independent receipt and reopens the ledger without resuming. A separate kill test covers genuine process termination during a reservation.

## Boundaries

The executable path is deliberately limited to the identified synthetic instruction and approved fixture. Arbitrary natural language, manual Add Funds forms and free-form orders remain drafts. No real company resolution or external monitoring. Watchlist and monitoring requests are saved local intents. Provider request and spend guards apply within a desk lifetime. Costs without a price schedule are unknown. Deadlines are exercised using recorded elapsed times. No asynchronous commercial transport or durable cross-process billing system is enabled.

A single bounded worker schedules synthetic ticks. Long-running market surveillance, recurring learning jobs, live portfolio clearing, currency conversion, overnight execution and autonomous policy promotion remain disabled. The learning schedule records when a task is due. Actual Learning Lab runs require separate explicit initiation. Settlement matching precedes registration. There is no mid-run balance injection. A one-way stop, cancellation, quarantine and fresh isolated test workspaces replace any automatic restart. Only intraday policy is executable. Return helpers require pre-flow valuations or supported equal-period contributions. No extrapolation from sparse valuations.

See ARCHITECTURE.md for the single addressable execution slot and SECURITY.md for trust boundaries. See DEPLOYMENT_READINESS.md for the proposed Linux installation, health checks and tested cold backup process. No new Python or npm packages. Python standard-library scrypt uses the platform crypto implementation. Backup requires the host OpenSSL-compatible CMS utility, tested with LibreSSL 3.3.6. Systemd, Caddy and uv are staging proposals only. No package or service was installed. Original MIT attribution remains intact.

## Local commits and verification

| Milestone | Local implementation commit | Coverage |
| --- | --- | --- |
| 010A | 36e599ff1ca138229a595b12d8f12a93794ec05e | Local owner, request security, projections and cancellation |
| 010B | a25c3076551cc4caed4df84468d21a1b78981a4f | Supervisor, stop serialization, recovery witness |
| 010C | ec43fff0364415e76cf21dff026ac623f336e983 | Unified funding, settlement, limits and returns |
| 010D | 782f13246f755950e82a4d8b05c6653eaf4e0a70 | Instruction review, matching and income |
| 010E | d555bce852fee977a5f344ec9139c64cc5e6c23b | Offline research providers and budget guards |
| 010F | c8a97490291ab7f5711c70b2d4a8a18a68a60f95 | Integration, recovery, dashboard, Linux preparation and adversarial coverage |

At the implementation commit, 557 Python tests passed in 110.387 seconds with the socket guard active. This includes the original 521 tests. Nine Node tests passed including all eight original checks. TypeScript and the production Vite build passed. One Playwright Chrome scenario passed across 11 destinations and widths 320, 390, 768, 1024, 1280 and 1440. It covers enrollment via the disposable harness, login, session loss, logout, historical views, stop feedback, authorization, reloading during a session, synthetic research, cash, equity and reinvestment. Reviewed rendered desktop and mobile screenshots. The 42 primary and 44 layout captures stay outside Git.

During development a protective sale incorrectly reduced the cost attributed to an owner buy. Proceeds are now posted separately. A crash test caught an attempt to reopen execution before a terminal halt. Recovery now invokes the controller first. Chrome detected a research response serialization failure after a successful save. Canonical serialization and a regression assertion address this. No known failing checks remain on the tested host.

Mac arm64 measurements for the isolated authenticated demo include the Python client, server logic and child processes. Across 53 process-tree samples at approximately 150 ms intervals, summed RSS median was 110.25 MiB and peak was 189.45 MiB. Summed CPU median was 7.1% and peak was 107.4% on the one-core percentage scale. A separate timed run took 10.17 seconds including pacing. Shared memory may be counted more than once. These numbers exclude Chrome, Proxmox and other workloads. No Dell performance claim is supported.

The privacy review covered changed paths and commit additions, no-reply author and committer metadata, personal paths, credential patterns and generated artifacts. No embedded private credentials identified. No live integrations or subscription costs. The application still assumes a trusted local administrator. The browser test credential exists only for a disposable run. Real operator enrollment is separate.

### Reproducibility

The integrated report digest is `8acd494ea50975f09f9135f5c0426d074aa47b382d71d5155b536211687cb439`. Repeated runs matched byte for byte. Historical SHA-256 values were independently regenerated with networking blocked.

```text
replay 351b4926f71590708eb6899eabe500d33cfd19a827fb782b29122b997121e430
market-data 5500fbb432a03654b3e02f78292c7061897a8d31f76a30848bdc04148b0efe9d
portfolio 5d379a7f7473ac33eeb54719e432d2b7d9f64d5bd430a186a5269acef4099451
risk 44dffb415ef002ab9aae14d737d2fd4a57a53030f3a20534d308bff16bd26f9c
simulate 94f33712cd69f3c6feb887d85cf1084486808cf3cb5d6b41d05be7d4dcd7121a
agents 1833eaaaa982bbcfd7eb9998aa8a39e84348be1e0191214d1ad8c7dc50c2154b
learn f2d163e216b8dabeb67bdda2f8e0373ea6f68fedd42e1e5a590030ced0ee3a37
```

### Changed paths relative to the approved parent

```text
AGENTS.md
ARCHITECTURE.md
DEPLOYMENT_READINESS.md
PROJECT_SPEC.md
ROADMAP.md
SECURITY.md
TASK_010_PROGRESS.md
TASK_010_REPORT.md
UI_SPEC.md
mad_trader/app/api.py
mad_trader/app/auth.py
mad_trader/app/backup.py
mad_trader/app/capital.py
mad_trader/app/demo.py
mad_trader/app/instructions.py
mad_trader/app/jobs.py
mad_trader/app/research.py
mad_trader/app/session.py
mad_trader/app/store.py
mad_trader/app/supervision.py
mad_trader/app/views.py
mad_trader/learning/lab.py
tests/test_app.py
tests/test_backup.py
tests/test_capital.py
tests/test_desk.py
tests/test_intent.py
tests/test_owner.py
tests/test_repo.py
tests/test_session.py
tests/test_supervision.py
web/app.spec.mjs
web/browser_check.py
web/common.tsx
web/deploy/Caddyfile
web/deploy/mad-check.service
web/deploy/mad-check.timer
web/deploy/mad-trader.service
web/deploy/probe.py
web/drafts.tsx
web/format.mjs
web/format.test.mjs
web/mad
web/main.tsx
web/reports.tsx
web/style.css
web/unified.tsx
```

### Remaining gates

Independent review comes first. The Linux probe, cgroup pressure and recovery tests on the selected hardware, gateway isolation and disaster recovery drill remain open. No operator can promote a learned strategy. No external API or broker may be enabled without a separate decision on credentials, provider pricing, privacy, independent safety validation and reconciliation. The proposed Task 011 begins with read-only paper-account contracts and recorded settlement fixtures after approval. No Task 011 work was performed.
