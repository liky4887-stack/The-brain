import test from "node:test"; import assert from "node:assert/strict";
import { request, api } from "../js/api.js";

const resp = (status, body, ct = "application/json") => ({ ok: status < 400, status, headers: { get: () => ct }, json: async () => body, text: async () => String(body) });

test("success returns data", async () => {
  const r = await request("GET", "/x", undefined, async () => resp(200, { a: 1 }));
  assert.deepEqual(r, { ok: true, status: 200, data: { a: 1 } });
});
test("API error keeps kind, message and field errors", async () => {
  const r = await request("POST", "/x", {}, async () => resp(400, { error: { kind: "invalid_input", message: "Input rejected", fields: { days: "required" } } }));
  assert.equal(r.ok, false); assert.equal(r.error.kind, "invalid_input"); assert.equal(r.error.fields.days, "required");
});
test("non-JSON error body still yields a readable error", async () => {
  const r = await request("GET", "/x", undefined, async () => resp(502, "bad gateway", "text/plain"));
  assert.equal(r.ok, false); assert.match(r.error.message, /502/);
});
test("network failure is an error value, not an exception", async () => {
  const r = await request("GET", "/x", undefined, async () => { throw new TypeError("fetch failed"); });
  assert.equal(r.ok, false); assert.equal(r.error.kind, "network"); assert.match(r.error.message, /Cannot reach/);
});
test("timeout is reported as timeout", async () => {
  const r = await request("GET", "/x", undefined, (u, o) => new Promise((_, rej) => o.signal.addEventListener("abort", () => rej(Object.assign(new Error("a"), { name: "AbortError" })))), 20);
  assert.equal(r.error.kind, "timeout");
});
test("api wrapper hits the documented endpoints", async () => {
  const seen = [];
  const a = api(async (p, o) => { seen.push(`${o.method} ${p}`); return resp(200, {}); });
  await a.plan({}); await a.replan({}); await a.loadDemo({}); await a.getPlan();
  assert.deepEqual(seen, ["POST /api/plan", "POST /api/replan", "POST /api/data/demo", "GET /api/plan"]);
});
test("decide posts the typed decision to /api/decisions; audit reads /api/audit", async () => {
  const seen = [];
  const f = async (u, o) => { seen.push([o.method, u, o.body]); return resp(200, { seq: 1 }); };
  const a = api(f);
  await a.decide({ finding: "x", decision: "defer", note: "", actor: "me" });
  await a.audit();
  assert.deepEqual(seen.map((s) => [s[0], s[1]]), [["POST", "/api/decisions"], ["GET", "/api/audit"]]);
  assert.deepEqual(JSON.parse(seen[0][2]), { finding: "x", decision: "defer", note: "", actor: "me" });
});
