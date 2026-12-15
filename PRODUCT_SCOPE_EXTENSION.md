# MAD Trader | Product scope extension

**Owner-approved direction · Task 008.1 · Documentation only**

The [Task 008 baseline](TASK_008_REPORT.md) runs offline. Sections 1–14 specify future behavior. Sections 15–16 set priorities and validation obligations. Each phase needs separate authorization. No broker connection, external service, unattended execution or use of real funds is approved here. The examples below are hypothetical and confer no authority.

Read alongside the [product specification](PROJECT_SPEC.md), [architecture](ARCHITECTURE.md), [security requirements](SECURITY.md) and [roadmap](ROADMAP.md). This extension governs future navigation and sequencing. Existing safety controls continue to apply.

## 1. Product Objective

MAD Trader is an autonomous investment and trading assistant operating within owner-defined constraints.

Its purpose is to identify and execute sensible investment opportunities with analytical coverage, speed, discipline and availability beyond what the owner can manually achieve.

The system must not maximize trading frequency.

Abstaining, retaining cash or holding existing positions are valid investment decisions.

The owner delegates routine investment decisions but retains control of capital, preferences, strategy permissions and emergency intervention.

## 2. Autonomous Operation

Design for continuously scheduled market monitoring and unattended operation on an approved server.

### Scheduled capabilities

- Market surveillance.
- Opportunity detection.
- Technical analysis.
- Fundamental analysis.
- News and event analysis.
- Multi-agent review.
- Automated risk authorization.
- Automated order submission within approved scope.
- Position monitoring.
- Protective execution.
- Dividend reinvestment.
- Portfolio allocation.
- Performance monitoring.
- Controlled strategy learning.

Separate time-sensitive deterministic execution from slower AI analysis.

Never delay protective execution or emergency-stop processing while waiting for language models.

### Operating states

- Running.
- Market closed.
- Monitoring only.
- Researching.
- Paused.
- Degraded.
- Reconciliation required.
- Emergency stopped.

Actual connectivity and unattended broker operation require later explicit authorization.

## 3. Trading Productivity

Add a permanent Trading Productivity section to Mission Control.

### Reporting periods

- Today.
- Yesterday.
- Last 7 days.
- Current calendar week.
- Last 30 days.
- Current calendar month.
- Current calendar year.
- Last 12 months.
- All time.
- Custom date range.

Support timezone-aware reporting.

### Filters

- Agent.
- Strategy.
- Portfolio.
- Instrument.
- Asset class.
- Investment horizon.
- Order origin.
- Simulation or paper environment.

### Required metrics

- Opportunities analyzed.
- Decisions made.
- Buy recommendations.
- Sell recommendations.
- Hold decisions.
- Abstentions.
- Risk vetoes.
- Orders submitted.
- Orders executed.
- Orders canceled or expired.
- Partial fills.
- Total fills.
- Closed trades.
- Profitable trades.
- Losing trades.
- Break-even trades.
- Win rate where meaningful.
- Realized P&L.
- Unrealized P&L.
- Net trading P&L.
- Transaction costs.
- Trading volume and turnover.
- Average holding duration.
- Decision latency.
- Execution latency.
- Dividend income.
- Cash allocated.

Clearly distinguish orders, fills and closed trades.

Never count one partially executed order as multiple independent trading decisions.

### Transaction evidence

- Instrument.
- Time.
- Responsible agent or owner.
- Original recommendation.
- Supporting evidence.
- Risk decision.
- Entry and exit.
- Quantity.
- Fees.
- Holding duration.
- Realized result.

Productivity statistics must never become an incentive to overtrade.

## 4. Unified Investment Portfolio

Retain Conservative, Balanced, Aggressive and Consensus as independent research portfolios.

Design a separate unified account architecture for future broker-connected operation.

Actual broker holdings and available funds form one authoritative portfolio.

Do not combine independent hypothetical holdings and present them as actual owned assets.

Support internal strategy allocations or sleeves.

Each unit of actual capital may be allocated only once.

Prevent overlapping reservations, duplicate ownership and double counting of available funds.

### Account view

