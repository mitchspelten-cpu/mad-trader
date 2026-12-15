# MAD Trader | Mission Control and navigation

Task 008.1 · Interaction specification v2 · Future interface

Use [MAD Trader design tokens](DESIGN_SYSTEM.md). The approved image was unavailable. Screen proportions and interactions below are proposed from the written requirements. No frontend or live capability is included. The [offline foundation](TASK_002_REPORT.md) supplies synthetic bars and starting values only. Its events cannot establish controller health, account performance or service availability.

## Persistent application shell

Show **MAD Trader** and **Mitch' Automatic Day Trader** in the expanded rail. Retain the product name in the compact header. Present the following destinations in order.

| Destination | Proposed route | Primary purpose |
|---|---|---|
| Mission Control | `/mission-control` | Inspect aggregate results, risk and recent evidence |
| AI Agents | `/agents` | Compare independent recommendations, critiques, revisions and Consensus |
| Trading Floor | `/trading-floor` | Explore synthetic watchlists, candidate signals and simulated order history |
| Portfolio | `/portfolio` | Inspect independent research books or a separately reconciled account with allocations and positions |
| Capital Management | `/capital` | Trace cash flows, settlement, funding intents, reservations and sleeve limits |
| Dividend Center | `/dividends` | Follow entitlement through net receipt, reinvestment and residual cash |
| Risk Center | `/risk` | Review controller evidence, vetoes, limits, stop receipts and reconciliation |
| Learning Lab | `/learning-lab` | Compare frozen experiments, benchmarks, holdouts and candidate versions |
| Ask MAD | `/ask` | Resolve a listing, inspect sources and agent views, watch or request a proposal |
| Executive Orders | `/instructions` | Review structured terms, funding matches, confirmations, risk outcomes and history |
| Settings | `/settings` | Manage the preferences in section 14 of the [scope](PRODUCT_SCOPE_EXTENSION.md) |

The header shows **Offline simulation**, a compact selector with complete dataset names, historical or running status, the recorded session, reporting timezone, synthetic provenance, Add Funds and **Emergency stop**. A future reconciled account requires its own distinct source category. Current recordings use dated valuations rather than a live freshness indicator. Use “Synthetic replay” for fixture runs. Never offer a live-mode switch. Include mode and experiment in exports and evidence views. Historical playback time and current connection time have separate labels.

Selecting an experiment refreshes all panels as one snapshot. Clear incompatible selections and expose loading until snapshot identifiers agree. Navigation preserves experiment, portfolio, range and comparison in the URL. No sensitive payloads in URLs. Back restores filters, scroll position and focus.

## Extended Mission Control

Keep the blue, green and charcoal palette, readable typography, keyboard access and responsive rail. Persist the environment on every screen. Future Paper trading and any separately authorized environment require distinct labels. Show session and operating state independently using section 2 of the [scope](PRODUCT_SCOPE_EXTENSION.md). A market closure cannot hide a halt or reconciliation warning. Label unimplemented controls Planned and missing data Unavailable. Never invent zero activity, a successful stop receipt or healthy status.

Show total value, available and reserved cash, invested capital, total net return, realized and unrealized P&L, equity history and cash-flow-adjusted performance. Include agent comparisons, positions, recent transactions, incoming deposits, dividend income, risk, outstanding Executive Orders and ongoing research. Keep emergency stop accessible throughout. Combined research equity below is a synthetic comparison only. An account view must use its single authoritative balance.

### Permanent Trading Productivity panel

Implement every period, filter, metric and drill-down in section 3 of the [scope](PRODUCT_SCOPE_EXTENSION.md). Show the reporting timezone, start and exclusive end of the selected interval. Distinguish rolling windows from calendar periods. Apply filters consistently to summaries and evidence, keeping environments separate. Count distinct decision, order, fill and closed-trade IDs at their own event times. For example, one decision with one partially filled order and two fills counts as one decision, one order and two fills. Derive closures from the ledger. Show the win-rate denominator or an unavailable state if undefined. Avoid activity targets.

Open an evidence view from each metric with the instrument, timestamps, responsible party, original recommendation and sources, veto or permit, entry and exit, quantity, fees, duration and realized outcome. Research can open an instruction draft only. Review exact terms, costs, horizon, protective policy, expiry and funding before any separate confirmation. Keep unsupported actions disabled.

## Offline Mission Control layout

| Desktop row | Main area | Secondary area |
|---|---|---|
| 1 | Eight columns for combined simulated equity, period change and interactive performance | Four columns for Independent Risk Controller, stop state, last evaluation and remaining capacity |
| 2 | Four equal cards for Conservative, Balanced, Aggressive and Consensus | Consensus carries a “Group decision” label so it cannot be mistaken for a fourth voting agent |
| 3 | Seven columns for agent activity and debate | Five columns for portfolio exposure and allocation |
| 4 | Twelve columns for market watchlist and signal candidates | Include source, freshness and exclusion reasons in the table |

