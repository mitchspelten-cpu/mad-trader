import { useEffect, useState } from "react";
import { scaleLinear } from "d3-scale";
import {
  ArrowUpRight,
  ShieldCheck,
  Scale,
  Flame,
  Layers,
  SlidersHorizontal,
  Shield,
  ChevronRight,
  ChartNoAxesCombined,
} from "lucide-react";
import {
  api,
  Row,
  Select,
  useApp,
  Table,
  Empty,
  date,
  title,
  Facts,
} from "./common";
import { number, signed, tone, periods } from "./format.mjs";

const colors = ["#48DBA3", "#54A5FF", "#FFCC70", "#C3ABFF"];
export const icons = [ShieldCheck, Scale, Flame, Layers];
export function Chart({
  name = "Combined",
  mini = false,
  color = "#54A5FF",
}: {
  name?: string;
  mini?: boolean;
  color?: string;
}) {
  const { snap, prefs, inspect } = useApp();
  const [mode, set] = useState(prefs.chart),
    [cursor, move] = useState(-1),
    [table, show] = useState(false),
    [compare, toggle] = useState(true);
  const history: Row[] = snap.history;
  if (!history.length) return <Empty>Valuation history unavailable</Empty>;
  const pct = mode === "Return";
  const values = (k: string) =>
    history.map((r) => number((pct ? r.returns : r.values)[k]));
  const val = values(name),
    other = values("consensus");
  const dates = history.map((r) => Date.parse(r.at));
  const x = scaleLinear()
    .domain([dates[0], dates.at(-1)!])
    .range([0, 600]);
  const series = pct && compare ? [...val, ...other, 0] : val;
  const nums = series.filter((v): v is number => v !== null);
  if (!nums.length) return <Empty>Missing marks</Empty>;
  const lo = Math.min(...nums),
    hi = Math.max(...nums),
    pad = (hi - lo) * 0.09 || 0.01;
  const y = scaleLinear()
    .domain([lo - pad, hi + pad])
    .range([160, 8]);
  function path(v: (number | null)[]) {
    return v
      .map((a, i) =>
        a == null
          ? ""
          : (!i || v[i - 1] == null ? "M" : "L") + x(dates[i]) + "," + y(a),
      )
      .join(" ");
  }
  const idx = cursor < 0 ? val.length - 1 : cursor;
  const tick = (i: number) =>
    date(history[i].at, prefs.zone, snap.kind !== "portfolio").replace(
      /:\d\d$/,
      "",
    );
  const graph = (
    <svg viewBox="0 0 600 170" preserveAspectRatio="none" aria-hidden="true">
      {!mini && (
        <>
          {y.ticks(4).map((n) => (
            <line
              key={n}
              x2="600"
              y1={y(n)}
              y2={y(n)}
              stroke={n === 0 ? "#8593A8" : "#343D4B"}
              strokeDasharray="4 4"
            />
          ))}
          {pct && compare && (
            <>
              <path
                d={path(other)}
                fill="none"
                stroke="#C3ABFF"
                strokeDasharray="6 4"
                strokeWidth="2"
              />
              <line
                x2="600"
                y1={y(0)}
                y2={y(0)}
                stroke="#B9C4D5"
                strokeDasharray="2 4"
              />
            </>
          )}
          {cursor >= 0 && (
            <line
              x1={x(dates[idx])}
              x2={x(dates[idx])}
              y2="170"
              stroke="#8593A8"
            />
          )}
        </>
      )}
      {!mini && !pct && !val.includes(null) && (
        <>
          <defs>
            <linearGradient id="equity-tint" x1="0" x2="0" y1="0" y2="1">
              <stop stopColor={color} stopOpacity=".14" />
              <stop offset="1" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d={path(val) + " L600,170 L0,170 Z"} fill="url(#equity-tint)" />
        </>
      )}
      <path
        d={path(val)}
        fill="none"
        stroke={color}
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
        strokeWidth={mini ? 1.6 : 2.5}
      />
      {!mini && val[idx] != null && (
        <circle cx={x(dates[idx])} cy={y(val[idx]!)} r="4" fill={color} />
      )}
    </svg>
  );
  if (mini) return <div className="spark">{graph}</div>;
  const value = val[idx];
  return (
    <>
      <div className="line">
        <div className="row">
          <button className="link" onClick={() => show(!table)}>
            {table ? "View chart" : "View data table"}
          </button>
          {pct && (
            <button aria-pressed={compare} onClick={() => toggle(!compare)}>
              Consensus + cash
            </button>
          )}
        </div>
        <Select
          label="Chart"
          value={mode}
          options={["Equity", "Return"]}
          on={set}
        />
      </div>
      {table ? (
        <Table
          group="History"
          rows={history.map((r) => ({
            at: r.at,
            equity: r.values[name],
            return: r.returns[name],
          }))}
        />
      ) : (
        <>
          <div
            className="plot"
            role="slider"
            aria-label="Valuation history. Enter for evidence"
            tabIndex={0}
            aria-valuemin={1}
            aria-valuemax={val.length}
            aria-valuenow={idx + 1}
            aria-valuetext={tick(idx) + " " + value}
            onKeyDown={(e) => {
              const commands: Row = {
                ArrowLeft: Math.max(idx - 1, 0),
                ArrowRight: Math.min(idx + 1, val.length - 1),
                Home: 0,
                End: val.length - 1,
                Escape: -1,
              };
              if (e.key in commands) {
                e.preventDefault();
                move(commands[e.key]);
              }
              if (e.key === "Enter") {
                e.preventDefault();
                inspect(history[idx]);
              }
            }}
            onPointerMove={(e) => {
              const a = e.currentTarget.getBoundingClientRect();
              const t = x.invert(((e.clientX - a.left) * 600) / a.width);
              move(
                dates.reduce(
                  (j, d, i) =>
                    Math.abs(t - d) < Math.abs(t - dates[j]) ? i : j,
                  0,
                ),
              );
            }}
          >
            {graph}
            {y.ticks(4).map((n) => (
              <small key={n} style={{ top: y(n) / 1.7 + "%" }}>
                {n.toFixed(2)}
              </small>
            ))}
          </div>
          <div className="line">
            <small>{tick(0)}</small>
            <small>{tick(val.length - 1)}</small>
          </div>
          <button className="link" onClick={() => inspect(history[idx])}>
            {date(history[idx].at, prefs.zone)} ·{" "}
            {value == null
              ? "Missing mark"
              : value.toFixed(4) + (pct ? "%" : " USD")}{" "}
            <ArrowUpRight size={14} />
          </button>
          {pct && compare && (
            <small> Lavender · Consensus / dotted · cash at 0%</small>
          )}
        </>
      )}
    </>
  );
}

