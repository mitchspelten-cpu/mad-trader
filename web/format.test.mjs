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
