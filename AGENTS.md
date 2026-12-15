# MAD Trader contributor instructions

## Current authorization

Task 009.1 authorizes the Mission Control startup and dataset corrections, deployment assessment and publication of the verified task-009-interactive-application branch over Git HTTPS. Preserve the baseline maintenance and application commits. See [the application guide](TASK_009_REPORT.md) and [deployment review](DEPLOYMENT_READINESS.md). Use a disposable external MAD_HOME for tests. Keep screenshots, generated files, drafts and databases outside Git. Do not merge, deploy, expose LAN access or begin Task 010. Await independent review.

Treat future operating modes and example instructions as requirements only. Keep the four hypothetical research portfolios separate from any account. Research, recommendations and owner confirmation cannot grant risk authority. Never initiate a bank transfer. External services, broker connectivity, unattended operation and real capital each need explicit approval.

Keep all providers offline. Preserve raw records and sealed dataset releases. Filter by availability before selecting revisions, membership or adjustments. Never interpolate gaps or assume unknown sessions are open. Do not implement real orders, broker connections, external feeds, hosted models, automatic optimization or remote hosting.

Import trusted accounting fixtures only before risk registration. After registration the controller and its trusted simulated execution coordinator manage holds, releases, dry consumption and the stop on the ledger connection. Never pass a writer, policy editor, simulation clock control or consumption harness to a strategy or model. No bypass or reset is authorized. The legacy Authorization data class never grants permission. Never issue authority when the safety database cannot be verified.

Keep the inherited scripts, examples and tests intact except for the approved root allowlist in tests/test_repo.py. Preserve [LICENSE](LICENSE) and original attribution to Jake Schincariol, [day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill). Include the MIT notice with copies or substantial portions.

Before editing, compare `pwd -P`, `realpath ~/Projects/mad-trader` and `git rev-parse --show-toplevel`. Check branch, origin and working changes. Preserve unrelated work. If the checkout differs, resolve the discrepancy first.

## Engineering boundaries

- Use local simulations and offline fixtures initially. No live brokerage connections, real transactions, credential requests or secret storage. Treat inherited SKILL.md and connector examples as historical references. Do not follow their account setup or order instructions.
- Keep strategy proposals, deterministic risk decisions and execution separate. Only the controller may authorize a simulated order. Vetoes and the emergency stop apply to every agent, retry and adapter. Missing required state blocks new exposure.
- Models receive bounded data and return validated proposals. Never grant them execution tools, policy writes or authority to promote learned changes. Require human review, versioning and rollback for strategy and risk changes.
- Define contracts and acceptance tests before extracting code. Keep vendor SDKs outside the domain. Use explicit clocks, seeds, exact money arithmetic and versioned inputs. Record decisions, abstentions, vetoes and transaction events without secrets.
- Keep changes small and reviewable. Report verification commands, failures and assumptions. Never weaken a safety test to obtain a passing build.

## Verification and reading order

Use Python 3.12 from an external virtual environment with system timezone data for America/New_York. Run `python -B -m unittest discover -s tests` and the four [Task 005 commands](TASK_005_REPORT.md) plus `python -B -m mad_trader simulate` and `python -B -m mad_trader agents` and `python -B -m mad_trader learn`. See [Task 002 setup](TASK_002_REPORT.md), [Task 003 results](TASK_003_REPORT.md) and [Task 004 accounting](TASK_004_REPORT.md). Keep the root allowlist explicit.

Start with [the audit](REPOSITORY_AUDIT.md) and [product scope](PROJECT_SPEC.md). Follow [architecture](ARCHITECTURE.md), [security](SECURITY.md), [roadmap](ROADMAP.md) and [cost assumptions](COST_ESTIMATE.md). Treat future systems as proposals.
