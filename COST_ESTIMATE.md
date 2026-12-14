# Monthly operating cost estimate

14 December 2026 • USD • Planning scenarios for one researcher

## Published reference prices

- [DigitalOcean Basic Droplets](https://www.digitalocean.com/pricing/droplets) list a 2 GiB, one-vCPU, 50 GiB machine at $12/month. This is a small control service sizing reference. Backtest capacity is unmeasured.
- [Alpaca market data](https://docs.alpaca.markets/docs/about-market-data-api) lists Basic at $0 and Algo Trader Plus at $99/month for individual users. [Paper-only documentation](https://docs.alpaca.markets/docs/paper-trading) specifies IEX data. Confirm eligibility and usage rights before relying on wider coverage.
- [GPT-4.1 mini pricing](https://developers.openai.com/api/docs/models/gpt-4.1-mini) lists $0.40 per million input and $1.60 per million output tokens. This is a comparison rate. No model selection, credentials or subscription are required for offline work.

## Workload assumptions and arithmetic

Assume 21 sessions per month and 2,000 input plus 400 output tokens per uncached request. At the example rates, cost per request is (2,000 × $0.40 + 400 × $1.60) / 1,000,000 = **$0.00144**. Include every agent, critic, retry and summarizer in the count.

| Scenario | Compute | Feed | Backup and monitoring allowance | Model requests | Monthly total |
|---|---:|---:|---:|---:|---:|
| Existing local machine, permitted fixtures | $0 | $0 | $0 | 0 | **$0 incremental services** |
| Local with optional model, 100 requests/day | $0 | $0 | $0 | 2,100 at $3.02 | **$3.02** |
| Small server with eligible free feed | $12 | $0 | $5-15 | 2,100 at $3.02 | **$20.02-30.02** |
| Small server with paid feed, 500 requests/day | $12 | $99 | $5-15 | 10,500 at $15.12 | **$131.12-141.12** |

These are alternative scenarios. They exclude taxes, electricity, hardware, labor, premium news, historical constituent and delisting licenses, redistribution, unusual egress and large compute jobs. Obtain quotes for missing history and news before budgeting a full study. Allow 2-6 operator hours/month for updates, feed checks and restore drills as an initial assumption. Multiply by the chosen hourly rate. No purchases are proposed in Task 001.

**Storage sensitivity.** At 500 symbols × 78 bars × 21 sessions, expect 819,000 five-minute rows/month. At an assumed 100 compressed bytes per row this is about 82 MB/month before raw copies, revisions, events, indexes and backups. One-minute bars multiply row count by five. Measure actual storage and peak memory before selecting a server.

## Controlling model costs

Calling three agents for every bar across that universe consumes 2,457,000 calls or **$3,538.08/month** at the same rates, before debate. Prefer the following order.

1. Compute indicators, sizing, risk, performance and standard strategy votes locally. Filter for material changes before calling a model.
2. Deduplicate news across symbols. Cache a single structured extraction per content hash, model version, prompt, schema and relevant information cutoff. Respect data permissions and first availability.
3. Share evidence across agents. Batch low-priority summaries and invoke one short critique only on material disagreement. Bound tokens, retries and concurrency.
4. Reserve expected maximum spend before dispatch. Meter actual tokens by run and feature. Alert at 80% of an approved cap and block excess requests. Fall back to a recorded deterministic mode or abstain when model evidence is required.
5. Replay recorded responses at zero API cost. Compare model-enabled results with the deterministic baseline before increasing spend.

**Unresolved** are data entitlements, history depth, news rights, model choice, retention, actual call volume and spending ceiling. Reprice before adoption.
