import test from "node:test";
import assert from "node:assert/strict";
import {
  pages,
  periods,
  number,
  signed,
  tone,
  stopLabel,
  details,
} from "./format.mjs";
test("page inventory and calendar ranges", () => {
  assert.equal(new Set(pages).size, 11);
  assert.equal(periods.length, 10);
});
test("missing observations stay missing", () => {
  assert.equal(number(null), null);
  assert.equal(number("3/8"), 0.375);
  assert.equal(signed(null), "Unavailable");
  assert.equal(tone("0.00"), "");
});
test("receipt required, offline means unconfirmed", () => {
  assert.equal(stopLabel({ requested: 1, state: "running" }), "Stop requested");
  assert.equal(
    stopLabel({ requested: 1, state: "halted" }),
    "Stop unconfirmed",
  );
  assert.equal(stopLabel({ receipt: "x", state: "halted" }), "Stopped");
  assert.equal(stopLabel({}, true), "Stop unconfirmed");
});
test("only linked authorizations shown", () => {
  const r = details(
    { order_id: "b" },
    {
      Orders: [{ id: "b", permit: "c" }],
      Risk: [{ permit: "c" }, { permit: "d" }],
    },
  );
  assert.equal(r.risk.length, 1);
  assert.equal(r.risk[0].permit, "c");
});
import { resolveDataset } from "./format.mjs";
const recordings = ["portfolio", "agents", "market-data"].map((id) => ({
  id,
  state: "recorded",
  digest: "verified",
}));
test("no selection defaults to AI Agents regardless of archive order", () => {
  assert.equal(resolveDataset(recordings, "").id, "agents");
  assert.equal(resolveDataset([], "agents"), undefined);
});
test("valid saved choices including completed runs are restored", () => {
  assert.equal(resolveDataset(recordings, "market-data").id, "market-data");
  const completed = { id: "done", state: "completed", digest: "bound" };
  assert.equal(resolveDataset([...recordings, completed], "done"), completed);
});
test("missing and failed selections recover without resuming work", () => {
  for (const state of ["failed", "interrupted", "canceled"]) {
    const list = [...recordings, { id: "old", state }];
    assert.equal(resolveDataset(list, "old").id, "agents");
    assert.equal(resolveDataset(list, "unknown").id, "agents");
  }
});
test("an explicitly selected active run stays identifiable", () => {
  const active = { id: "active", state: "running" };
  assert.equal(resolveDataset([active, ...recordings], "active"), active);
  assert.equal(resolveDataset([active, ...recordings], "").id, "agents");
});

import { intervention } from "./format.mjs";
test("lost acknowledgement dominates prior state", () => {
  assert.equal(intervention("Emergency stopped", "", true), "Stop unconfirmed");
  assert.equal(intervention("Running", "failed", false), "Stop unconfirmed");
  assert.equal(
    intervention("Emergency stop requested", "", false),
    "Stop requested",
  );
  assert.equal(intervention("Emergency stopped", "", false), "Stopped");
});
