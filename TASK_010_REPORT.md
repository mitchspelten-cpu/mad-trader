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
