"""RD-SLICE-1 W1 ROP test. Frozen criteria (owner 2026-12-07): Feb 2026 daily per component; engine ROP vs fixed rule
(reorder when stock below mean daily Jan use x lead time + 1 day cover); lead time 1 day. CONFIRM: engine shortfall rate not
higher than fixed AND overstock lower. KILL: engine shortfall higher by >10 percentage points. Else UNDECIDED.
PRE-RUN AMENDMENT 1 (2026-12-07 01:22 EET, written before this script was ever run): the spec leaves order size, 'safe' status and
the engine ROP formula open. Defined here, identical for both policies except the trigger level:
  trigger level: engine = Jan-trained forecast mean mu + Z95*sigma (forecast() rolling one-step on actual use; = ROP mu*L + safety stock,
  L=1 day); fixed = 2 x mean daily Jan use. Reorder when end-of-day on-hand < trigger level; order-up-to = level + 7 x mean daily Jan use;
  arrives next day. Plan 'safe' on a day = start-of-day on-hand >= trigger level. Shortfall = end-of-day on-hand <= 0 on a 'safe' day;
  rate = shortfall component-days / all component-days. Overstock = sum over component-days of max(0, end on-hand - trigger level).
  Actual use = Components/Real Quantity x Components/Unit from MO Original, per component and Start date, converted to base units (kg, L, pcs) the same way as stock. Clean rounds to 2 decimals and treats Pack = 100 pcs; the parser is validated against Clean (share equal within rounding, reported).
  Opening on-hand = Feb stock snapshot (Original), unit strings parsed to base units; checked against Clean quantities (reported).
  Engine trains only on MO Jan 2026 (tag: forecast of component use, not INFERRED from SO x BOM).
python rd1_rop.py OUT.json"""
import io, json, os, re, sys, zipfile, hashlib, urllib.request, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
from brain_core.forecast import forecast  # noqa: E402
UA = {"User-Agent": "curl/8.5.0"}
LOG = []
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180).read()
m = json.loads(get("https://zenodo.org/api/records/22263092"))
url = m["files"][0]["links"]["self"]; raw = get(url); md5 = hashlib.md5(raw).hexdigest()
z = zipfile.ZipFile(io.BytesIO(raw))
def rd(sfx): return pd.read_excel(io.BytesIO(z.read([n for n in z.namelist() if n.endswith(sfx)][0])))
def parse(q, u):
    u = str(u).strip(); mm = re.search(r"\(([\d.]+)\s*([A-Za-z]+)\)", u)
    if mm:
        n = float(mm.group(1)); inner = mm.group(2).lower()
        if inner in ("gr", "g"): return q * n / 1000.0, "kg"
        if inner == "kg": return q * n, "kg"
        if inner == "ml": return q * n / 1000.0, "L"
        if inner == "l": return q * n, "L"
        if inner == "pcs": return q * n, "pcs"
    b = u.lower()
    if b == "kg": return q, "kg"
    if b == "gr": return q / 1000.0, "kg"
    if b == "l": return q, "L"
    if b == "ml": return q / 1000.0, "L"
    if b in ("pcs", "units"): return q, "pcs"
    return q * 100.0, "pcs"  # bare Pack: Clean treats 1 Pack = 100 pcs