- Total account value.
- Available cash.
- Reserved cash.
- Invested capital.
- Actual positions.
- Cost basis.
- Realized and unrealized P&L.
- Asset allocation.
- Strategy allocation.
- Currency exposure.
- Sector exposure where reliable data exists.
- Instrument concentration.
- Dividend income.
- External cash flows.
- Performance after costs.

Consensus may inform a portfolio decision but does not create additional purchasing power.

## 5. Capital Management

The owner manually funds the broker account using the broker's supported bank transfer mechanism.

MAD Trader must not initiate bank transfers.

### Cash events to detect

- Newly received deposits.
- Pending deposits where supported.
- Settled and investable funds.
- Withdrawals.
- Cash corrections.
- Currency conversions.
- Dividend payments.

Reconcile external cash events using authoritative broker transaction identifiers.

Prevent duplicate deposit recognition.

Never treat a promised or pending deposit as available purchasing power.

Record deposits and withdrawals separately from investment gains and losses.

Support time-weighted and money-weighted portfolio returns where sufficient cash-flow and valuation history exists.

## 6. Autonomous Capital Allocation Engine

Design a portfolio-level allocation engine above individual agent proposals.

Its role is to determine how available capital should be allocated among approved strategies, investment horizons, existing positions and cash.

### Allocation inputs

- Current portfolio composition.
- Available and settled cash.
- Existing reservations.
- Concentration.
- Diversification.
- Risk capacity.
- Investment opportunities.
- Transaction costs.
- Currency exposure.
- Existing owner instructions.
- Approved investment horizons.

### Owner-configurable rules

- Minimum cash reserve.
- Maximum strategy allocation.
- Maximum instrument allocation.
- Maximum sector allocation.
- Long-term allocation.
- Dividend-oriented allocation.
- Rebalancing rules.

Do not hardcode a recommended allocation.

Allow the owner to define strategic allocation limits and permissions.

The allocation engine may retain uninvested funds when no suitable opportunity exists.

New deposits do not require immediate investment.

All proposed allocations remain subject to independent risk authorization.

## 7. Investment Horizons

Extend the architecture beyond intraday strategies.

### Research and validation horizons

- Day trading.
- Swing trading.
- Position trading.
- Long-term investing.
- Dividend-oriented investing.

Every position must have an explicit management policy and investment horizon.

Do not apply intraday exit logic blindly to long-term investments.

Design separate handling of overnight exposure, overnight gaps, longer holding periods, portfolio risk and relevant corporate actions.

Long-term strategies require their own research validation and risk controls.

## 8. Dividend Center

Support dividend-paying stocks and ETFs.

Build on the existing corporate-action and dividend accounting foundation.

### Dividend lifecycle and amounts

- Announced dividend.
- Estimated payment.
- Ex-dividend date.
- Entitlement.
- Payable date.
- Gross dividend.
- Withholding tax where reported.
- Actual net dividend received.
- Reinvested amount.
- Remaining uninvested dividend cash.

Do not invest estimated or unpaid dividends.

Add an owner-configurable automatic dividend reinvestment policy, enabled by default for the future approved investment environment.

### Permitted reinvestment destinations

- The original instrument.
- Other existing investments.
- New investment opportunities.
- Approved strategy allocations.

Reinvestment must use settled funds and pass normal independent risk authorization.

Allow temporary retention of dividend cash when minimum order sizes, fees, risk constraints or market conditions prevent sensible reinvestment.

Dividend income must not be double counted in portfolio performance.

## 9. Ask MAD

Add a permanent conversational research interface.

### Example research request

> "I am interested in KLM shares. Research whether this is a sensible investment."

MAD must first resolve the correct listed security, exchange, currency and stable instrument identity.

Do not assume that a company name corresponds directly to an independently listed instrument.

### Research coverage

- Company overview.
- Financial statements.
- Revenue and earnings trends.
- Cash flow.
- Debt and financial health.
- Valuation.
- Competitive position.
- Industry outlook.
- Technical analysis.
- Relevant news and events.
- Dividend history.
- Market sentiment where supported.
- Investment horizon.
- Downside scenarios.
- Portfolio compatibility.
- Concentration and currency implications.

Use appropriately licensed, timestamped sources.

Clearly distinguish facts, estimates, assumptions and analytical opinions.

Include independent agent assessments and Consensus recommendations where applicable.

Create a structured instrument risk profile.

