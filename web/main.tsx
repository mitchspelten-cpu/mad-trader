import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Bot,
  Activity,
  ChartPie,
  Wallet,
  Coins,
  Shield,
  FlaskConical,
  MessagesSquare,
  ClipboardList,
  Settings2,
  PanelLeft,
  Plus,
  Square,
  Play,
  Database,
  ChevronRight,
  Clock,
  History,
} from "lucide-react";
import {
  api,
  Context,
  date,
  Empty,
  Inspector,
  names,
  Row,
  Run,
  Snapshot,
  Table,
} from "./common";
import { Equity } from "./dashboard";
import { Agents, Capital, Dividends, Floor, Learning, Risk } from "./reports";
import { Ask, Compose, Settings } from "./drafts";
import { pages, stopLabel } from "./format.mjs";
import "./style.css";

const icons = [
  LayoutDashboard,
  Bot,
  Activity,
  ChartPie,
  Wallet,
  Coins,
  Shield,
  FlaskConical,
  MessagesSquare,
  ClipboardList,
  Settings2,
];
const route = () =>
  Math.max(
    0,
    [...pages, "Add Funds"].findIndex(
      (p) => p.replaceAll(" ", "-") === location.hash.slice(1),
    ),
  );
function App() {
  const [narrow, setNarrow] = useState(innerWidth < 1024);
  useEffect(() => {
    const resize = () => setNarrow(innerWidth < 1024);
    addEventListener("resize", resize);
    return () => removeEventListener("resize", resize);
  }, []);
  const [page, setPage] = useState(route),
    [rail, collapse] = useState(localStorage.rail === "small"),
    [drawer, toggle] = useState(false);
  const [catalog, put] = useState<Row>(),
    [snap, set] = useState<Snapshot>(),
    [item, inspect] = useState<Row>(),
    [book, setBook] = useState("Combined"),
    [link, setLink] = useState<Row | null>(null);
  const [bad, fail] = useState(false),
    [error, warn] = useState(""),
    [loading, busy] = useState(false),
    [pending, stop] = useState(""),
    [chooser, show] = useState(false);
  const focus = useRef<HTMLElement | null>(null);
  const refresh = async () => {
    try {
      const data = await api("catalog");
      put(data);
      fail(false);
    } catch {
      fail(true);
    }
  };
  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 1800);
    const nav = () => {
      setPage(route());
      toggle(false);
      show(false);
      inspect(undefined);
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", nav);
    return () => {
      clearInterval(id);
      removeEventListener("hashchange", nav);
    };
  }, []);
  const prefs = catalog?.preferences || {},
    runs: Run[] = catalog?.experiments || [],
    active = runs.find((r) => r.state === "running"),
    run = runs.find((r) => r.id === prefs.selected);
  const live = active?.kind === "simulate" ? active : undefined;
  const target = live || runs.find((r) => r.id === pending) || run;
  useEffect(() => {
    let valid = true;
    set(undefined);
    inspect(undefined);
    busy(!!run?.digest);
    if (run?.digest)
      api("snapshot/" + run.id)
        .then((s) => {
          if (valid && s.digest === run.digest) set(s);
        })
        .catch(() => valid && warn("Snapshot unavailable or invalid"))
        .finally(() => valid && busy(false));
    return () => {
      valid = false;
    };
  }, [run?.id, run?.digest]);
  async function mutate(k: string, d: Row) {
    warn("");
    try {
      const result = await api(k, d);
      await refresh();
      return result;
    } catch (e) {
      warn((e as Error).message);
      return null;
    }
  }
  function update(changes: Row) {
    return mutate("preferences", { ...prefs, ...changes });
  }
  function select(id: string) {
    show(false);
    setBook("Combined");
    inspect(undefined);
    if (!active) stop("");
    update({ selected: id });
  }
  async function start(kind: string) {
    const result = await mutate("start", { kind });
    if (result) {
      select(result.id);
      go(kind === "learn" ? 7 : 0);
    }
  }
  async function halt() {
    if (!live) return;
    stop(live.id);
    const ack = await mutate("stop", { id: live.id });
    if (!ack) stop("failed");
  }
  function go(i: number) {
    toggle(false);
    show(false);
    inspect(undefined);
    setPage(i);
    location.hash = (pages[i] || "Add Funds").replaceAll(" ", "-");
    window.scrollTo(0, 0);
  }
  const halted = target?.state === "halted" && target.receipt;
  const status = stopLabel(
    live && pending === live.id ? { ...live, requested: true } : target,
    pending === "failed" || !!(bad && live),
  );
  const visible =
    snap && snap.id === run?.id && snap.digest === run?.digest
      ? snap
      : undefined;
  const quality = visible?.groups.Samples?.some(
    (h: Row) => Object.keys(h.problems || {}).length,
  );
  const context = {
    catalog,
    snap: visible,
    run,
    inspect: (r: Row) => {
      focus.current = document.activeElement as HTMLElement;
      inspect(r);
    },
    mutate,
    select,
    names,
    prefs,
    book,
    setBook,
    go,
    update,
    link,
    setLink,
  };
  const picker = (
    <section>
      <div className="line">
        <h2>Recorded experiments</h2>
        <History color="#54A5FF" />
      </div>
      <p>
        Select a historical synthetic report or explicitly start a new isolated
        run.
      </p>
      <div className="tiles">
        {runs.map((r) => (
          <button key={r.id} className="agent" onClick={() => select(r.id)}>
            <div className="line">
              <Database size={18} />
              <ChevronRight size={16} />
            </div>
            <b>{names[r.kind]}</b>
            <small>
              {r.state} · {r.id.slice(0, 9)}
            </small>
          </button>
        ))}
      </div>
      {!runs.length && (
        <Empty>No recordings. Use the documented record command.</Empty>
      )}
    </section>
  );
  const reports = [
    <Equity />,
    <Agents />,
    <Floor />,
    <Equity portfolio />,
    <Capital />,
    <Dividends />,
    <Risk />,
    <Learning />,
    <Ask />,
    <Compose />,
    <Settings />,
    <Compose funding />,
  ];
  const independent = [4, 8, 9, 10, 11].includes(page);
  return (
    <Context.Provider value={context}>
      <div
        className={
          "shell " +
          (rail ? "small " : "") +
          (drawer ? "drawer " : "") +
          (prefs.density === "Compact" ? "compact" : "")
        }
        onKeyDown={(e) => {
          if (e.key === "Escape") toggle(false);
        }}
      >
        <nav aria-label="Main">
          <div className="brand">
            <svg width="37" height="36" viewBox="0 0 42 36" aria-hidden="true">
              <path
                d="M3 29L12 8L20 24L29 8L38 29"
                stroke="#54A5FF"
                strokeWidth="5"
                strokeLinejoin="round"
                fill="none"
              />
              <path d="M14 30L22 30" stroke="#48DBA3" strokeWidth="4" />
            </svg>
            <div>
              <strong>MAD Trader</strong>
              <small>Mitch' Automatic Day Trader</small>
            </div>
          </div>
          {pages.map((p, i) => {
            const Icon = icons[i];
            return (
              <button
                key={p}
                title={p}
                aria-label={p}
                aria-current={page === i ? "page" : undefined}
                onClick={() => go(i)}
              >
                <Icon size={19} />
                <span>{p}</span>
              </button>
            );
          })}
          <div className="foot">
            <Database size={16} />
            <span>Local workspace</span>
          </div>
        </nav>
        <main>
          <header>
            <div className="row top">
              <button
                className="menu"
                aria-label="Toggle navigation"
                onClick={() => {
                  if (innerWidth < 1024) toggle(!drawer);
                  else {
                    collapse(!rail);
                    localStorage.rail = rail ? "full" : "small";
                  }
                }}
              >
                <PanelLeft size={19} />
              </button>
              <b className="mobile">MAD Trader</b>
              <span className="badge">Offline simulation</span>
              <button
                className="stop"
                disabled={!live}
                onClick={halt}
                title={live ? "Stop " + live.id : "No active execution"}
              >
                <Square size={13} fill="currentColor" />
                {status}
              </button>
            </div>
            <div className="row tools">
              <select
                aria-label="Selected experiment"
                value={run?.id || ""}
                onChange={(e) => select(e.target.value)}
              >
                <option value="">Experiments</option>
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {narrow
                      ? (
                          {
                            replay: "Replay",
                            "market-data": "Market",
                            risk: "Risk",
                            agents: "Agents",
                            portfolio: "Portfolio",
                            simulate: "Sim",
                            learn: "Lab",
                          } as Row
                        )[r.kind]
                      : names[r.kind]}
                    {r.state === "recorded"
                      ? narrow
                        ? ""
                        : " · Recording"
                      : " · " + r.id.slice(0, narrow ? 4 : 7)}
                  </option>
                ))}
              </select>
              <small>
                {bad
                  ? "Disconnected"
                  : active
                    ? "Running · " + active.id.slice(0, 5)
                    : run?.state === "recorded"
                      ? "Historical"
                      : run?.state || "Idle"}{" "}
                · Session {visible?.session || "unknown"}
                <br />
                {prefs.zone} · {visible ? "Historical data" : "No current feed"}
              </small>
              <button
                className="primary"
                onClick={() => {
                  setLink(null);
                  go(11);
                }}
              >
                <Plus size={16} /> Add Funds
              </button>
            </div>
          </header>
          {(bad || error || active || pending || halted) && (
            <div className="notice" role="status">
              {bad ? "Disconnected · Stale data · Safety unknown " : ""}
              {error}{" "}
              {active && (
                <>
                  {" "}
                  {names[active.kind]} · {active.id} · {active.progress}%{" "}
                  {active.kind === "learn" && (
                    <button onClick={() => mutate("stop", { id: active.id })}>
                      {active.requested
                        ? "Cancellation requested"
                        : "Cancel research"}
                    </button>
                  )}
                </>
              )}{" "}
              {pending && status}{" "}
              {pending === "failed" && (
                <button onClick={halt}>Retry delivery</button>
              )}{" "}
              {halted && (
                <button onClick={() => inspect(target)}>
                  Verified halt receipt · {target.receipt?.slice(0, 10)}
                </button>
              )}
            </div>
          )}
          <div className="body">
            <div className="line heading">
              <div>
                <h1>{pages[page] || "Add Funds"}</h1>
                <small>
                  {visible ? (
                    <>
                      {names[visible.kind]} ·{" "}
                      {visible.at
                        ? date(visible.at, prefs.zone)
                        : "Recorded evidence"}{" "}
                      ·{" "}
                      <button className="link" onClick={() => inspect(run)}>
                        Source {run?.source?.slice(0, 8)} ↗
                      </button>
                    </>
                  ) : (
                    "Synthetic research workspace"
                  )}
                </small>
              </div>
              <div className="row">
                <button onClick={() => show(!chooser)}>
                  <History size={16} /> Experiments
                </button>
                <button
                  disabled={bad || !!active || !catalog}
                  onClick={() => start(page === 7 ? "learn" : "simulate")}
                >
                  <Play size={14} />{" "}
                  {page === 7 ? "Run research" : "Start simulation"}
                </button>
              </div>
            </div>
            {quality && (
              <p className="warn">
                Historical data gap · Review pending mark problems in Risk
                Center.
              </p>
            )}
            {!catalog ? (
              <Empty>
                {bad ? "Cannot reach local API" : "Loading workspace"}
              </Empty>
            ) : chooser ? (
              picker
            ) : independent ? (
              reports[page]
            ) : loading ? (
              <Empty>Loading snapshot</Empty>
            ) : !visible ? (
              run ? (
                <Empty>{run.state} · No complete snapshot available</Empty>
              ) : (
                picker
              )
            ) : (
              <div className="stack" key={visible.id}>
                {page === 0 && !visible.books.length ? (
                  <section>
                    <h2>{names[visible.kind]} · Historical report</h2>
                    <p>No combined valuation in this recording.</p>
                    {visible.kind === "learn" ? (
                      <button onClick={() => go(7)}>Open Learning Lab</button>
                    ) : (
                      <Table
                        group={visible.kind === "risk" ? "Cases" : "Market"}
                      />
                    )}
                  </section>
                ) : (
                  reports[page]
                )}
              </div>
            )}
            {page === 0 && catalog && (
              <section>
                <div className="line">
                  <h2>Research and instructions</h2>
                  <button onClick={() => go(8)}>Ask MAD ↗</button>
                </div>
                <p>
                  {
                    catalog.drafts.filter((r: Row) => r.kind === "research")
                      .length
                  }{" "}
                  research drafts ·{" "}
                  {
                    catalog.drafts.filter((r: Row) => r.kind === "instruction")
                      .length
                  }{" "}
                  Executive Order drafts · Execution disabled
                </p>
              </section>
            )}
          </div>
        </main>
        {item && (
          <Inspector
            item={item}
            close={() => {
              inspect(undefined);
              focus.current?.focus();
            }}
          />
        )}
      </div>
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
