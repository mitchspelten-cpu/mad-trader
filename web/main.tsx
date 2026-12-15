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
  identify,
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
import { intervention, pages, stopLabel, resolveDataset } from "./format.mjs";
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
import { Unified } from "./unified";
function App() {
  const [invalid, rejectDataset] = useState<string>();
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
    [archive, show] = useState(false);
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
    run: Run | undefined = resolveDataset(
      runs.filter((r) => r.id !== invalid),
      prefs.selected,
    );
  const recordings = runs.filter((r) => r.state === "recorded" && r.digest);
  const usingArchive = page === 7 && archive;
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
          if (!valid) return;
          if (s.digest !== run.digest || s.id !== run.id)
            throw Error("Snapshot mismatch");
          set(s);
        })
        .catch((e) => {
          if (!valid) return;
          if (
            run.id !== "agents" &&
            (e.status === 409 || e.message === "Snapshot mismatch") &&
            recordings.some((r) => r.id === "agents")
          ) {
            rejectDataset(run.id);
            warn("Saved dataset unavailable. Showing AI Agents.");
          } else warn("Snapshot unavailable or invalid");
        })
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
    rejectDataset(undefined);
    show(false);
    setBook("Combined");
    inspect(undefined);
    if (!active) stop("");
    return update({ selected: id });
  }
  async function start(kind: string) {
    const result = await mutate("start", { kind });
    if (result) {
      await select(result.id);
      go(kind === "learn" ? 7 : 0);
    }
  }
  const operating = catalog?.unified?.state;
  const working = [
    "Monitoring",
    "Running",
    "Researching",
    "Market closed",
    "Emergency stop requested",
    "Stop unconfirmed",
    "Reconciliation required",
  ].includes(operating);
  async function halt() {
    if (working) {
      stop("sending");
      stop((await mutate("interrupt", {})) ? "" : "failed");
      return;
    }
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
  const library = (
    <section className="library">
      <h2>Recorded experiments</h2>
      <p>
        Historical synthetic datasets · Open a recording to inspect its
        evidence.
      </p>
      {recordings.map((r) => (
        <button
          key={r.id}
          className="archiveEntry"
          onClick={() => {
            select(r.id);
            go(
              (
                {
                  learn: 7,
                  risk: 6,
                  portfolio: 3,
                  replay: 2,
                  "market-data": 2,
                  agents: 1,
                  simulate: 0,
                } as Row
              )[r.kind],
            );
          }}
        >
          <Database size={16} /> <b>{names[r.kind]}</b>
          <small>{r.id === run?.id ? "Selected" : "Open"}</small>
          <ChevronRight size={16} />
        </button>
      ))}
      {!recordings.length && (
        <Empty>
          No recordings installed. Run the documented record command.
        </Empty>
      )}
      {runs.some((r) => r.state !== "recorded") && (
        <>
          <h3>Local runs</h3>
          {runs
            .filter((r) => r.state !== "recorded")
            .map((r) => (
              <button
                key={r.id}
                className="archiveEntry"
                onClick={() => {
                  if (r.digest || r.state === "running") {
                    select(r.id);
                    go(r.kind === "learn" ? 7 : 0);
                  } else inspect(r);
                }}
              >
                <Clock size={16} /> {names[r.kind]} ·{" "}
                {date(r.created, prefs.zone)}
                <small>{r.state}</small>
                <ChevronRight size={16} />
              </button>
            ))}
        </>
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
                disabled={!live && !working}
                onClick={halt}
                title={
                  working
                    ? "Stop offline session"
                    : live
                      ? "Stop " + live.id
                      : "No active execution"
                }
              >
                <Square size={13} fill="currentColor" />
                {working || operating === "Emergency stopped"
                  ? intervention(operating, pending, bad)
                  : status}
              </button>
            </div>
            <div className="row tools">
              <select
                aria-label="Selected experiment"
                title="Dataset · synthetic recordings"
                value={run?.id || ""}
                onChange={(e) => select(e.target.value)}
              >
                {!run && <option value="">No dataset</option>}
                <optgroup label="Synthetic recordings">
                  {recordings.map((r) => (
                    <option key={r.id} value={r.id}>
                      {names[r.kind]}
                    </option>
                  ))}
                </optgroup>
                {run && run.state !== "recorded" && (
                  <optgroup label="Local run">
                    <option value={run.id}>{names[run.kind]} · Run</option>
                  </optgroup>
                )}
              </select>
              <small className="state">
                {bad
                  ? "Disconnected"
                  : active
                    ? "Running"
                    : run?.state === "recorded"
                      ? "Historical"
                      : run?.state || "Idle"}{" "}
                · Session {visible?.session || "unknown"}
                <br />
                <span>
                  {prefs.zone} · {visible ? "Synthetic" : "No live feed"}
                </span>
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
                {!independent && !usingArchive && (
                  <small>
                    {visible ? (
                      <>
                        {names[visible.kind]} ·{" "}
                        {visible.at
                          ? date(visible.at, prefs.zone)
                          : "Recorded evidence"}{" "}
                        ·{" "}
                        <button className="link" onClick={() => inspect(run)}>
                          View source ↗
                        </button>
                      </>
                    ) : (
                      "Synthetic research workspace"
                    )}
                  </small>
                )}
              </div>
              {page === 7 && (
                <div className="row labActions">
                  <button aria-pressed={archive} onClick={() => show(!archive)}>
                    <History size={16} />
                    {archive ? "Research results" : "Recorded experiments"}
                  </button>
                  <button
                    disabled={
                      bad ||
                      !!active ||
                      !catalog ||
                      !["Ready", "Unconfigured", "Canceled"].includes(operating) ||
                      runs.some((r) =>
                        ["failed", "interrupted"].includes(r.state),
                      )
                    }
                    onClick={() => start("simulate")}
                  >
                    <Play size={14} />
                    Start simulation
                  </button>
                  <button
                    disabled={
                      bad ||
                      !!active ||
                      !catalog ||
                      !["Ready", "Unconfigured", "Canceled"].includes(operating) ||
                      runs.some((r) =>
                        ["failed", "interrupted"].includes(r.state),
                      )
                    }
                    onClick={() => start("learn")}
                  >
                    <FlaskConical size={15} />
                    Run research
                  </button>
                </div>
              )}
            </div>
            {bad ? (
              <p role="alert">Disconnected · State unconfirmed</p>
            ) : (
              <Unified page={page} />
            )}
            {quality && !independent && !usingArchive && (
              <p className="warn">
                Historical data gap · Review pending mark problems in Risk
                Center.
              </p>
            )}
            {!catalog ? (
              <Empty>
                {bad ? "Cannot reach local API" : "Loading workspace"}
              </Empty>
            ) : usingArchive ? (
              library
            ) : independent ? (
              reports[page]
            ) : loading || (run?.digest && snap?.id !== run.id && !error) ? (
              <Empty>Loading snapshot</Empty>
            ) : !visible ? (
              run ? (
                <Empty>{run.state} · No complete snapshot available</Empty>
              ) : (
                <Empty>
                  No dataset installed. Open Learning Lab to review
                  availability.
                </Empty>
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
function Gate() {
  const [state, set] = useState("Checking session");
  useEffect(() => {
    const expire = () => {
      identify("");
      set("Sign in");
    };
    window.addEventListener("expired", expire);
    api("session")
      .then((s) => {
        identify(s.csrf || "");
        set(s.csrf ? "active" : s.enrolled ? "Sign in" : "Enroll");
      })
      .catch(() => set("Offline"));
    return () => window.removeEventListener("expired", expire);
  }, []);
  if (state === "active") return <App />;
  return (
    <section className="ownerGate">
      <small>OFFLINE SIMULATION</small>
      <h1>MAD Trader</h1>
      {state === "Enroll" ? (
        <p>
          Enroll the owner in your local terminal with{" "}
          <code>bash web/mad enroll</code>, then reload.
        </p>
      ) : state === "Sign in" || state === "Try again" ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const password = new FormData(form).get("password");
            form.reset();
            try {
              identify((await api("login", { password })).csrf);
              set("active");
            } catch {
              set("Try again");
            }
          }}
        >
          <label>
            Owner password
            <input
              type="password"
              autoComplete="current-password"
              required
              name="password"
            />
          </label>
          <button className="primary">Sign in</button>
          {state === "Try again" && (
            <p role="alert">
              Sign-in failed. Check your password or retry in five minutes.
            </p>
          )}
        </form>
      ) : (
        state
      )}
    </section>
  );
}
createRoot(document.getElementById("root")!).render(<Gate />);
