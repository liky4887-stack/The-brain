// Pure geometry and tone rules of the 3D line map (no DOM needed).
import test from "node:test";
import assert from "node:assert/strict";
import { lineTone, isoLayout } from "../js/views/parts.js";

test("tone: red when a day reaches 95 %, amber from 70 % average, else green", () => {
  assert.equal(lineTone({ avgPct: 40, peakPct: 94.9 }), "ok");
  assert.equal(lineTone({ avgPct: 70, peakPct: 80 }), "warn");
  assert.equal(lineTone({ avgPct: 40, peakPct: 95 }), "bad");
  assert.equal(lineTone({ avgPct: 99, peakPct: 99 }), "bad");
});

test("isometric layout: bounds grow with the number of lines and stay finite", () => {
  const a = isoLayout(1), b = isoLayout(6);
  for (const v of [a.minX, a.maxX, a.minY, a.maxY, b.minX, b.maxX, b.minY, b.maxY]) assert.ok(Number.isFinite(v));
  assert.ok(b.maxY - b.minY > a.maxY - a.minY);
  assert.ok(b.maxX - b.minX > a.maxX - a.minX);
  // projection is linear: moving along x by w moves the screen by w * 0.866 horizontally
  const [x0] = a.P(0, 0, 0), [x1] = a.P(a.w, 0, 0);
  assert.ok(Math.abs((x1 - x0) - a.w * 0.866) < 1e-9);
});