Do not present heuristic scores as calibrated probabilities of profit.

### Available actions

- Research only.
- Add to watchlist.
- Monitor for a suitable entry.
- Propose investment.
- Request owner-directed investment.

A research request alone never authorizes an order.

All researched instruments remain subject to supported-market, asset-class and risk constraints.

## 10. Executive Orders

The owner can issue direct investment instructions.

### Example investment instruction

> "I will deposit EUR 100 into the account. Buy Meta shares with that deposit."

Executive Orders may override an agent's investment preference or Consensus recommendation.

They must never override hard risk controls, available funds, instrument eligibility, market restrictions or the emergency stop.

### Required instruction fields

- Unique instruction ID.
- Owner identity.
- Instrument and exchange.
- Target amount or quantity.
- Currency.
- Maximum total budget including costs.
- Funding source.
- Required deposit reference where applicable.
- Price or execution constraints.
- Expiration.
- Investment horizon.
- Position management permissions.
- Confirmation state.
- Execution state.

MAD may explain risks and recommend against an instruction.

The owner can nevertheless confirm an instruction within the approved safety boundaries.

Require explicit confirmation of the structured instruction before execution.

After confirmation, the system may execute automatically when all conditions are satisfied.

### Workflow for a future deposit

- Persist the confirmed instruction.
- Record the funding intent without reserving any cash until settlement.
- Wait for a matching settled deposit.
- Prevent the allocation engine from assigning
  the earmarked funds to another strategy.
- Revalidate the instruction.
- Submit through the independent Risk Controller.
- Execute only if authorized.

If the deposit is smaller, ambiguous or arrives after expiry, require reconciliation.

Support fractional execution where available.

Handle currency conversion and fees explicitly.

### Position management permissions

- Fully managed by MAD.
- Owner-directed long-term holding.
- Monitor only.
- Discretionary sale requires owner confirmation.

Any mandatory protective action must be defined and accepted as part of the position policy.

An owner-directed holding must not accidentally be sold by an unrelated short-term strategy.

Persist complete audit history.

## 11. Operator Control and Security

### Owner controls

- Available strategies.
- Portfolio allocation permissions.
- Maximum approved risk.
- Authorized investment horizons.
- Automatic dividend reinvestment.
- Capital deployment preferences.
- Watchlists.
- Executive Orders.
- Strategy approvals.
- Emergency stop.

### Command classes

- Read-only research commands.
- Configuration changes.
- Investment instructions.
- Safety actions.

Require appropriate operator authentication and confirmation for sensitive commands.

Natural language alone must never directly invoke a broker order or modify risk limits.

Validate every interpreted instruction through a typed, auditable command interface.

Future external news, documents and AI outputs are untrusted input.

Prevent prompt injection from creating orders, changing configuration or accessing credentials.

## 12. User Interface

Preserve the previously approved premium dark fintech design with Apple-like simplicity.

Use [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) and [UI_SPEC.md](UI_SPEC.md) as the existing visual foundation.

### Navigation order

1. Mission Control
2. AI Agents
3. Trading Floor
4. Portfolio
5. Capital Management
6. Dividend Center
7. Risk Center
8. Learning Lab
9. Ask MAD
10. Executive Orders
11. Settings

### Approved branding

MAD Trader · Mitch' Automatic Day Trader

Maintain the approved blue, green and dark charcoal design language.

Keep dense financial information readable.

Support desktop-first layouts and responsive smaller-screen access.

### Persistent environment label

- Offline simulation.
- Paper trading.
- Any future separately authorized environment.

Never label synthetic information as live data.

## 13. Mission Control

### Required dashboard content

- Total portfolio value.
- Available cash.
- Reserved cash.
- Invested capital.
- Net return.
- Realized and unrealized P&L.
- Equity history.
- Cash-flow-adjusted performance.
- Trading Productivity.
- Agent performance comparison.
- Current positions.
- Recent transactions.
- Incoming deposits.
- Dividend income.
- Risk status.
- Outstanding Executive Orders.
- Active research tasks.
- Current market and operating state.
- Persistent emergency-stop access.

Use actual recorded application data.

Where a backend capability is not implemented, show an explicit unavailable or planned state.

Do not fabricate operational metrics.

## 14. Settings

