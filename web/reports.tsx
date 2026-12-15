import { useState } from "react";
import {
  useApp,
  Table,
  Empty,
  Row,
  Select,
  Facts,
  title,
  date,
} from "./common";
import { Productivity, icons } from "./dashboard";
export function Pick({ kind }: { kind: string }) {
  const { select, names } = useApp();
  return (
    <section>
      <Empty>Evidence unavailable in this report</Empty>
      <button className="primary" onClick={() => select(kind)}>
        Open {names[kind]} recording
      </button>
    </section>
  );
}
export function Agents() {
  const { snap, prefs, inspect } = useApp(),
    [idx, choose] = useState(0),
    [round, setRound] = useState(0);
  const g = snap.groups;
  if (!g.Debate) return <Pick kind="agents" />;
  const item = g.Debate[round],
    d = item.round,
    first = item.first;
  const books: Row[] = snap.books.slice(0, 4);
  const book = books[idx],
    rec = d.final[book.name];
  const policy = g.Risk.find((r: Row) => r.portfolio === book.name);
  return (
    <>
      <div className="cards">
        {books.map((b, i) => {
          const Icon = icons[i];
          return (
            <button
              key={i}
              aria-pressed={i === idx}
              className="agent"
              onClick={() => choose(i)}
            >
              <div className="row">
                <Icon size={20} />
                {title(b.name)}
              </div>
              <strong>{b.equity} USD</strong>
              <small>
                {
                  [
                    "Orderly trend and volume",
                    "Trend and range pullbacks",
                    "Momentum and breakouts",
                    "Independent vote aggregation",
                  ][i]
                }
              </small>
            </button>
          );
        })}
      </div>
      <section>
        <div className="line">
          <h2>Agent Debate</h2>
          <Select
            label="Debate round"
            options={g.Debate.map((r: Row) => date(r.at, prefs.zone))}
            value={date(item.at, prefs.zone)}
            on={(s) =>
              setRound(
                g.Debate.findIndex((r: Row) => date(r.at, prefs.zone) === s),
              )
            }
          />
        </div>
        <p>
          Deterministic rules · {rec.version} · {rec.instrument} · {rec.regime}{" "}
          · {prefs.zone}
        </p>
        {d.reviews.map((r: Row) => (
          <div key={r.agent} className="review">
            <div>
              <b>{title(r.agent)}</b>
              <p>First round · {first.initial[r.agent].action}</p>
            </div>
            <div>
              Support · {r.arguments.join(", ") || "None"}
              <p>Objections · {r.objections.join(", ") || "None"}</p>
            </div>
            <button
              onClick={() =>
                inspect({
                  first: first.initial[r.agent],
                  review: r,
                  revised: d.final[r.agent],
                })
              }
            >
              {r.vote} ↗
            </button>
          </div>
        ))}
        <div className="line">
          <h3>Consensus · {d.final.consensus.action}</h3>
          <button onClick={() => inspect(item)}>Votes and evidence</button>
        </div>
        <p>
          Independent controller ·{" "}
          {g.Risk.find(
            (r: Row) =>
              r.proposal.proposal_id === d.final.consensus.decision_id,
          )?.status || "No linked evaluation"}
        </p>
      </section>
      <section>
        <h2>{title(book.name)} · selected round</h2>
        <Facts
          data={{
            Recommendation: rec.action,
            Score: rec.score,
            Reasons: rec.reasons.join(", "),
            Risks: rec.risks.join(", "),
            Profile: policy?.policy_id,
          }}
        />
        <p>Score is a rule output, never a profit probability.</p>
        <Table
          group="Decisions"
          rows={g.Decisions.filter((r: Row) => r.portfolio === book.name)}
        />
        <h3>Controller decisions and vetoes</h3>
        <Table
          group="Risk"
          rows={g.Risk.filter((r: Row) => r.portfolio === book.name)}
        />
      </section>
    </>
  );
}
export function Floor() {
  const { snap, inspect } = useApp(),
    g = snap.groups;
  const [tab, set] = useState(
    g.Orders ? "Orders" : g.Market ? "Market" : "Positions",
  );
  return (
    <section>
      <div className="row">
        {[
          "Orders",
          "Fills",
          "Closed trades",
          "Positions",
          "Protective",
          "Market",
          "Decisions",
        ].map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => set(t)}>
            {t}
          </button>
        ))}
      </div>
      <p>
        Order history includes protective instructions. A closed trade ends on a
        return to flat. Durations in seconds.
      </p>
      <Table
        group={tab === "Protective" ? "Orders" : tab}
        key={tab}
        rows={
          tab === "Protective"
            ? g.Orders?.filter((r: Row) => r.protective)
            : undefined
        }
      />
      {tab === "Orders" && g.Orders && (
        <>
          <h3>Order lifecycle</h3>
          {g.Orders.map((o: Row) => (
            <button className="trail" key={o.id} onClick={() => inspect(o)}>
              {o.portfolio} · {o.instrument} · {o.id.slice(0, 7)}
              <small>
                {o.trail.map((x: Row) => x.order.state).join(" → ")}
              </small>
            </button>
          ))}
        </>
      )}
    </section>
  );
}
export function Capital() {
  const { snap, go } = useApp(),
    b = snap?.books.at(-1);
  return (
    <>
      <section>
        <div className="line">
          <h2>Research capital · USD</h2>
          <button className="primary" onClick={() => go(11)}>
            + Add Funds
          </button>
        </div>
        <p>Four independent simulations · No connected account</p>
        {b ? (
          <>
            <Facts
              data={{
                Starting: b.start,
                Available: b.available,
                Reserved: b.reserved,
                Invested: b.invested,
              }}
            />
            {snap.books.slice(0, 4).map((p: Row) => (
              <div className="pair" key={p.name}>
                <b>{title(p.name)}</b>
                <span>
                  {p.available} cash · {p.invested} invested
                </span>
              </div>
            ))}
          </>
        ) : (
          <Empty />
        )}
        <p>
          Deposits, external flows and broker reconciliation unavailable. No
          money moves in this application.
        </p>
      </section>
      <section>
        <h2>Funding intents</h2>
        <Drafts kind="funding" />
      </section>
      <section>
        <h2>Planned allocation controls</h2>
        <p>
          Strategy sleeves · Reserves · Horizons · Settled capital deployment ·
          Executive Order earmarks
        </p>
      </section>
    </>
  );
}
export function Dividends() {
  const { snap } = useApp();
  return (
    <>
      {snap.groups.Dividends ? (
        <>
          <section>
            <h2>Dividend income · USD</h2>
            <Facts
              data={Object.fromEntries(
                snap.books.map((b: Row) => [b.name, b.paid]),
              )}
            />
            <p>
              Receivable · {snap.books.at(-1).receivable} USD. Open a row for
              announcement, entitlement, instrument and payment evidence.
            </p>
          </section>
          <Productivity dividend />
        </>
      ) : (
        <Pick kind="portfolio" />
      )}
      <section>
        <h2>Planned reporting</h2>
        <p>
          Gross and net breakdown, withholding, reinvestment history,
          preferences and residual cash are unavailable.
        </p>
      </section>
    </>
  );
}
export function Risk() {
  const { snap, run, inspect } = useApp(),
    g = snap.groups;
  return (
    <>
      <section>
        <h2>Independent Risk Controller</h2>
        <p>
          Historical evaluation · {snap.status} · Current execution health
          unknown
        </p>
        <p>
          Broker disconnected · No active execution in this recording · No reset
          or liquidation control
        </p>
        {snap.receipt && (
          <button
            onClick={() => inspect({ run: run.id, receipt: snap.receipt })}
          >
            Halt receipt · {snap.receipt.slice(0, 14)}
          </button>
        )}
        {g.Cases ? (
          <Table group="Cases" />
        ) : (
          snap.books.slice(0, 4).map((b: Row) => {
            const sample = g.Samples.filter(
                (r: Row) => r.portfolio === b.name,
              ).at(-1),
              m = sample?.readout;
            const policy = g.Risk?.find((r: Row) => r.portfolio === b.name);
            return (
              <div key={b.name}>
                <h3>{title(b.name)}</h3>
                <Facts
                  data={{
                    "Loss used (USD)": m?.loss_used,
                    "Daily capacity (USD)": m?.remaining_daily,
                    "Exposure (%)": m?.exposure,
                    "Reserved (USD)": b.reserved,
                  }}
                />
                <button
                  className="link"
                  onClick={() => inspect({ sample, limits: policy?.limits })}
                >
                  Concentrations, limits and quality ↗
                </button>
              </div>
            );
          })
        )}
      </section>
      {!g.Cases && (
        <>
          <section>
            <h2>Decisions and vetoes</h2>
            <Table group="Risk" />
          </section>
          <section>
            <h2>Protection</h2>
            <Table
              group="Orders"
              rows={g.Orders?.filter((o: Row) => o.protective)}
            />
          </section>
          <section>
            <h2>Observations and quality problems</h2>
            <Table group="Samples" />
          </section>
        </>
      )}
    </>
  );
}
export function Learning() {
  const { snap, inspect } = useApp(),
    g = snap.groups;
  if (!g.Folds) return <Pick kind="learn" />;
  return (
    <>
      <section>
        <h2>Natural research · {snap.baseline}</h2>
        <p>Read only · Synthetic held-out returns · No activation controls</p>
        {g.Folds.map((f: Row) => (
          <article key={f.fold}>
            <div className="line">
              <h3>Walk-forward fold {f.fold + 1}</h3>
              <b className="warn">{f.outcome.state}</b>
            </div>
            <p>
              {f.hypotheses[0]?.benefit} · {f.hypotheses[0]?.disadvantage}
            </p>
            <p>Failed gates · {f.outcome.report.failed.join(" / ")}</p>
            <Table
              group="Tests"
              rows={f.outcome.report.pairs.map((p: Row) => ({
                stage: p.stage,
                scenario: p.label,
                baseline: p.percent.baseline_net,
                candidate: p.percent.candidate_net,
                passive: p.percent.passive,
                trades: p.trades,
                version: p.version,
              }))}
            />
            <button onClick={() => inspect(f)}>
              Hypotheses, training and sample sizes ↗
            </button>
          </article>
        ))}
      </section>
      {["Evaluations", "Stress", "Registry"].map((k) => (
        <section key={k}>
          <h2>{k}</h2>
          <Table group={k} />
        </section>
      ))}
      <section>
        <h2>Controlled acceptance fixture</h2>
        <p>
          Reduced thresholds test approval, activation and rollback only. No
          investment evidence or authority.
        </p>
        <button onClick={() => inspect(g.Fixture[0])}>
          View isolated lifecycle
        </button>
      </section>
    </>
  );
}
export function Drafts({
  kind,
  edit,
}: {
  kind: string;
  edit?: (d: Row) => void;
}) {
  const { catalog, mutate, inspect, go, setLink } = useApp(),
    items = catalog.drafts.filter((d: Row) => d.kind === kind);
  return items.length ? (
    items.map((d: Row) => (
      <article key={d.id}>
        <div className="line">
          <b>{d.instrument || d.purpose || d.message}</b>
          <small>
            {d.state} · {d.id.slice(0, 8)}
          </small>
        </div>
        <p>
          {d.amount} {d.target === "Quantity" ? "shares" : d.currency} ·{" "}
          {d.confirmation} · Execution disabled
        </p>
        <div className="row">
          <button onClick={() => inspect(d)}>Details</button>
          {edit && <button onClick={() => edit(d)}>Edit</button>}
          {kind === "instruction" && d.funding === "Future deposit" && (
            <button
              onClick={() => {
                setLink(d);
                go(11);
              }}
            >
              Add Funds
            </button>
          )}
          <button onClick={() => mutate("discard", { id: d.id })}>
            Cancel draft
          </button>
        </div>
      </article>
    ))
  ) : (
    <Empty>No local drafts</Empty>
  );
}
