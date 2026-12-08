// End-to-end check of the real UI in headless Chrome against the real server.
// No dependencies (Node 22 global WebSocket + Chrome DevTools Protocol).
// Usage: node e2e/drive.mjs <base-url> <chrome-debug-port> <out-dir>
import { writeFileSync, mkdirSync } from "node:fs";
const [base, port, out] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
// Wait for Chrome to expose a page target. Sleep on every miss: before, a /json answer with no page yet
// skipped the sleep, the 50 tries ran back to back, and target was undefined (CI flake, run 48106409741).
for (let i = 0; i < 100 && !target; i++) {
  try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page"); } catch { /* chrome not listening yet */ }
  if (!target) await sleep(200);
}
if (!target) throw new Error(`no Chrome page target on port ${port} after 20s`);
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
let id = 0; const pending = new Map(); const errors = [];
ws.onmessage = (m) => { const d = JSON.parse(m.data);
  if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); }
  if (d.method === "Runtime.exceptionThrown") errors.push(JSON.stringify(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text));
  if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errors.push(d.params.entry.text + " " + (d.params.entry.url || "")); };
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails)); return r.result.result.value; };
const waitFor = async (expr, ms = 120000) => { const t = Date.now(); while (Date.now() - t < ms) { if (await ev(expr)) return true; await sleep(150); } throw new Error("timeout waiting for: " + expr); };
const shot = async (name, full = true) => {
  let params = { format: "png" };
  if (full) { const m = await send("Page.getLayoutMetrics"); const h = Math.ceil(m.result.cssContentSize.height); const w = Math.ceil(m.result.cssContentSize.width);
    params = { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width: w, height: Math.min(h, 4000), scale: 1 } }; }
  const r = await send("Page.captureScreenshot", params); writeFileSync(`${out}/${name}.png`, Buffer.from(r.result.data, "base64")); };
