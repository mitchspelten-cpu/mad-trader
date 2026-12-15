import React, { useState as state, createContext, useContext } from "react";
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Search,
  X,
  Database,
  ArrowUpDown,
} from "lucide-react";
import { details } from "./format.mjs";
export type Row = Record<string, any>;
export interface Run {
  id: string;
  kind: string;
  state: string;
  progress: number;
  source: string;
  digest: string;
  created: string;
  requested?: string;
  receipt?: string;
}
export interface Snapshot {
  id: string;
  kind: string;
  digest: string;
  at: string;
  books: Row[];
  history: Row[];
  groups: Record<string, Row[]>;
  status: string;
  session: string;
  receipt: string;
  baseline: string;
}
export const names: Record<string, string> = {
  replay: "Original Replay",
  "market-data": "Market Data",
  portfolio: "Portfolio",
  risk: "Risk Controller",
  simulate: "Simulation",
  agents: "AI Agents",
  learn: "Learning Lab",
};
export const Context = createContext<any>(null);
export const useApp = () => useContext(Context);
export let csrf = "";
export function identify(value: string) {
  csrf = value;
}
export async function api(path: string, body?: unknown) {
  const r = await fetch(
    "/api/v1/" + path,
    body
      ? {
          signal: AbortSignal.timeout(8000),
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Command": crypto.randomUUID().replaceAll("-", ""),
            "X-CSRF": csrf,
            "X-Mad-Local": "draft-or-simulation",
          },
          body: JSON.stringify(body),
        }
      : { signal: AbortSignal.timeout(8000) },
  );
  if (r.status === 401 && path !== "login")
    window.dispatchEvent(new Event("expired"));
  if (!r.ok)
    throw Object.assign(
      Error(
        r.status === 422
          ? "Invalid fields. Check required terms, amount, budget and expiry."
          : "Local request failed. Check the server and reload.",
      ),
      { status: r.status },
    );
  return r.json();
}
export const title = (v: string) =>
  v.replaceAll("_", " ").replace(/^./, (x) => x.toUpperCase());
export function date(t: string, zone: string, short = false) {
  return t
    ? new Intl.DateTimeFormat("en-GB", {
        timeZone: zone,
        ...(short ? {} : { day: "2-digit", month: "short", year: "numeric" }),
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }).format(new Date(t))
    : "Time unavailable";
}
export const Empty = ({
  children = "No records in this snapshot",
}: {
  children?: React.ReactNode;
}) => (
  <div className="empty">
    <Database size={18} />
    {children}
  </div>
);
export function Select({
  label,
  options,
  value,
  on,
}: {
  label: string;
  options: string[];
  value: string;
  on: (v: string) => void;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => on(e.target.value)}
    >
      {options.map((x) => (
        <option key={x} value={x}>
          {x || "All " + label.toLowerCase()}
        </option>
      ))}
    </select>
  );
}
export function Facts({ data }: { data: Row }) {
  return (
    <div className="facts">
      {Object.entries(data).map(([k, v]) => (
        <div key={k}>
          <small>{title(k)}</small>
          <b>{v ?? "Unavailable"}</b>
        </div>
      ))}
    </div>
  );
}
export function Inspector({ item, close }: { item: Row; close: () => void }) {
  const { snap } = useApp();
  return (
    <aside
      className="evidence"
      aria-label="Evidence"
      onKeyDown={(e) => e.key === "Escape" && close()}
    >
      <div className="line">
        <h2>Recorded evidence</h2>
        <button autoFocus onClick={close} aria-label="Close evidence">
          <X />
        </button>
      </div>
      <p>
        {item.unified ? "Unified simulation" : snap?.id} · USD · Exact values
        and UTC source times
      </p>
      <pre>{JSON.stringify(item, null, 2)}</pre>
    </aside>
  );
}
const columns: Record<string, string[]> = {
  Decisions: [
    "at",
    "portfolio",
    "instrument",
    "action",
    "regime",
    "score",
    "reasons",
  ],
  Orders: [
    "at",
    "portfolio",
    "instrument",
    "state",
    "protective",
    "remaining",
    "fees",
  ],
  Fills: [
    "at",
    "portfolio",
    "instrument",
    "side",
    "quantity",
    "price",
    "fee",
    "partial",
  ],
  "Closed trades": [
    "at",
    "portfolio",
    "instrument",
    "entry",
    "duration",
    "pnl",
  ],
  Positions: [
    "portfolio",
    "instrument",
    "asset",
    "quantity",
    "basis",
    "market_value",
    "weight",
  ],
  Samples: ["at", "portfolio", "equity", "breaches", "problems"],
  Risk: ["at", "portfolio", "status", "policy_id", "reasons"],
  Dividends: [
    "portfolio",
    "instrument",
    "effective",
    "payable",
    "eligible",
    "rate",
    "amount",
    "paid",
  ],
  Journal: ["at", "portfolio", "kind", "payload"],
  Market: ["at", "instrument", "price", "regime"],
  Cases: ["case", "details"],
  Registry: ["item", "details"],
  Stress: ["scenario", "details"],
  Evaluations: ["id", "stage", "accounts"],
  History: ["at", "equity", "return"],
  Drafts: ["kind", "amount", "currency", "purpose", "state"],
  Comparison: ["provider", "replay"],
};
function columnClass(key: string) {
  if (
    [
      "portfolio",
      "agent",
      "instrument",
      "action",
      "state",
      "status",
      "at",
      "entry",
    ].includes(key)
  )
    return "identity";
  return [
    "amount",
    "quantity",
    "price",
    "remaining",
    "fees",
    "fee",
    "duration",
    "pnl",
    "basis",
    "market_value",
    "weight",
    "rate",
    "eligible",
    "score",
    "equity",
    "return",
    "baseline",
    "candidate",
    "passive",
  ].includes(key)
    ? "num"
    : "";
}

