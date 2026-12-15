# Mitch' Automatic Day Trader (MAD Trader)

Task 008.1 · Offline baseline through Task 008 · Future product direction approved

## Owner mandate

MAD Trader will monitor markets and manage investments within owner-defined permissions. Optimize for evidence, risk discipline and net outcomes. Abstention, holding and retaining cash are valid. The owner controls capital, strategy permissions, investment horizons and emergency intervention. Only the owner funds the account through the broker.

The [product scope extension](PRODUCT_SCOPE_EXTENSION.md) specifies future requirements. The [roadmap](ROADMAP.md) places the interactive offline application first. Implementation of each phase requires separate approval. The existing [Learning Lab](TASK_008_REPORT.md) provides synthetic evidence only.

| Future workflow | Acceptance evidence |
|---|---|
| Supervise autonomous operation | Mission Control shows the environment, operating state, productivity and evidence for each decision. Protective actions and the stop remain independent of model latency. |
| Allocate a unified account | Reconcile settled funds and external flows once. Aggregate sleeves without duplicating cash or positions. Never add research balances to an account. |
| Manage positions across horizons | Each holding has a policy. Test overnight gaps and corporate actions separately. Reinvest only settled net dividends with authorization. |
| Research a security | Ask MAD resolves listing identity and presents sourced, timestamped evidence. Research alone cannot submit orders. |
| Direct an investment | Bind confirmation to exact terms, matched funding and management permissions. Expiry, eligibility, cost ceilings, vetoes and the stop remain binding. |

## Offline research scope

Give a researcher a reproducible answer to a practical question. Under identical market information, capital and execution costs, how do three strategies perform independently and after challenging one another? Every result should be traceable from an observed event to a decision and its simulated cash impact.

**Verified starting point.** The [repository audit](REPOSITORY_AUDIT.md) describes eleven command-line skills. Use the task reports to distinguish implemented offline workflows from planned capabilities.

## Task 002 owner decisions

- Each experiment initializes four independent portfolios named Conservative, Balanced, Aggressive and Consensus. Apply the same configurable starting capital to each. USD 100 per portfolio is the synthetic default.
- Use exact fractional quantities and explicit USD amounts. Introducing EUR will require a new supported currency and explicit conversion rules. Never combine currencies implicitly.
- Use configurable bar intervals, initially five minutes. Limit instruments to long-only stocks and nonleveraged ETFs. No shorting, leverage or derivatives.
- An independent emergency stop persists across restarts and fails closed. No automatic liquidation or restart.
- Use synthetic inputs only. No paid services, API calls, live accounts, execution or automated strategy changes. Alpaca paper requires a separate future decision.

## Required workflows and acceptance criteria

| ID | Workflow | Evidence required for acceptance |
|---|---|---|
| R1 | Configure an experiment | Save immutable initial balance, universe, time range, decision interval, execution assumptions, agent versions, seed and validated risk profile. Reject invalid or incomplete inputs before starting. |
| R2 | Scan and enrich | Rank eligible stocks and ETFs using completed bars, liquidity and technical indicators. Show freshness and exclusions. Attribute every news and sentiment feature to records available then. Missing sentiment is explicit. |
| R3 | Compare strategies | Conservative requires stronger confirmation and a smaller proposed allocation. Balanced uses baseline criteria. Aggressive can propose earlier or more frequent entries within the same hard ceilings. Version the numerical rules before evaluation. |
| R4 | Challenge recommendations | Capture independent proposals before sharing them. Allow one bounded round of evidence-based objections and revisions. Preserve dissent and log abstention on unresolved conflicts. Compare a separate consensus portfolio with all three originals. |
| R5 | Enforce limits | Check budget, reserved cash, per-order and aggregate exposure, loss limits, entry counts, session windows, protection and stop state on every action. Even unanimous proposals cannot bypass a veto. |
| R6 | Simulate and reconcile | Replay orders, partial fills, cancellations, fees and exits against a deterministic clock. Rebuild cash, positions and net performance from events. A duplicate fill has zero additional effect. |
| R7 | Inspect the dashboard | Show simulation mode, run controls, data age, risk headroom, stop status, watchlist, proposal history, objections, veto reasons, order timeline, exposure, equity curves and drawdowns. Drill from any fill to evidence and export a run manifest. |
| R8 | Learn under supervision | Produce offline candidate versions with change rationale, trial count, holdout results and adverse scenarios. Only explicit human approval can select a new version for future runs. Historical runs remain immutable. |
| R9 | Operate independently | Recover from interruption with the stop state preserved. Reconcile before resuming. Swapping model or simulation providers must pass the same contract tests. |

## Evaluation protocol

Give each independent portfolio and the consensus portfolio a separate copy of the same hypothetical budget, never a shared cash pool. Compare on matched dates, symbols, latency and fee schedules. Include cash and a fixed passive benchmark with consistent corporate-action accounting. Report net return, maximum peak-to-trough drawdown, turnover, exposure, costs, trade count, veto rate and sample uncertainty. Include idle sessions and failed runs. Label comparisons invalid when inputs differ materially.

Repeat with debate disabled and with deterministic features alone. Retain the more expensive model layer only if predeclared out-of-sample criteria justify incremental cost. Reproduction requires identical ordered economic events and balances from frozen inputs and recorded model outputs.

## Unresolved questions for review

- Which symbols, time period, benchmark and licensed dataset should define the first comparison?
- What per-trade risk, daily drawdown, maximum concentration and data-age limits should each approved profile use?
- What reconciliation and approval evidence should a future manual reset require?
- What monthly spending cap, storage retention, hosting region and dashboard access model are acceptable?

The inherited example amounts are test inputs only. No risk profile or external subscription has been approved.

## Task 009 | Central offline workspace

The [interactive application](TASK_009_REPORT.md) connects seven recorded demonstrations, isolated user-started synthetic work, local questions and instruction drafts. Add Funds follows [section 17](PRODUCT_SCOPE_EXTENSION.md#17-broker-hosted-add-funds). Saving, editing or canceling an intent must leave all four books unchanged. A future broker-hosted handoff requires separate approval. Payment credentials, transfers and custody remain outside MAD Trader.

## Task 009.1 | Acceptance and hosting choice

The primary experience is Mission Control. Use the last valid selection or AI Agents and keep historical synthetic data distinct from actual holdings. Archive management belongs in Learning Lab. The owner selected self-hosting on a Dell Wyse 5070 Slim. A 4 GB trial would run MAD Trader alone. Upgrade to 8 GB before considering Home Assistant in a separate VM. See [deployment gates](DEPLOYMENT_READINESS.md).

## Task 010 | Authorized offline demonstration

Preserve the eleven destinations and four independent research books. A separate unified synthetic USD session permits one owner-reviewed PINE instruction and a fixed synthetic transfer. The owner selects a reserve, research cadence and request bound before confirming. Authorization is a separate action. The session stops permanently. Manual drafts and unresolved identities remain inert. PINE and BASK are synthetic. Ask MAD creates local reports and labeled intents, never external research, an order authorization or a payment. Only synthetic intraday entries are supported. Operational activation remains prohibited.