mo = rd("Manufacturing Order (Original).xlsx"); st = rd("Stock Awal Februari 2026 (Original).xlsx"); stc = rd("Stock Awal Februari 2026 (Clean).xlsx")
hdr = ["Company", "Reference", "Start", "State", "Number of Unbuilds", "Product", "Bill of Material", "Quantity To Produce", "Quantity Produced", "Unit"]
mo[hdr] = mo[hdr].ffill(); LOG.append("MO Original: forward-filled header fields on continuation rows")
mo = mo[mo["Components/Product"].notna()]; mo["day"] = pd.to_datetime(mo["Start"]).dt.normalize()
pq_mo = mo.apply(lambda r: parse(float(r["Components/Real Quantity"]), r["Components/Unit"]), axis=1)
mo["use_base"] = [x[0] for x in pq_mo]; mo["unit_base"] = [x[1] for x in pq_mo]
use = mo.groupby(["Components/Product", "day"])["use_base"].sum().unstack(0).reindex(pd.date_range("2026-01-01", "2026-02-28")).fillna(0.0)
jan = use.loc["2026-01-01":"2026-01-31"]; feb = use.loc["2026-02-01":"2026-02-28"]
LOG.append(f"MO Original: component-days from {use.index[0].date()} to {use.index[-1].date()}; MO Start range in file extends to 2026-03-31 (test window uses Feb only)")
st = st.rename(columns={"Products": "Product"})
pq = st.apply(lambda r: parse(float(r["Quantity On Hand"]), r["Unit"]), axis=1)
st["qty_base"] = [x[0] for x in pq]; st["unit_base"] = [x[1] for x in pq]
cl = stc.set_index("Product")["Quantity On Hand"]
match = np.mean([np.isclose(r.qty_base, cl.get(r.Product, np.nan), rtol=1e-2, atol=0.011) for r in st.itertuples()])
LOG.append(f"stock unit parsing: {len(st)} rows, {st['Unit'].nunique()} distinct unit strings; share of parsed quantities equal to Clean Quantity On Hand within Clean 2-decimal rounding = {match:.3f}")
stock = st.set_index("Product")["qty_base"].to_dict()
comps = [c for c in use.columns if jan[c].sum() > 0 and c in stock]
LOG.append(f"components with Jan use and a stock row: {len(comps)} of {int((jan.sum() > 0).sum())} with Jan use; Feb-use-only components excluded: {int(((feb.sum() > 0) & (jan.sum() == 0)).sum())}")
def sim(c, policy):
    mean = jan[c].mean(); hist = list(jan[c].values); oh = float(stock[c]); pending = 0.0; sf = days = 0; over = 0.0
    for d in feb.index:
        if policy == "engine":
            f = forecast(hist, 7); level = f.mean + f.safety_stock
        else: level = 2 * mean
        oh += pending; pending = 0.0
        safe = oh >= level; y = float(feb.loc[d, c]); oh = max(0.0, oh - y)
        days += 1
        if safe and oh <= 0: sf += 1
        over += max(0.0, oh - level)
        if oh < level: pending = level + 7 * mean - oh
        hist.append(y)
    return sf, days, over
res = {"engine": [0, 0, 0.0], "fixed": [0, 0, 0.0]}; per = []
for c in comps:
    row = {"component": str(c)}
    for p in ("engine", "fixed"):
        sf, dy, ov = sim(c, p); res[p][0] += sf; res[p][1] += dy; res[p][2] += ov; row[p] = {"shortfall_days": sf, "overstock": ov}
    per.append(row)
rate = {p: res[p][0] / res[p][1] if res[p][1] else None for p in res}
v = "INSUFFICIENT"
if rate["engine"] is not None:
    if rate["engine"] - rate["fixed"] > 0.10: v = "KILL"
    elif rate["engine"] <= rate["fixed"] and res["engine"][2] < res["fixed"][2]: v = "CONFIRM"
    else: v = "UNDECIDED"
out = {"verdict": v, "n_components": len(comps), "component_days": res["engine"][1], "shortfall_rate": rate,
       "shortfall_days": {p: res[p][0] for p in res}, "overstock_units_total": {p: res[p][2] for p in res},
       "stock_unit_parse_match_with_clean": float(match), "preprocessing_log": LOG, "zip_md5": md5, "per_component": per,
       "not_tested": ["order size optimisation", "lead-time variability", "multi-supplier", "BOM change over time", "any whole-system claim"]}
json.dump(out, open(sys.argv[1], "w"), indent=1, default=str)
print(json.dumps({k: out[k] for k in out if k != "per_component"}, default=str)[:2500])
