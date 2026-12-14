# MAD Trader contributor instructions

## Current authorization

Task 001 was reviewed at `62560f7db8814f5198d69561315cd6c8148c8abc`. Task 002 authorizes only the offline foundation, synthetic input replay, regression tests, local commit and documentation on `task-002-offline-foundation`. Do not push, merge or begin Task 003 without approval.

Keep the inherited scripts, examples and tests intact except for the approved root allowlist in tests/test_repo.py. Preserve [LICENSE](LICENSE) and original attribution to Jake Schincariol, [day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill). Include the MIT notice with copies or substantial portions.

Before editing, compare `pwd -P`, `realpath ~/Projects/mad-trader` and `git rev-parse --show-toplevel`. Check branch, origin and working changes. Preserve unrelated work. If the checkout differs, resolve the discrepancy first.

## Engineering boundaries

- Use local simulations and offline fixtures initially. No live brokerage connections, real transactions, credential requests or secret storage. Treat inherited SKILL.md and connector examples as historical references. Do not follow their account setup or order instructions.
- Keep strategy proposals, deterministic risk decisions and execution separate. Only the controller may authorize a simulated order. Vetoes and the emergency stop apply to every agent, retry and adapter. Missing required state blocks new exposure.
- Models receive bounded data and return validated proposals. Never grant them execution tools, policy writes or authority to promote learned changes. Require human review, versioning and rollback for strategy and risk changes.
- Define contracts and acceptance tests before extracting code. Keep vendor SDKs outside the domain. Use explicit clocks, seeds, exact money arithmetic and versioned inputs. Record decisions, abstentions, vetoes and transaction events without secrets.
- Keep changes small and reviewable. Report verification commands, failures and assumptions. Never weaken a safety test to obtain a passing build.

## Verification and reading order

Use Python 3.12 from an external virtual environment. From the repository root run `python -B -m unittest discover -s tests` and `python -B -m mad_trader`. See [Task 002 report](TASK_002_REPORT.md) for setup, expected hashes and the exact list of project additions. Keep the root allowlist explicit.

Start with [the audit](REPOSITORY_AUDIT.md) and [product scope](PROJECT_SPEC.md). Follow [architecture](ARCHITECTURE.md), [security](SECURITY.md), [roadmap](ROADMAP.md) and [cost assumptions](COST_ESTIMATE.md). Treat future systems as proposals.