### Configurable preferences

- Portfolio base currency.
- Broker selection.
- Model-provider selection.
- Agent activation.
- Strategy permissions.
- Investment horizons.
- Capital allocation.
- Cash reserves.
- Dividend reinvestment.
- Research cadence.
- Approved instrument universe.
- Reporting timezone.
- Notification preferences.
- Model and resource budgets.
- Operator controls.

Maintain broker-independent and model-independent interfaces.

Keep credentials outside the repository.

## 15. Updated Development Roadmap

Retain Tasks 001 through 008.

### Task 009 | Interactive Application & API

#### Deliverables

- React and TypeScript application.
- Typed backend API.
- Approved visual design.
- All eleven navigation sections.
- Mission Control.
- Period-filtered Trading Productivity.
- Portfolio and transaction visualization.
- Agent analysis and debate visualization.
- Risk Center.
- Learning Lab.
- Capital Management interface.
- Dividend Center interface.
- Ask MAD interface.
- Executive Orders interface.
- Settings.
- Existing offline data integration.
- Explicit placeholders for future capabilities.

### Task 010 | Autonomous Portfolio Management & AI Integration

#### Deliverables

- Server readiness.
- Autonomous scheduling.
- Worker isolation.
- Model-provider integration.
- Research orchestration.
- Fundamental and news data contracts.
- Capital Allocation Engine.
- Unified account architecture.
- Strategy sleeves.
- Portfolio management policies.
- Dividend reinvestment logic.
- Executive Order orchestration.
- Operator authentication.
- Offline integration and resilience testing.
- Cost and resource controls.

External services require separate approval.

### Task 011 | Broker Integration & Paper Trading

#### Deliverables

- Broker-independent adapter.
- Initial Alpaca paper adapter, subject to
  supported account and instrument eligibility.
- Authorized market-data connections.
- Broker account reconciliation.
- Deposits and withdrawals.
- Settled cash.
- Actual paper positions.
- Dividend cash events where supported.
- Paper order submission.
- Broker order reconciliation.
- Capital deployment.
- Dividend reinvestment.
- Executive Orders.
- Safe handling of unsupported features.
- Credential isolation.

Verify which broker capabilities actually exist.

Do not simulate unsupported broker features and present them as real broker functionality.

No live trading is authorized.

### Task 012 | End-to-end Validation & Production Readiness

#### Deliverables

- Extended strategy validation.
- Larger independent datasets.
- Longer held-out evaluation.
- Multiple instruments and investment horizons.
- Position-sizing sensitivity.
- Recovery and restart verification.
- Broker reconciliation.
- Emergency-stop testing.
- Operator identity verification.
- Security and authorization testing.
- Cost analysis.
- Paper-trading performance assessment.
- Explicit readiness criteria.

Passing tests or paper trading does not establish real-world profitability.

Any future use of actual investment funds requires a separate owner decision and explicit authorization.

## 16. Validation Follow-up

Record Task 008's recommended research hardening as mandatory future validation work.

Do not replace the interactive application phase with another exclusively research-oriented task.

### Mandatory follow-up

- Larger independent held-out datasets.
- Longer evaluation periods.
- Position-sizing effect isolation.
- Stronger operator identity verification.
- More realistic cost and liquidity assumptions.
- Multi-session and overnight position validation.

The owner has prioritized a working interactive application as the next major development phase.

## 17. Broker-hosted Add Funds

Task 009 adds the [offline interface](TASK_009_REPORT.md). Add Funds is reachable from the header, Capital Management, Ask MAD and Executive Orders. The owner selects the platform and account, currency, amount, purpose and expiry. Purposes cover automatic allocation, long-term or dividend investing, an Executive Order or keeping cash. Save only a simulated local intent. Show no broker connection and disable payment. An intent creates no available funds.

Task 011 must verify the account, jurisdiction and broker support for a hosted session, official portal, verified manual instructions or explicit unavailability. Broker-hosted iDEAL, Open Banking and SEPA are possibilities only. Never assume a session API or prefilled link exists. Prefer a verified hosted session where supported, otherwise use the approved official funding portal when available. The owner authenticates and pays there. Only unique, settled, reconciled broker events can become eligible for allocation. The independent Risk Controller still governs subsequent investments.