On tablet stack chart and controller, display the four portfolios in pairs and give feeds and tables full width. On mobile place the equity summary and controller before the chart, then portfolio cards, activity, exposure and watchlist. Keep a critical alert directly below the header on all widths. Never require scrolling to reach the stop.

### Performance and comparisons

Default to combined equity in USD for the selected run. Offer “Run”, “Session” and “Custom” ranges within available history. Selecting a portfolio opens its detail and switches the chart to percentage returns with Consensus and a named benchmark. In Consensus view show the benchmark and an optional individual comparator. Display the selected period, starting baseline, source, valuation time and currency. Show the difference in **percentage points**. Never overlay USD and percentage series on the same axis.

Pointer hover, touch selection or arrow keys move the shared time cursor. Home and End reach the first and last observations. Enter opens point evidence. Escape clears a pinned point. Legend controls toggle series and expose pressed state. Provide “View data table” with matching values and gap reasons. Disable unavailable ranges with an explanation. Charts stay inspectable during disconnection with last-known timestamps.

### Portfolio cards, exposure and allocation

Each card shows portfolio name, simulated equity, period return, benchmark difference, Consensus difference where applicable, last decision and valuation time. “Compare” selects the series. “View portfolio” opens the supporting positions and cash postings. Show Consensus only once in the four-portfolio total. Label the total “Sum of four independent simulations” so readers understand the duplicated starting budgets.

Allocation uses a labeled horizontal stacked bar plus a table of cash, stocks and ETFs. Group by portfolio or by instrument. Show market value, share of equity, exposure and the time of the last valid mark. Keep reserved cash inside cash with a separate reserved annotation. Do not count it twice. Unknown prices mark the affected valuation incomplete.

### Activity, debate and market watch

- Show simulation time, portfolio, symbol, event type and concise evidence-based rationale. Group independent proposals, objections, revisions, final votes, Consensus and risk outcome under a decision ID. Keep dissent visible. Distinguish an abstention from a veto.
- Filter by portfolio, instrument and outcome. When reading older entries show a “New activity” count. Never shift keyboard focus automatically.
- Watchlist rows show symbol, stock or ETF, price with currency, signed change, interval, available time, source status, signal and qualification reason. Separate candidates from excluded instruments. Freshness failures remove eligibility even if the last price increased.
- Selecting a signal opens the source bar, feature values and availability timestamps. Selecting an outcome opens its linked proposals, policy version, evaluated limits and veto reasons. Simulated transactions, when supported, link to authorizations and ledger events. Display “Evidence unavailable” for missing references. Never infer a fill from a proposal.

### Risk and emergency behavior

Show the controller separately from strategy agents. Only a current authoritative evaluation can show “Active”. Show a veto as a decision result, distinct from a service failure. Display evaluated values, configured limits, remaining capacity, time and policy version. When the controller is unknown, stale or disconnected, block new exposure and show the reason. No agent vote or UI action can override a veto.

The visible emergency action targets the explicitly named simulation run. Keep it reachable from drawers, dialogs and compact layouts. An authorized activation sends one idempotent stop request immediately. Show the run ID, “Stop requested” and request time. Disable start and resume locally. Show “Stopped” only after a durable matching acknowledgement. Repeated activation checks the same request. If delivery fails or the result is uncertain, show **Stop unconfirmed**, provide retry and direct the operator to independent controls. Never claim a disconnected click stopped a remote process.

A stop freezes the run without automatic liquidation or restart. Keep positions and the last confirmed state visible. Reload must fetch the persisted state before enabling run controls. Task 002 has a one-way local latch and no reset workflow. A future reset requires separate authorization and reconciliation. A static prototype labels the action “Demo only” and never implies an operational stop.

## Truthful financial and operational states

Connected displays use versioned backend snapshots keyed by experiment, portfolio, currency, interval, valuation time and data revision. The backend owns valuations, returns, fees, limits and health. The UI formats the returned decimals. Avoid browser floating-point calculations or reconstructed profit from plotted points. Keep full precision in evidence. Show USD amounts and returns to two decimal places, using explicit signs and a signed less-than indicator for nonzero changes below display precision.

| Condition | Required presentation |
|---|---|
| Positive / negative | Green plus and up indicator / red minus and down indicator with signed text |
| Exactly zero | Neutral “0.00% · Unchanged” |
| Unavailable or invalid denominator | “Unavailable” and reason. No zero substitution or implied flat line. |
| No observations / loading | “No observations in range” / “Loading”. No fake points. |
| Stale | “Stale”, last valid timestamp, age and reason. Retain visibly dated evidence and suspend eligibility. |
| Disconnected | Persistent connection warning and last contact time if known. A cached result cannot establish current health. |
| Missing health or unknown session | “Unknown”. A quiet feed does not imply a closed market. |
| Simulation state | Distinguish ready, running, paused, stop requested, stopped, completed, failed and unknown using authoritative run events. |

