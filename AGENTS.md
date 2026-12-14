# MAD Trader contributor instructions

## Current authorization

Task 001 is documentation only. Wait for explicit audit review and approval before implementation. Preserve existing source, tests, examples, [LICENSE](LICENSE) and original attribution to Jake Schincariol, [day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill). Include the MIT notice with copies or substantial portions. Do not push or merge without approval.

Before editing, compare `pwd -P`, `realpath ~/Projects/mad-trader` and `git rev-parse --show-toplevel`. Check branch, origin and working changes. Preserve unrelated work. If the checkout differs, resolve the discrepancy first.

## Boundaries for future approved tasks

- Use local simulations and offline fixtures initially. No live brokerage connections, real transactions, credential requests or secret storage. Treat inherited SKILL.md and connector examples as historical references. Do not follow their account setup or order instructions.
- Keep strategy proposals, deterministic risk decisions and execution separate. Only the controller may authorize a simulated order. Vetoes and the emergency stop apply to every agent, retry and adapter. Missing required state blocks new exposure.
- Models receive bounded data and return validated proposals. Never grant them execution tools, policy writes or authority to promote learned changes. Require human review, versioning and rollback for strategy and risk changes.
- Define contracts and acceptance tests before extracting code. Keep vendor SDKs outside the domain. Use explicit clocks, seeds, exact money arithmetic and versioned inputs. Record decisions, abstentions, vetoes and transaction events without secrets.
- Keep changes small and reviewable. Report verification commands, failures and assumptions. Never weaken a safety test to obtain a passing build.

## Verification and reading order

Run `python3 -B -m unittest discover -s tests` from the repository root. The upstream root allowlist fails with the seven Task 001 documents present. Preserve that evidence until a scoped test update is approved.

Start with [the audit](REPOSITORY_AUDIT.md) and [product scope](PROJECT_SPEC.md). Follow [architecture](ARCHITECTURE.md), [security](SECURITY.md), [roadmap](ROADMAP.md) and [cost assumptions](COST_ESTIMATE.md). Proposed systems in those documents are unimplemented.
