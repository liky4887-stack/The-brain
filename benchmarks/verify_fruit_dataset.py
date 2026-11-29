"""Verify the Pineros et al. (Data in Brief 2021, PMC7875836) lot-sizing data
against its article description. Reads Dataset_G1..G4.xlsx (Mendeley
10.17632/j2x3gbskfw.1, CC BY 4.0). Read-only checks, no model."""
import json, os, sys, itertools
import openpyxl

DATA = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = sys.argv[2] if len(sys.argv) > 2 else "verify_fruit_result.json"

TAB3 = {  # article Table 3 (G1 instance number -> (J, M, T)), parsed from the PMC page
 "J": [3,3,3,3,3,4,5,5,5,5,5,5,6,10,10,10,10,15,15,15,20,20,20],
 "M": [2,2,2,2,2,2,2,2,2,2,2,2,2,2,4,4,4,6,6,6,6,6,6],
 "T": [2,2,2,2,2,4,4,4,4,4,4,5,4,4,4,4,4,4,4,4,6,6,6]}

def parse(ws):
    rows = [[c for c in r if c is not None] for r in ws.iter_rows(values_only=True)]
    rows = [r for r in rows if r]
    g = {r[0]: r[1] for r in rows if len(r) == 2 and isinstance(r[0], str)}
    J, M, T = int(g["|J|"]), int(g["|M|"]), int(g["|T|"])
    i = next(k for k, r in enumerate(rows) if r and r[0] == "p_j")
    items = [r for r in rows[i+1:i+1+J]]
    k = next(k for k, r in enumerate(rows) if r and r[0] == "s_m")
    s_m = [r[1] for r in rows[k+1:k+1+M]]
    k = next(k for k, r in enumerate(rows) if r and r[0] == "Q^I_mt")
    mt = rows[k+2:k+2+M]
    k = next(k for k, r in enumerate(rows) if r and r[0] == "d_jt")
    d = rows[k+2:k+2+J]
    k = next(k for k, r in enumerate(rows) if r and r[0] == "b^I_ij")
    mat = rows[k+2:k+2+J]
    return dict(J=J, M=M, T=T, params=g, items=items, s=s_m, mt=mt, d=d, mat=mat)

def main():
    inst = {}
    for gi in (1, 2, 3, 4):
        wb = openpyxl.load_workbook(os.path.join(DATA, f"Dataset_G{gi}.xlsx"), data_only=True)
        for n in range(1, 24):
            inst[(gi, n)] = parse(wb[f"G{gi}-{n}"])
    out = {"instances": len(inst), "findings": []}
    def bad(msg): out["findings"].append(msg)
    for (gi, n), x in inst.items():
        J, M, T = x["J"], x["M"], x["T"]
        if (J, M, T) != (TAB3["J"][n-1], TAB3["M"][n-1], TAB3["T"][n-1]):
            bad(f"G{gi}-{n}: |J|,|M|,|T|={J},{M},{T} differs from article Table 3")
        if len(x["items"]) != J or len(x["s"]) != M or len(x["mt"]) != M or len(x["d"]) != J or len(x["mat"]) != J:
            bad(f"G{gi}-{n}: block row counts do not match |J|,|M|"); continue
        for r in x["d"]:
            if len(r) != T + 1 or any(v < 0 for v in r[1:]): bad(f"G{gi}-{n}: demand row shape or sign")
        for r in x["mat"]:
            if len(r) != 1 + 3 * J: bad(f"G{gi}-{n}: changeover row length"); break
        bI = [r[1:1+J] for r in x["mat"]]; bII = [r[1+J:1+2*J] for r in x["mat"]]; c = [r[1+2*J:] for r in x["mat"]]
        for name, B in (("b^I", bI), ("b^II", bII), ("c", c)):
            if any(B[i][i] != 0 for i in range(J)): bad(f"G{gi}-{n}: {name} diagonal not zero")
            for i, j, k in itertools.permutations(range(J), 3):
                if B[i][j] > B[i][k] + B[k][j] + 1e-9:
                    bad(f"G{gi}-{n}: {name} triangle inequality fails at ({i+1},{j+1},{k+1})"); break
        if x["params"].get("tc_I ", x["params"].get("tc_I")) is None: bad(f"G{gi}-{n}: tc_I missing")
    # group relations (article Table 8)
    for n in range(1, 24):
        g1, g2, g3, g4 = (inst[(g, n)] for g in (1, 2, 3, 4))
        if g1["d"] != g2["d"] or g1["mat"] != g2["mat"]: bad(f"G2-{n}: demand or changeover differs from G1")
        capdiff = 0
        for m in range(g1["M"]):
            c1 = g1["mt"][m][-g1["T"]:]; c2 = g2["mt"][m][-g2["T"]:]
            for a, b in zip(c1, c2):
                capdiff = max(capdiff, abs(0.9 * a - b))
        if capdiff > 1.0: bad(f"G2-{n}: capacity is not 0.9 x G1 (max abs diff {capdiff:.3g} minutes)")
        if g3["mt"] != g1["mt"] or g3["d"] != g1["d"]: bad(f"G3-{n}: capacity or demand differs from G1")
        cmax = max(max(r[1+2*g3["J"]:]) for r in g3["mat"])
        for it in g3["items"]:
            hp, hm = it[-2], it[-1]
            # article Table 8: h-_j = 20 h+_j + Max[c_ij] (rounding of the published values allowed)
            if abs(hm - (20 * hp + cmax)) > 0.5:
                bad(f"G3-{n}: h- {hm} differs from 20*h+ + max c = {20*hp+cmax:.4g}")
        for it, it1 in zip(g3["items"], g1["items"]):
            if not (0.5 - 1e-9 <= it[-2] <= 2 + 1e-9): bad(f"G3-{n}: h+ outside U[0.5,2]")
    out["n_findings"] = len(out["findings"])
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps({"instances": out["instances"], "n_findings": out["n_findings"], "first": out["findings"][:15]}, indent=1))

if __name__ == "__main__":
    main()