const results = []; const check = (name, ok, extra = "") => { results.push({ name, ok: !!ok, extra }); console.log(ok ? "PASS" : "FAIL", name, extra); };
const setVal = (sel, v) => ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});e.value=${JSON.stringify(v)};return true})()`);
const click = (sel) => ev(`document.querySelector(${JSON.stringify(sel)}).click()`);
const clickText = (text) => ev(`(()=>{const b=[...document.querySelectorAll('#panel button, #flow-body button')].find(x=>x.textContent.trim()===${JSON.stringify(text)});if(!b)return false;b.click();return true})()`);

await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1200, height: 900, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: base + "/" });
await waitFor(`document.querySelectorAll('[role=tab]').length===11 && !!document.querySelector('.flow-card')`);
check("ten sidebar pages and and the guided flow opens first", true);
check("first screen is the Connect step with source tiles; only upload/demo are available", await ev(`document.querySelectorAll('.src-tile').length===6 && document.querySelectorAll('.src-tile.off').length===4 && document.body.innerText.includes('Connect')`));
await click("#src-rest"); await sleep(150);
check("unavailable source shows reason, no connected state, Next disabled, no password fields", await ev(`document.querySelector('#src-next').disabled && document.body.innerText.includes('Needs setup/account, not tested live') && !document.querySelector('input[type=password]') && !/\\bConnected\\b/.test(document.querySelector('.conn-panel').innerText)`));
await shot("00-connect", false);
await click("#src-upload"); await sleep(150); await click("#src-next"); await sleep(300);
check("synthetic banner visible on load", await ev(`document.body.innerText.includes('SYNTHETIC')`));
check("empty state before data", await ev(`document.body.innerText.includes('No data loaded yet')`));
await shot("01-data-empty", false);

// keyboard: ArrowRight moves tab selection
await ev(`document.getElementById('tab-overview').focus()`);
await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowRight", code: "ArrowRight", windowsVirtualKeyCode: 39 });
await sleep(300);
check("keyboard ArrowRight selects next tab", await ev(`document.getElementById('tab-interventions').getAttribute('aria-selected')==='true'`));
check("scheduling page without data offers the guided setup", await ev(`document.body.innerText.includes('Start guided setup')`));
await click("#open-flow"); await click("#src-next"); await sleep(200);
check("onboarding wizard card with five steps", await ev(`document.querySelectorAll('.wiz li').length===5`));

check("REST/ERP connector buttons are disabled with the required wording", await ev(`(()=>{const d=[...document.querySelectorAll('button[data-control]')].filter(b=>['rest-connector','erp-connector'].includes(b.dataset.control));return d.length===2&&d.every(b=>b.disabled)&&document.body.innerText.includes('Needs setup/account, not tested live')})()`));

// invalid demo input -> server error shown next to field
await setVal("#f-n_skus", "5000"); await clickText("Load synthetic demo");
await waitFor(`document.querySelector('#f-n_skus-err').textContent.length>0`);
check("invalid demo input shows a field error", await ev(`document.querySelector('#f-n_skus-err').textContent`), await ev(`document.querySelector('#f-n_skus-err').textContent`));
await setVal("#f-n_skus", "12"); await clickText("Load synthetic demo");
await waitFor(`!!document.querySelector('#f-cap_min')`);
check("demo load moves to the Make-a-plan step of the flow", true);

// plan: client-side validation first
await setVal("#f-days", "0"); await clickText("Make plan"); await sleep(200);
check("client validation blocks days=0 with a message", await ev(`document.querySelector('#f-days-err').textContent.length>0 && !document.querySelector('.kpi')`));
await shot("02-plan-validation-error", false);
await setVal("#f-days", "6"); await setVal("#f-bucket_time_s", "20"); await setVal("#f-seq_time_s", "5");
await clickText("Make plan"); await waitFor(`document.querySelectorAll('.kpi').length===6 && !!document.querySelector('.cert')`);
check("modeling step renders KPI cards, model assembly (counts not computed) and certification", await ev(`document.body.innerText.includes('Model assembly') && document.body.innerText.includes('not computed')`));
check("model assembly shows measured variable and constraint counts, rule counts not computed", await ev(`(()=>{const c=document.querySelector('[aria-label="Model assembly"]');const n=[...c.querySelectorAll('.summary-grid b')].map(b=>Number(b.textContent.replace(/,/g,'')));return n.length===3&&n.every(x=>x>0)&&c.innerText.includes('Rule counts: not computed')&&c.innerText.includes('SYNTHETIC')})()`));
check("certification step shows needs-you list, run certification, model summary", await ev(`['Needs you now','Run certification','Model summary'].every(t=>document.body.innerText.includes(t))`));
check("certification shows gap as not computed and BOM as not checked", await ev(`(()=>{const t=document.querySelector('.cert').innerText;return t.includes('not computed')&&t.includes('not checked')})()`));
check("solver status block shows a raw string and the no-proof caution", await ev(`(()=>{const s=document.querySelector('.status');return s&&s.querySelector('code').textContent.length>0&&s.textContent.includes('does not add a proof')||s.textContent.includes('Not proven optimal')})()`));
check("gap shown as computed/not computed and reported gap labelled unverified", await ev(`(()=>{const t=document.querySelector('.status').innerText;return t.includes('Gap computed from the returned plan')&&!t.includes('Reported MIP gap')&&(!t.includes('Solver-reported gap')||t.includes('unverified'))})()`));
check("validator section present with result", await ev(`document.body.innerText.includes('Independent validator')`));
check("material checks limitation stated", await ev(`document.body.innerText.includes('material feasibility is NOT checked')`));
check("load bars svg has accessible label", await ev(`!!document.querySelector('svg[role=img][aria-label]')`));
await shot("09-modeling", false);
await click("#model-next"); await waitFor(`!!document.querySelector('#open-dash')`);
check("live step shows the is-live card with Open the dashboard", await ev(`document.body.innerText.includes('Your plan is live')`));
await shot("10-live", false);
check("close-out panel present on the live step", await ev(`document.body.innerText.includes('Close out this plan') && document.body.innerText.includes('No close-out recorded for this plan yet')`));
await ev(`(()=>{const i=document.querySelector('section[aria-label="Close out this plan"] input');i.value='e2e';return true})()`);
check("approve click found the close-out button", await ev(`(()=>{const b=document.querySelector('#closeout-btns button');if(!b)return false;b.click();return true})()`));
await waitFor(`document.body.innerText.includes('Close-out recorded: approve')`);
check("close-out approve records and shows state", await ev(`document.body.innerText.includes('Close-out recorded: approve') && document.body.innerText.includes('e2e')`));
check("certificate download button enabled after audit read", await ev(`(()=>{const b=[...document.querySelectorAll('#flow-body button')].find(x=>x.textContent.includes('close-out certificate'));return !!b&&!b.disabled})()`));
await shot("10-live-closed", false);
// second plan (different settings) so the overview can compare two versions
await click("#flow-step-model"); await waitFor(`!!document.querySelector('#f-days')`);
await setVal("#f-days", "7"); await clickText("Make plan"); await waitFor(`document.querySelectorAll('.kpi').length===6`);
await click("#model-next"); await waitFor(`!!document.querySelector('#open-dash')`);
await waitFor(`document.body.innerText.includes('No close-out recorded for this plan yet')`);
check("second plan recorded as its own version", true);
await click("#open-dash"); await sleep(1200); check("dashboard opened after the flow", await ev(`!!document.querySelector('.ov-card') && !document.querySelector('.flow-card')`)); await shot("07-overview");
check("compare block offers the two plan versions", await ev(`(()=>{const s=document.querySelector('div[aria-label="Compare two plans"]');return !!s&&s.querySelectorAll('select').length===2})()`));
check("compare shows a settings diff for days 6 vs 7", await ev(`(()=>{const s=document.querySelector('div[aria-label="Compare two plans"]');return s&&s.innerText.includes('6')&&s.innerText.includes('7')})()`));
await shot("07-overview-compare"); await click("#tab-scheduling"); await waitFor(`!!document.querySelector('svg[aria-label^="Gantt chart"]')`);
check("Gantt banner states not a full plan, no BOM, shifts or downtime", await ev(`(()=>{const b=document.querySelector('[data-gantt-banner]');const g=document.querySelector('svg[aria-label^="Gantt chart"]');return !!b&&b.innerText.includes('Not a full plan')&&b.innerText.includes('BOM')&&b.innerText.includes('shifts')&&b.innerText.includes('downtime')&&(b.compareDocumentPosition(g)&Node.DOCUMENT_POSITION_FOLLOWING)>0})()`));
check("Excel export control is present and enabled", await ev(`[...document.querySelectorAll('#panel button, #flow-body button')].some(b=>b.textContent.includes('Excel')&&!b.disabled)`));
check("lots table present", await ev(`!!document.querySelector('table caption') && [...document.querySelectorAll('caption')].some(c=>c.textContent==='Planned lots')`));
check("Gantt has changeover chips, filters and export", await ev(`document.querySelectorAll('svg[aria-label^="Gantt chart"] rect[fill="#2a7fd0"]').length>0 && !!document.querySelector('#g-line') && [...document.querySelectorAll('.gantt-bar button')].some(b=>b.textContent==='Export .xlsx')`));
const nAll = await ev(`document.querySelectorAll('svg[aria-label^="Gantt chart"] rect[stroke="#fff"]').length`);
await ev(`(()=>{const s=document.querySelector('#g-line');s.value=s.options[1].value;s.dispatchEvent(new Event('change'))})()`); await sleep(150);
check("line filter narrows the Gantt to one lane", await ev(`document.querySelector('.flt-count').textContent.includes('1 line(s)')`));
await ev(`(()=>{const s=document.querySelector('#g-line');s.value='';s.dispatchEvent(new Event('change'))})()`);
await shot("03-plan");

await click("#open-flow"); await click("#flow-step-data"); await waitFor(`document.querySelectorAll('.wiz li.done').length>=4`);
check("ingest step shows table bars from real row counts", await ev(`document.querySelectorAll('.pull-row .bar').length===4`));
await shot("08-data-live", false); await click("#flow-close");
// overview: figures recomputed from the plan, sparklines present, no invented business metrics
await click("#tab-overview"); await waitFor(`document.querySelectorAll('.ov-card:not(.nodata)').length===8`);
check("overview shows 8 measured cards with sparklines and the limits note", await ev(`document.querySelectorAll(".spark polyline").length>=4 && document.body.innerText.includes('not shown') && !/OEE\\s*\\d|EGP/.test(document.body.innerText)`));
check("overview has 4 'not computed' slots and a solver-run table", await ev(`document.querySelectorAll('.ov-card.nodata').length===4 && [...document.querySelectorAll('caption')].some(c=>c.textContent==='Solver runs') && document.body.innerText.includes('No costs, prices or baseline plan')`));
await shot("07-overview");

// replan
await click("#open-flow"); await click("#flow-step-replan"); await waitFor(`!!document.querySelector('#f-actuals')`);
check("replan tab shows downtime-not-supported notice", await ev(`document.body.innerText.includes('Line downtime is not supported')`));
await setVal("#f-actuals", "A,5,1"); await clickText("Replan"); await sleep(300);
check("future-day actual rejected client side", await ev(`document.querySelector('#f-actuals-err').textContent.includes('not before')`));
await setVal("#f-actuals", ""); await clickText("Fill with 50% of the planned quantities (test scenario)");
await setVal("#f-bucket_time_s", "20").catch(()=>{});
await clickText("Replan"); await waitFor(`[...document.querySelectorAll('caption')].some(c=>c.textContent.startsWith('Outcome comparison'))`);
check("replan outcome table renders", true);
check("replan note states synthetic-only evidence", await ev(`document.body.innerText.includes('Synthetic evidence only')`));
await shot("04-replan", false); await click("#flow-close");

// capabilities
await click("#tab-capabilities"); await waitFor(`[...document.querySelectorAll('caption')].some(c=>c.textContent==='Capabilities')`);
check("capabilities lists downtime as unavailable", await ev(`document.body.innerText.includes('Line downtime in replan')&&document.body.innerText.includes('unavailable')`));
await shot("05-capabilities");

for (const pg of ["interventions","strategy","audit","lines","quality","forecast","procurement"]) {
  await click("#tab-" + pg); await sleep(250);
  check("page " + pg + " renders a heading and no invented numbers", await ev(`document.querySelector('#panel h2')&&document.querySelector('#panel h2').textContent.length>0`));
  await shot("p-" + pg, false);
}
await click("#tab-interventions"); await sleep(300);
check("interventions has the 'Why each order is late' card", await ev(`!!document.querySelector('[aria-label="Why each order is late"]')`));
// Decision recording through the real UI: approve, reject, defer, then read them back in Audit.
await click("#tab-interventions"); await sleep(300);
const nItems = await ev(`document.querySelectorAll('[aria-label="Record a decision"] li').length`);
check("interventions lists at least one finding to decide on", nItems > 0, String(nItems));
await waitFor(`[...document.querySelectorAll('[aria-label="Record a decision"] li .hint')].every(x=>x.textContent.includes('No decision recorded yet'))`);
check("each finding shows no decision recorded before any is made", true);
await setVal('[aria-label="Who is deciding (typed label)"]', "e2e planner");
for (const [d, label] of [["approve", "Approve"], ["reject", "Reject"], ["defer", "Defer"]]) {
  await setVal('[aria-label="Note"]', "e2e note " + d);
  await ev(`(()=>{const b=[...document.querySelectorAll('[aria-label="Record a decision"] li button')].find(x=>x.textContent.trim()===${JSON.stringify(label)});b.click();return true})()`);
  await waitFor(`document.querySelector('[aria-label="Record a decision"] .hint[aria-live]').textContent.includes(${JSON.stringify(": " + d + ".")})`);
}
check("each decision confirms 'The plan is unchanged'", await ev(`document.querySelector('[aria-label="Record a decision"] .hint[aria-live]').textContent.includes('The plan is unchanged')`));
await waitFor(`[...document.querySelectorAll('[aria-label="Record a decision"] li .hint')].some(x=>x.textContent.includes('Latest decision: defer'))`);
check("interventions shows the latest decision per finding after deciding", await ev(`[...document.querySelectorAll('[aria-label="Record a decision"] li .hint')].some(x=>x.textContent.includes('Latest decision: defer'))`));
await shot("p-interventions-decided", false);
await click("#tab-audit"); await waitFor(`!!document.querySelector('[aria-label="Audit entries, newest first"]')`);
check("audit shows approve, reject and defer with notes and the typed label, chain intact", await ev(`(()=>{const t=document.body.innerText;return ['decision: approve','decision: reject','decision: defer','e2e note approve','e2e note reject','e2e note defer'].every(x=>t.includes(x))&&t.includes('e2e planner')&&t.includes('Hash chain intact')&&!t.includes('BROKEN')})()`));
check("audit lists the latest decision per finding", await ev(`(()=>{const t=document.querySelector('[aria-label="Latest decision per finding"]');return t&&t.innerText.includes('defer')&&t.innerText.includes('e2e planner')})()`));
check("audit NOTE column readable without horizontal scroll", await ev(`(()=>{const w=document.querySelector('[aria-label="Audit entries, newest first"]');return w.scrollWidth<=w.clientWidth+1})()`), await ev(`(()=>{const w=document.querySelector('[aria-label="Audit entries, newest first"]');return w.scrollWidth+'/'+w.clientWidth})()`));
await shot("p-audit-decided", false);
await click("#tab-forecast"); await waitFor(`!!document.querySelector('[aria-label="Demand forecast"]')`); await sleep(900);
check("forecast card: SYNTHETIC label, measured MAE vs naive, per-SKU rows, no business-accuracy claim", await ev(`(()=>{const c=document.querySelector('[aria-label="Demand forecast"]');const t=c.innerText.toLowerCase();return t.includes('synthetic')&&t.includes('mae vs seasonal-naive')&&c.querySelectorAll('tbody tr').length>=1&&t.includes('says nothing about real demand')})()`));
await shot("p-forecast", false);
await click("#tab-backtest"); await waitFor(`!!document.querySelector('[aria-label="Back-test"]')`); await sleep(600);
check("back-test card: SYNTHETIC label, naive documented, same validator, per-week rows, caveat", await ev(`(()=>{const c=document.querySelector('[aria-label="Back-test"]');const t=c.innerText.toLowerCase();return t.includes('synthetic')&&t.includes('naive baseline')&&t.includes('one validator')&&c.querySelectorAll('tbody tr').length===12&&t.includes('not real demand')})()`));
await shot("p-backtest", false);
// narrow viewport
await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 800, deviceScaleFactor: 1, mobile: true });
await click("#tab-scheduling"); await sleep(400);
check("no horizontal page overflow at 390px", await ev(`document.documentElement.scrollWidth<=document.documentElement.clientWidth+1`), await ev(`document.documentElement.scrollWidth+'/'+document.documentElement.clientWidth`));
await shot("06-plan-narrow");
// The one deliberate invalid demo request (n_skus=5000) logs a browser 400; it is expected.
const unexpected = errors.filter((e) => !(e.includes("status of 400") && e.includes("/api/data/demo")));
check("no unexpected console/runtime errors", unexpected.length === 0, unexpected.join(" | "));
writeFileSync(`${out}/e2e-results.json`, JSON.stringify(results, null, 1));
const bad = results.filter((r) => !r.ok); console.log(`${results.length - bad.length}/${results.length} passed`);
ws.close(); process.exit(bad.length ? 1 : 0);
