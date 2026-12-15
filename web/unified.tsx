import { useState } from "react";
import { Facts, useApp, Row } from "./common";

export function Unified({ page }: { page: number }) {
  const { catalog, mutate, go, inspect } = useApp();
  const u = catalog?.unified;
  const [requests, setRequests] = useState("24");
  const [reserve, setReserve] = useState("10");
  const [cadence, setCadence] = useState("5");
  if (!u || ![0, 1, 4, 5, 6, 9, 10].includes(page)) return null;
  const r = u.report,
    t = u.terms;
  const evidence =
    (
      {
        1: r?.research,
        4: r && {
          flows: r.flows,
          lifecycle: r.instruction,
          earmarks: r.earmarks,
          allocations: r.sleeves,
          proceeds: r.proceeds,
        },
        5: r?.dividend,
        6: r?.decisions,
        9: r && {
          confirmation: r.confirmation,
          decisions: r.decisions,
          fills: r.fills,
        },
        10: u.config,
      } as Row
    )[page] || r;
  const review = u.review;
  return (
    <section className="unified">
      <div className="line">
        <h2>
          {page === 9 ? "Synthetic instruction review" : "Unified simulation"}
        </h2>
        <strong role="status">{u.state}</strong>
      </div>
      {page === 9 && (
        <>
          <p>
            One offline session · Owner instruction {t.id} · Synthetic transfer{" "}
            {t.funding}. The session also tests agent allocation, a dividend
            reinvestment, a risk veto and a permanent halt.
          </p>
          <Facts
            data={{
              instrument: t.symbol + " · " + t.exchange,
              quantity: t.quantity,
              limit: t.limit + " USD",
              stop: t.stop + " USD",
              fee_cap: t.fee + " USD",
              deposit_budget: t.budget + " USD",
              policy: t.horizon,
              expires_simulation: t.expires,
            }}
          />
          {u.state === "Unconfigured" && (
            <div className="row">
              <label>
                Cash reserve USD
                <input
                  type="number"
                  min="0"
                  max="89"
                  value={reserve}
                  onChange={(e) => setReserve(e.target.value)}
                />
              </label>
              <label>
                Research cadence in ticks
                <input
                  type="number"
                  min="1"
                  max="8"
                  value={cadence}
                  onChange={(e) => setCadence(e.target.value)}
                />
              </label>
              <label>
                Assessment request cap
                <input
                  type="number"
                  min="1"
                  max="24"
                  value={requests}
                  onChange={(e) => setRequests(e.target.value)}
                />
              </label>
              <button
                className="primary"
                onClick={() =>
                  mutate("confirm", {
                    review,
                    reserve,
                    requests: Number(requests),
                    cadence: Number(cadence),
                  })
                }
              >
                Confirm synthetic instruction
              </button>
            </div>
          )}
          {u.state === "Ready" && (
            <>
              <p>
                Confirmed · Reserve {u.config.reserve} USD · Research every{" "}
                {u.config.cadence} ticks · {u.config.requests} requests maximum.
                Starting seals this workspace for one run.
              </p>
              <button
                className="primary"
                onClick={() => mutate("authorize", { review })}
              >
                Authorize offline session
              </button>
              <button onClick={() => mutate("cancel", { review })}>
                Cancel confirmed instruction
              </button>
            </>
          )}
          {r && <p>{r.instruction.join(" → ")}</p>}
        </>
      )}
      {page !== 9 && ["Unconfigured", "Ready"].includes(u.state) && (
        <button className="link" onClick={() => go(9)}>
          Review synthetic session ↗
        </button>
      )}
      {page === 10 && (
        <p>
          Last service transition · {u.heartbeat || "No session"} ·{" "}
          {u.config
            ? "Reserve " +
              u.config.reserve +
              " USD · " +
              u.config.requests +
              " assessments maximum"
            : "Configure limits in Executive Orders"}
        </p>
      )}
      {page === 10 && (
        <p>
          Local owner · One hour session · One worker · Eight synthetic ticks ·
          Deterministic fixture.1 · External inference disabled · Price
          unavailable
        </p>
      )}
      {r && (
        <>
          {page === 1 && r.analysis.first ? (
            <Facts
              data={{
                provider: r.analysis.provider,
                model: r.analysis.model,
                requests: r.analysis.requests,
                consensus: r.analysis.consensus,
                timeout: r.provider_timeout,
                cost: "Unavailable",
                ...r.analysis.first,
              }}
            />
          ) : page === 5 ? (
            <Facts data={r.display.dividend} />
          ) : page === 4 ? (
            <>
              <Facts data={r.display.capital} />
              <p>
                Strategy costs ·{" "}
                {Object.entries(r.display.sleeves)
                  .map(([k, v]) => k + " " + v)
                  .join(" · ")}
              </p>
            </>
          ) : (
            <Facts data={r.display.summary} />
          )}
          {page === 0 && (
            <p>
              Unified productivity · {r.research.length} research rounds ·{" "}
              {r.analysis.requests || 0} initial assessments ·{" "}
              {r.analysis.consensus || "Unavailable"} · {r.flows.length} cash
              events
            </p>
          )}
          {page === 4 && <p>{r.instruction.join(" → ")}</p>}
          <div className="line">
            <small>
              Independent halt · {r.receipt.slice(0, 12)} · Reconciliation
              required
            </small>
            <button
              className="link"
              onClick={() => inspect({ unified: evidence, digest: u.digest })}
            >
              Session evidence ↗
            </button>
          </div>
        </>
      )}
      {u.quarantine && (
        <p>
          Interrupted session quarantined. No restart. Receipt{" "}
          {u.quarantine.receipt}
        </p>
      )}
      {page === 6 &&
        ["Reconciliation required", "Stop unconfirmed"].includes(u.state) && (
          <button onClick={() => mutate("quarantine", {})}>
            Verify ledger and halt interrupted session
          </button>
        )}
      {page === 6 &&
        catalog.experiments
          .filter((x: Row) => ["failed", "interrupted"].includes(x.state))
          .map((x: Row) => (
            <button
              key={x.id}
              onClick={() => mutate("reconcile", { id: x.id })}
            >
              Verify and quarantine {x.id}
            </button>
          ))}
    </section>
  );
}