export function Table({
  group,
  rows,
  compact = false,
}: {
  group: string;
  rows?: Row[];
  compact?: boolean;
}) {
  const { snap, inspect, prefs } = useApp(),
    [query, setQ] = state(""),
    [sort, setSort] = state(""),
    [reverse, setRev] = state(false),
    [page, setPage] = state(0);
  const source: Row[] = rows ?? snap?.groups[group] ?? [];
  if (!source.length) return <Empty />;
  const cols =
    group === "Market" && source[0].record
      ? ["record"]
      : (columns[group] ?? Object.keys(source[0]).slice(0, 5));
  const data = source.filter(
    (r) =>
      !query || JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
  );
  if (sort)
    data.sort(
      (a, b) =>
        String(a[sort]).localeCompare(String(b[sort]), "en", {
          numeric: true,
        }) * (reverse ? -1 : 1),
    );
  const n = compact ? 4 : prefs.rows,
    start = page * n >= data.length ? 0 : page * n;
  function cell(v: any, k: string) {
    if (v == null) return "Unavailable";
    if (["at", "entry", "effective", "payable"].includes(k))
      return date(v, prefs.zone, compact);
    if (Array.isArray(v)) return v.join(", ") || "None";
    if (typeof v === "object") return Object.keys(v).join(", ") || "None";
    if (typeof v === "boolean") return v ? "Yes" : "No";
    return String(v);
  }
  return (
    <>
      {!compact && (
        <div className="line controls">
          <label className="search">
            <Search size={16} />
            <input
              aria-label={"Search " + group}
              placeholder={"Search " + group.toLowerCase()}
              value={query}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(0);
              }}
            />
          </label>
          <small>
            {data.length} records · USD · {prefs.zone}
          </small>
        </div>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {cols.map((k) => (
                <th key={k} className={columnClass(k)}>
                  <button
                    onClick={() => {
                      setSort(k);
                      setRev(sort === k && !reverse);
                    }}
                  >
                    {title(k)}
                    <ArrowUpDown size={11} />
                  </button>
                </th>
              ))}
              <th>Evidence</th>
            </tr>
          </thead>
          <tbody>
            {data.slice(start, start + n).map((r, i) => (
              <tr key={i}>
                {cols.map((k) => (
                  <td key={k} className={columnClass(k)}>
                    {cell(r[k] ?? r.metrics?.[k], k)}
                  </td>
                ))}
                <td>
                  <button
                    className="link"
                    onClick={() => inspect(details(r, snap?.groups || {}))}
                  >
                    View <ArrowUpRight size={14} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!data.length && <Empty>No matches</Empty>}
      {!compact && data.length > n && (
        <div className="row end">
          <button
            aria-label="Previous page"
            disabled={!start}
            onClick={() => setPage(page - 1)}
          >
            <ChevronLeft />
          </button>
          {start + 1} to {Math.min(start + n, data.length)}
          <button
            aria-label="Next page"
            disabled={start + n >= data.length}
            onClick={() => setPage(page + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </>
  );
}
