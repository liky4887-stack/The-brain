// API layer: one function per backend endpoint (see /api/capabilities).
// Never throws: always resolves to {ok, data} or {ok:false, error:{kind,message,fields}}.
export async function request(method, path, body, fetchImpl = globalThis.fetch, timeoutMs = 600000) {
  const ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
  try {
    const res = await fetchImpl(path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: ctrl ? ctrl.signal : undefined,
    });
    const ct = (res.headers && res.headers.get && res.headers.get("Content-Type")) || "";
    const data = ct.includes("json") ? await res.json() : await res.text();
    if (!res.ok) {
      const e = data && data.error ? data.error : { kind: "http", message: `HTTP ${res.status}`, fields: {} };
      return { ok: false, status: res.status, error: { fields: {}, ...e } };
    }
    return { ok: true, status: res.status, data };
  } catch (err) {
    const aborted = err && err.name === "AbortError";
    return {
      ok: false, status: 0,
      error: { kind: aborted ? "timeout" : "network",
               message: aborted ? "The request took too long and was cancelled."
                                : "Cannot reach the local server. Is it running?",
               fields: {} },
    };
  } finally { if (timer) clearTimeout(timer); }
}
export const api = (f = globalThis.fetch) => ({
  capabilities: () => request("GET", "/api/capabilities", undefined, f),
  session: () => request("GET", "/api/session", undefined, f),
  factory: () => request("GET", "/api/factory", undefined, f),
  loadDemo: (b) => request("POST", "/api/data/demo", b, f),
  loadCsv: (files) => request("POST", "/api/data/csv", { files }, f),
  loadJson: (tables) => request("POST", "/api/data/json", { tables }, f),
  plan: (b) => request("POST", "/api/plan", b, f),
  getPlan: () => request("GET", "/api/plan", undefined, f),
  replan: (b) => request("POST", "/api/replan", b, f),
  csvSchema: () => request("GET", "/api/csv-schema", undefined, f),
  backtest: () => request("GET", "/api/backtest", undefined, f),
  forecast: () => request("GET", "/api/forecast", undefined, f),
  planTimeline: () => request("GET", "/api/plan-timeline", undefined, f),
  planXlsx: async () => {
    try {
      const res = await f("/api/plan.xlsx");
      if (!res.ok) { const e = await res.json().catch(() => ({})); return { ok: false, status: res.status, error: { fields: {}, ...(e.error || { kind: "http", message: `HTTP ${res.status}` }) } }; }
      return { ok: true, status: res.status, data: await res.blob() };
    } catch { return { ok: false, status: 0, error: { kind: "network", message: "Cannot reach the local server. Is it running?", fields: {} } }; }
  },
  decide: (b) => request("POST", "/api/decisions", b, f),
  audit: () => request("GET", "/api/audit", undefined, f),
  explainLate: () => request("GET", "/api/explain/late", undefined, f),
  planLinesCsv: () => request("GET", "/api/plan-lines.csv", undefined, f),
});