Use the exchange calendar and simulated clock for session state. Evaluate freshness against the expected release schedule, source and interval using backend policy. Display the last bar end and availability separately. Show transport age against real time. A historical fixture is never described as a current market quote.

## Synthetic prototype consistency check

**Illustrative only.** This fixture describes a hypothetical future prototype, independent of the bundled market bars. No real performance or target is implied. Assume one matched interval, USD 100.00 initial equity each, no cash flows, net valuations and a synthetic benchmark rising from 100.00 to 101.00.

| Portfolio | Cash | Stocks | ETFs | Equity | Return | vs benchmark | vs Consensus |
|---|---:|---:|---:|---:|---:|---:|---:|
| Conservative | 51.00 | 20.00 | 30.00 | 101.00 | +1.00% | 0.00 pp | +0.50 pp |
| Balanced | 40.00 | 40.00 | 20.00 | 100.00 | 0.00% | -1.00 pp | -0.50 pp |
| Aggressive | 18.00 | 60.00 | 20.00 | 98.00 | -2.00% | -3.00 pp | -2.50 pp |
| Consensus | 40.50 | 30.00 | 30.00 | 100.50 | +0.50% | -0.50 pp | Self |
| Combined | 149.50 | 150.00 | 100.00 | 399.50 | -0.125% exact | | |

Combined change is -USD 0.50 on USD 400.00. For this example use half-away-from-zero display rounding, giving -0.13%. Invested exposure is USD 250.00 / USD 399.50 = 62.58%. These are display examples only. Settlement rounding is outside scope.

For the no-flow example, period return equals ending equity divided by starting equity minus one. Compute aggregate return from aggregate equity. Require matching dates, adjustment basis, currency and baseline for every comparison. If a portfolio loses its mark, report the combined current value as unavailable, show coverage and retain the prior complete snapshot with its timestamp. Do not silently drop a portfolio or benchmark.

## Future UI review criteria

1. Reconcile all cards, chart endpoints, allocation totals and table values with one snapshot. Verify negative, neutral, positive and missing states.
2. Disconnect the data feed while leaving the controller connected, then reverse the failure. Confirm each retains its own status and no healthy state is invented.
3. Test delayed acknowledgement, failed stop delivery, duplicate requests and reload after halt. Verify stop remains reachable by keyboard from every destination.
4. Trace a chart point through a contested signal to evidence and return to the same selection. Verify the table works without a pointer.
5. Check every breakpoint, zoom, focus visibility and screen-reader labels against the design system and the approved reference when available.

## Task 009 | Implemented offline interface

See the [application guide](TASK_009_REPORT.md) for implemented scope and limits. Routes use hash navigation within the same local origin. The archived reports are independent. Switch the selected experiment to change evidence. No historical risk card establishes active safety.

Add Funds opens from the header, Capital Management, Ask MAD and Executive Orders. Choose the offline demo, currency, amount, purpose and expiry, then review and save a local draft. From a saved future-deposit instruction the wizard carries the instruction ID. Display unavailable methods and disabled handoff with the disconnected explanation. Do not mark the draft as a deposit. A future verified official broker environment handles authentication and payment. Display pending, unmatched and settled events only from authoritative records.

Productivity periods use Europe/Amsterdam by default. Calendar uses today's local date. Simulation uses the final valuation date. Rolling day ranges include that local date. Calendar periods run from their opening through that date, weeks begin Monday and custom end dates are exclusive. Show no observations or unavailable metrics with a reason where the selected source cannot support them.

## Task 009.1 | Dataset navigation

Open Mission Control at the root. Restore a valid selection across routes and reloads, defaulting to AI Agents when no valid selection exists. A saved historical result never starts a worker. Changing the header dataset preserves the page and independent drafts. Only Learning Lab contains the Recorded experiments subsection, Run research and Start simulation. Keep all seven archive names in full. An empty catalog shows an installation hint. Prioritize equity, net return, available and invested cash, four books, productivity and linked evidence. Retain the stop and historical context at compact widths.

## Task 010 | Authenticated simulation

The sign-in gate precedes all private data. Settings allows logout. Executive Orders separates one synthetic instruction from inert manual drafts. Confirmation freezes the fixture and limits. A second action starts the bounded session. Show emergency intervention in the persistent header. Distinguish pending delivery from a verified halt. Unified session values appear above historical recordings and link to their own evidence. Risk Center supports terminal quarantine only. Ask MAD research drafts show missing evidence and a structured report. No large shared archive returns.