export function Productivity({ dividend = false }: { dividend?: boolean }) {
  const { snap, prefs, inspect } = useApp();
  const [q, set] = useState<Row>(() =>
    JSON.parse(sessionStorage.getItem("filters-" + snap.id) || "{}"),
  );
  const [open, expand] = useState(false),
    [all, more] = useState(false),
    [data, put] = useState<Row>(),
    [error, fail] = useState(false);
  const range = q.period || prefs.period;
  const search = new URLSearchParams({
    ...q,
    zone: prefs.zone,
    period: range,
  }).toString();
  useEffect(() => {
    let active = true;
    put(undefined);
    fail(false);
    sessionStorage.setItem("filters-" + snap.id, JSON.stringify(q));
    api("productivity/" + snap.id + "?" + search)
      .then((v) => {
        if (active && v.digest === snap.digest) put(v);
      })
      .catch(() => active && fail(true));
    return () => {
      active = false;
    };
  }, [search, snap.digest]);
  const change = (k: string, v: string) => {
    const next = { ...q, [k]: v };
    if (!v) delete next[k];
    if (k === "period" && v !== "Custom") {
      delete next.start;
      delete next.end;
    }
    set(next);
  };
  return (
    <section id="productivity">
      <div className="line">
        <h2>{dividend ? "Dividend receipts" : "Trading Productivity"}</h2>
        <div className="row">
          <Select
            label="Reporting clock"
            value={q.anchor || "Calendar"}
            options={["Calendar", "Simulation"]}
            on={(v) => change("anchor", v)}
          />
          <Select
            label="Reporting period"
            value={range}
            options={periods}
            on={(v) => change("period", v)}
          />
          <button aria-expanded={open} onClick={() => expand(!open)}>
            <SlidersHorizontal size={15} /> Filters
          </button>
        </div>
      </div>
      {!open && (
        <small>
          {Object.entries(q)
            .filter(
              ([k, v]) =>
                v && !["period", "start", "end", "anchor"].includes(k),
            )
            .map(([k, v]) => title(k) + " · " + v)
            .join(" / ")}
        </small>
      )}
      <p>
        {q.anchor === "Simulation"
          ? "Relative to final valuation"
          : "Calendar now"}{" "}
        · {prefs.zone} ·{" "}
        {data?.start
          ? date(data.start, prefs.zone) +
            " until " +
            date(data.end, prefs.zone) +
            " exclusive"
          : range}{" "}
        · {dividend ? "By payment time" : "Observation only"}
      </p>
      {range === "Custom" && (
        <div className="row">
          {["start", "end"].map((k) => (
            <label key={k}>
              {k === "start" ? "From" : "Until (exclusive)"}
              <input
                type="date"
                value={q[k] || ""}
                onChange={(e) => change(k, e.target.value)}
              />
            </label>
          ))}
        </div>
      )}
      {open && (
        <div className="row">
          {Object.entries(data?.options || {}).map(([k, v]) => (
            <label key={k}>
              {title(k)}
              <Select
                label={k}
                value={q[k] || ""}
                options={["", ...(v as string[])]}
                on={(s) => change(k, s)}
              />
            </label>
          ))}
          <button onClick={() => set({})}>Reset</button>
        </div>
      )}
      {error ? (
        <Empty>Check date range or connection</Empty>
      ) : !data ? (
        <p>Loading</p>
      ) : data.reason ? (
        <Empty>{data.reason}</Empty>
      ) : dividend ? (
        <Table
          group="Dividends"
          rows={data.dividends.map((i: number) => snap.groups.Dividends[i])}
        />
      ) : (
        <>
          <div className="metrics">
            {data.metrics
              .filter(
                (m: Row) =>
                  all ||
                  [
                    "Decisions",
                    "Risk vetoes",
                    "Orders submitted",
                    "Total fills",
                    "Closed trades",
                    "Net P&L",
                  ].includes(m.name),
              )
              .map((m: Row) => (
                <button
                  key={m.name}
                  onClick={() =>
                    inspect({
                      metric: m.name,
                      value: m.exact,
                      reason: m.reason,
                      events: m.refs.map(
                        ([k, i]: [string, number]) => snap.groups[k][i],
                      ),
                    })
                  }
                >
                  <small>{m.name} ↗</small>
                  <strong>{m.value ?? "Unavailable"}</strong>
                  {m.reason && <small>{m.reason}</small>}
                </button>
              ))}
          </div>
          <button className="link" onClick={() => more(!all)}>
            {all ? "Show summary" : "View all metrics"}{" "}
            <ChevronRight size={14} />
          </button>
        </>
      )}
    </section>
  );
}

