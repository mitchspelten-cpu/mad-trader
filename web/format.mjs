export const pages = [
  "Mission Control",
  "AI Agents",
  "Trading Floor",
  "Portfolio",
  "Capital Management",
  "Dividend Center",
  "Risk Center",
  "Learning Lab",
  "Ask MAD",
  "Executive Orders",
  "Settings",
];
export const periods = [
  "Today",
  "Yesterday",
  "Last 7 days",
  "Current calendar week",
  "Last 30 days",
  "Current calendar month",
  "Current calendar year",
  "Last 12 months",
  "All time",
  "Custom",
];
export function number(x) {
  if (x == null) return null;
  const [a, b = 1] = String(x).split("/").map(Number);
  return a / b;
}
export function signed(x) {
  return x == null
    ? "Unavailable"
    : (!String(x).startsWith("+") && Number(x) > 0 ? "+" : "") + x;
}
export function tone(x) {
  return x == null || Number(x) === 0
    ? ""
    : String(x).startsWith("-")
      ? "loss"
      : "gain";
}
export function stopLabel(row, failed) {
  if (failed) return "Stop unconfirmed";
  if (row?.state === "halted" && row.receipt) return "Stopped";
  if (row?.requested)
    return row.state === "running" ? "Stop requested" : "Stop unconfirmed";
  return "Emergency stop";
}
export function details(row, g) {
  const legs = row.legs || [row];
  const orders = (g.Orders || []).filter((o) =>
    legs.some(
      (l) =>
        l.order_id === o.id ||
        l.id === o.id ||
        (l.decision_id === o.proposal?.proposal_id && l.decision_id),
    ),
  );
  const risk = (g.Risk || []).filter(
    (r) =>
      orders.some((o) => o.permit && o.permit === r.permit) ||
      (r.proposal?.proposal_id === row.decision_id && row.decision_id),
  );
  const recommendations = (g.Decisions || []).filter((d) =>
    risk.some((r) => r.proposal?.proposal_id === d.decision_id),
  );
  const evidence = (g.Debate || [])
    .filter((d) =>
      recommendations.some(
        (r) => d.round.final[r.agent]?.decision_id === r.decision_id,
      ),
    )
    .map((d) => d.first.evidence);
  return {
    record: row,
    ...(orders.length || risk.length
      ? { orders, risk, recommendations, evidence }
      : {}),
  };
}
/** Never let a stale preference hide all recorded data or start work. */
export function resolveDataset(runs, selected) {
  const prior = runs.find(
    (r) => r.id === selected && (r.digest || r.state === "running"),
  );
  const archived = runs.filter((r) => r.state === "recorded" && r.digest);
  return prior ?? archived.find((r) => r.id === "agents") ?? archived[0];
}

export function intervention(state, pending, disconnected) {
  if (disconnected || pending === "failed" || state === "Stop unconfirmed")
    return "Stop unconfirmed";
  if (pending === "sending" || state === "Emergency stop requested")
    return "Stop requested";
  if (state === "Emergency stopped") return "Stopped";
  return "Emergency stop";
}
