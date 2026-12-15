import { useState } from "react";
import { LockKeyhole, MessageCircle, Wallet, Plus } from "lucide-react";
import { api, useApp, Row, Select, Facts, title } from "./common";
import { Drafts } from "./reports";
import { periods } from "./format.mjs";

const options: Record<string, string[]> = {
  account: ["Offline demo"],
  currency: ["USD", "EUR"],
  purpose: [
    "Auto allocation",
    "Long-term investment",
    "Dividend investment",
    "Executive Order",
    "Retain cash",
  ],
  target: ["Amount", "Quantity"],
  funding: ["Available cash", "Future deposit"],
  horizon: ["Intraday", "Swing", "Position", "Long-term", "Dividend"],
  management: [
    "Fully managed by MAD",
    "Owner-directed long-term holding",
    "Monitor only",
    "Sale requires confirmation",
  ],
};
const base = {
  account: "Offline demo",
  amount: "",
  currency: "USD",
  expires: "",
};
export function Compose({ funding = false }: { funding?: boolean }) {
  const { link, setLink, mutate, go } = useApp();
  const initial = funding
    ? {
        ...base,
        purpose: link?.id ? "Executive Order" : "Retain cash",
        amount: link?.budget || "",
        currency: link?.currency || "EUR",
        reference: link?.id || null,
      }
    : {
        ...base,
        target: "Amount",
        instrument: link?.symbol || "",
        budget: link?.budget || "",
        currency: link?.currency || "USD",
        funding: "Future deposit",
        reference: "",
        constraints: "",
        horizon: "Long-term",
        management: "Monitor only",
      };
  const [form, set] = useState<Row>(initial),
    [review, show] = useState(false),
    [id, setId] = useState<string>();
  const kind = funding ? "funding" : "instruction";
  function edit(d: Row) {
    setId(d.id);
    show(false);
    set(Object.fromEntries(Object.keys(initial).map((k) => [k, d[k]])));
    window.scrollTo(0, 0);
  }
  const labels: Row = {
    expires: "Expires (local time)",
    budget: "Maximum budget including costs",
    instrument: "Instrument and exchange (manual draft)",
    reference: "Future deposit reference",
    constraints: "Execution constraints",
    management: "Position management",
    account: "Platform / account",
  };
  return (
    <>
      <section>
        <div className="row">
          {funding ? <Wallet /> : <LockKeyhole />}
          <h2>{funding ? "Add Funds" : "Investment instruction"}</h2>
          <span className="badge">Offline draft</span>
        </div>
        <p>
          {funding
            ? "No broker connected. Drafts create no available cash."
            : "An owner preference cannot override risk controls. Manual drafts cannot be submitted. Only the reviewed synthetic fixture can run."}
        </p>
        <div className="steps">
          <b>01 · {funding ? "Funding intent" : "Terms"}</b>
          <b className={review ? "blue" : ""}>02 · Review</b>
          <small>
            03 · {funding ? "Broker portal" : "Confirm"} unavailable
          </small>
        </div>
        {review ? (
          <>
            <Facts data={form} />
            {funding && (
              <>
                <h3>Broker-hosted options</h3>
                <p>
                  iDEAL, Open Banking and SEPA are unverified and unavailable.
                  Settlement must be reconciled independently.
                </p>
              </>
            )}
            <div className="row">
              <button onClick={() => show(false)}>Back</button>
              <button
                className="primary"
                onClick={async () => {
                  if (await mutate(kind, { ...form, id })) {
                    setLink(null);
                    setId(undefined);
                    show(false);
                    set(initial);
                    if (funding) go(4);
                  }
                }}
              >
                Save local draft
              </button>
              <button disabled>
                {funding ? "Continue to broker" : "Confirm and execute"}
              </button>
            </div>
          </>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              show(true);
            }}
          >
            <div className="fields">
              {Object.keys(form)
                .filter((k) => !(funding && k === "reference"))
                .map((k) => (
                  <label key={k}>
                    {labels[k] || title(k)}
                    {options[k] ? (
                      <Select
                        label={k}
                        value={form[k]}
                        options={options[k]}
                        on={(v) => set({ ...form, [k]: v })}
                      />
                    ) : (
                      <input
                        required={!["constraints", "reference"].includes(k)}
                        maxLength={150}
                        type={k === "expires" ? "datetime-local" : "text"}
                        pattern={
                          ["amount", "budget"].includes(k)
                            ? "[0-9]+([.][0-9]{1,8})?"
                            : undefined
                        }
                        value={
                          k === "expires" && form[k]
                            ? new Date(
                                Date.parse(form[k]) -
                                  new Date(form[k]).getTimezoneOffset() * 60000,
                              )
                                .toISOString()
                                .slice(0, 16)
                            : form[k]
                        }
                        onChange={(e) =>
                          set({
                            ...form,
                            [k]:
                              k === "expires" && e.target.value
                                ? new Date(e.target.value).toISOString()
                                : e.target.value,
                          })
                        }
                      />
                    )}
                  </label>
                ))}
            </div>
            {funding && form.reference && (
              <p>Linked instruction · {form.reference}</p>
            )}
            <div className="row">
              <button className="primary">
                Review {funding ? "funding" : "instruction"}
              </button>
              {!funding && (
                <button
                  type="button"
                  onClick={() => {
                    setLink({ budget: form.budget, currency: form.currency });
                    go(11);
                  }}
                >
                  Add Funds
                </button>
              )}
            </div>
          </form>
        )}
      </section>
      <section>
        <h2>Saved drafts</h2>
        <Drafts kind={kind} edit={edit} />
      </section>
    </>
  );
}
export function Ask() {
  const { go, mutate, setLink, catalog, inspect } = useApp(),
    [message, set] = useState("");
  return (
    <>
      <section>
        <div className="row">
          <MessageCircle color="#54A5FF" />
          <h2>Research notebook</h2>
        </div>
        <p>
          Use PINE or BASK for a synthetic report. External research and
          language models are unavailable. Do not enter credentials.
        </p>
        {[
          "I am interested in KLM shares. Research whether this is a sensible investment.",
          "I want to invest EUR 250. Decide how to allocate it.",
        ].map((x) => (
          <button key={x} className="prompt" onClick={() => set(x)}>
            {x}
          </button>
        ))}
        <textarea
          aria-label="Research request"
          placeholder="Describe a research question…"
          maxLength={1000}
          value={message}
          onChange={(e) => set(e.target.value)}
        />
        <div className="row">
          <button
            disabled={!message.trim()}
            className="primary"
            onClick={async () => {
              if (await mutate("research", { message })) set("");
            }}
          >
            Save research draft
          </button>
          <button
            onClick={() => {
              setLink({
                currency: "EUR",
                budget: message.match(/EUR\s+(\d+(?:\.\d+)?)/i)?.[1],
              });
              go(11);
            }}
          >
            <Plus size={16} /> Add Funds
          </button>
        </div>
        <h3>Planned research workflow</h3>
        <p>
          Resolve listing → verify sources → review fundamentals and technicals
          → compare agent views → assess risk and portfolio fit → watchlist or
          proposal
        </p>
        <button className="link" onClick={() => go(2)}>
          Inspect recorded evidence ↗
        </button>
      </section>
      <section>
        <h2>Local questions</h2>
        {catalog.drafts
          .filter((d: Row) => d.kind === "research" && d.analysis)
          .map((d: Row) => (
            <div key={d.id}>
              <h3>
                {d.analysis.intent} · {d.analysis.consensus}
              </h3>
              <p>{d.analysis.missing}</p>
              <button
                className="link"
                onClick={() => inspect({ ...d.analysis, proposal: d.proposal })}
              >
                Research evidence ↗
              </button>
              {d.proposal && (
                <button
                  onClick={() => {
                    setLink(d.proposal);
                    go(d.analysis.intent === "Funding intent" ? 11 : 9);
                  }}
                >
                  Review draft
                </button>
              )}
            </div>
          ))}
        <Drafts kind="research" />
      </section>
    </>
  );
}
export function Settings() {
  const { prefs, update, run, names } = useApp();
  return (
    <>
      <section>
        <button onClick={() => api("logout", {}).then(() => location.reload())}>
          Sign out
        </button>
        <h2>Display preferences</h2>
        <p>Saved locally. Changes apply to presentation only.</p>
        <div className="fields">
          {Object.entries({
            zone: [
              "Europe/Amsterdam",
              "UTC",
              "America/New_York",
              "Europe/London",
              "Asia/Tokyo",
            ],
            period: periods.slice(0, -1),
            density: ["Comfortable", "Compact"],
            chart: ["Equity", "Return"],
            rows: ["5", "10", "20"],
          }).map(([k, opts], i) => (
            <label key={k}>
              {
                [
                  "Reporting timezone",
                  "Default reporting range",
                  "Display density",
                  "Chart preference",
                  "Table rows",
                ][i]
              }
              <Select
                label={k}
                value={String(prefs[k])}
                options={opts}
                on={(v) => {
                  if (k === "period")
                    Object.keys(sessionStorage)
                      .filter((x) => x.startsWith("filters-"))
                      .forEach((x) => sessionStorage.removeItem(x));
                  update({ [k]: k === "rows" ? Number(v) : v });
                }}
              />
            </label>
          ))}
        </div>
        <p>Dataset · {run ? names[run.kind] : "Unavailable"}</p>
      </section>
      <section>
        <h2>Operational settings · Planned</h2>
        <p>
          Only future authenticated configuration can change investment
          policies.
        </p>
        <div className="fields">
          {[
            "Base currency",
            "Broker",
            "AI provider",
            "Agent activation",
            "Strategy permissions",
            "Investment horizons",
            "Capital allocations",
            "Cash reserves",
            "Dividend reinvestment",
            "Research cadence",
            "Instrument universe",
            "Notifications",
            "Resource budgets",
            "Operator controls",
          ].map((x) => (
            <label key={x}>
              {x}
              <select disabled>
                <option>Unavailable</option>
              </select>
            </label>
          ))}
        </div>
      </section>
    </>
  );
}