export function Equity({ portfolio = false }: { portfolio?: boolean }) {
  const { snap, prefs, inspect, go, book, setBook } = useApp();
  const [overview, setOverview] = useState(false);
  const books: Row[] = snap.books,
    selected = portfolio ? book : "Combined";
  const b = books.find((b) => b.name === selected);
  if (!b)
    return (
      <Empty>
        Select AI Agents, Simulation or Portfolio for financial history.
      </Empty>
    );
  const g = snap.groups;
  const risk = g.Risk || [];
  return (
    <>
      {portfolio && (
        <div className="row">
          <Select
            label="Portfolio"
            value={book}
            on={setBook}
            options={books.map((b) => b.name)}
          />
          <button onClick={() => setOverview(!overview)}>
            Unified account · Planned
          </button>
        </div>
      )}
      {overview ? (
        <Empty>
          Broker reconciliation unavailable. Research balances remain
          independent.
        </Empty>
      ) : (
        <>
          <div className="split">
            <section className="hero">
              <div className="line">
                <div>
                  <small>
                    {selected === "Combined"
                      ? "Combined research equity"
                      : title(selected) + " research equity"}
                  </small>
                  <div className="row">
                    <strong className="big">
                      {b.equity ?? "Unavailable"} <span>USD</span>
                    </strong>
                    <b className={tone(b.change)}>
                      {signed(b.change)}
                      {b.change != null ? "%" : ""} <small>net return</small>
                    </b>
                  </div>
                </div>
                <button onClick={() => inspect(b)}>
                  Details <ArrowUpRight size={15} />
                </button>
              </div>
              <small>
                {selected === "Combined"
                  ? "Sum of four independent synthetic portfolios"
                  : "One independent simulation"}{" "}
                · Start {b.start} USD
              </small>
              <Chart name={selected} key={selected + prefs.chart} />
            </section>
            <section className="balances">
              <div className="line">
                <h2>Capital summary</h2>
                <ChartNoAxesCombined color="#54A5FF" />
              </div>
              {Object.entries({
                available: "Available cash",
                reserved: "Reserved cash",
                invested: "Invested capital",
                realized: "Realized P&L",
                unrealized: "Unrealized P&L",
                paid: "Dividends received",
                net: "Net P&L",
              }).map(([k, l]) => (
                <div className="pair" key={k}>
                  <span>{l}</span>
                  <b
                    className={
                      ["net", "realized", "unrealized"].includes(k)
                        ? tone(b[k])
                        : ""
                    }
                  >
                    {b[k] ?? "Unavailable"} USD
                  </b>
                </div>
              ))}
              <button className="link" onClick={() => go(4)}>
                Capital Management <ArrowUpRight size={16} />
              </button>
            </section>
          </div>
          <div className="cards">
            {books.slice(0, 4).map((p, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={p.name}
                  className="agent"
                  onClick={() => {
                    setBook(p.name);
                    go(3);
                  }}
                >
                  <div className="row">
                    <Icon color={colors[i]} size={20} />
                    {title(p.name)}
                    <ArrowUpRight size={15} />
                  </div>
                  <div className="line">
                    <strong>
                      {p.equity ?? "Unavailable"} <small>USD</small>
                    </strong>
                    <b className={tone(p.change)}>{signed(p.change)}%</b>
                  </div>
                  <Chart mini name={p.name} color={colors[i]} />
                  <small>vs flat cash · {signed(p.change)} pp</small>
                </button>
              );
            })}
          </div>
          {portfolio ? (
            <>
              <section>
                <h2>Holdings and concentration</h2>
                <p>USD · Weight in % of book equity</p>
                <Table
                  group="Positions"
                  rows={(g.Positions || []).filter(
                    (r: Row) => book === "Combined" || r.portfolio === book,
                  )}
                />
              </section>
              {["Samples", "Journal", "Dividends"].map((k) => (
                <section key={k}>
                  <h2>{k}</h2>
                  <Table
                    group={k}
                    rows={(g[k] || []).filter(
                      (r: Row) => book === "Combined" || r.portfolio === book,
                    )}
                  />
                </section>
              ))}
            </>
          ) : (
            <>
              <Productivity />
              <div className="split">
                <section>
                  <div className="line">
                    <h2>Agent activity</h2>
                    <button className="link" onClick={() => go(1)}>
                      AI Agents ↗
                    </button>
                  </div>
                  <Table
                    group="Decisions"
                    rows={g.Decisions?.slice(-4)}
                    compact
                  />
                </section>
                <section>
                  <div className="row">
                    <Shield color="#54A5FF" />
                    <h2>Risk Controller</h2>
                  </div>
                  <p>
                    {risk.length
                      ? "Historical evaluations · " + risk.length
                      : "Evaluation unavailable"}
                  </p>
                  <p>
                    {snap.status === "halted"
                      ? "Recorded halt"
                      : "Current safety unknown"}
                  </p>
                  <button onClick={() => go(6)}>Review risk</button>
                </section>
              </div>
              {["Orders", "Fills", "Positions"].map((k) => (
                <section key={k}>
                  <div className="line">
                    <h2>{k}</h2>
                    <button className="link" onClick={() => go(2)}>
                      Trading Floor ↗
                    </button>
                  </div>
                  <Table group={k} rows={g[k]?.slice(-4).reverse()} compact />
                </section>
              ))}
            </>
          )}
        </>
      )}
    </>
  );
}
