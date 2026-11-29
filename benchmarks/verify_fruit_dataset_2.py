"""Second read-only pass over the fruit-beverage data (Pineros et al. 2021,
Mendeley 10.17632/j2x3gbskfw.1, CC BY 4.0) against the article text
(PMC7875836). Every check says what the article states, what the files
show, and whether the source explains a difference. No model is built.

python benchmarks/verify_fruit_dataset_2.py DATA_DIR OUT.json"""
import itertools, json, math, os, statistics, sys
import openpyxl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0]] + sys.argv[1:]
DATA = sys.argv[1]; OUT = sys.argv[2]
import verify_fruit_dataset as v1  # noqa: E402

def decimals(x):
    s = repr(float(x))
    return len(s.split(".")[1]) if "." in s and not s.endswith(".0") else 0

def load():
    inst = {}
    for g in (1, 2, 3, 4):
        wb = openpyxl.load_workbook(os.path.join(DATA, f"Dataset_G{g}.xlsx"), data_only=True)
        for n in range(1, 24):
            x = v1.parse(wb[f"G{g}-{n}"])
            J = x["J"]
            x["bI"] = [r[1:1+J] for r in x["mat"]]
            x["bII"] = [r[1+J:1+2*J] for r in x["mat"]]
            x["c"] = [r[1+2*J:] for r in x["mat"]]
            inst[(g, n)] = x
    return inst

def main():
    I = load(); R = {}
    REAL = (7, 8, 12)
    # A. triangle inequality violations (article: "generated ensuring the validity of the triangular inequality")
    tri = {}
    for (g, n), x in I.items():
        J = x["J"]
        for name in ("bI", "bII", "c"):
            B = x[name]; viol = []
            for i, j, k in itertools.permutations(range(J), 3):
                if B[i][j] > B[i][k] + B[k][j] + 1e-9:
                    viol.append((i+1, j+1, k+1, round(B[i][j] - B[i][k] - B[k][j], 4)))
            if viol and name != "c":
                tri[f"G{g}-{n} {name}"] = {"violating_triples": len(viol), "max_excess_min": max(v[3] for v in viol),
                                            "example": viol[0]}
    R["A_triangle"] = tri
    R["A_identical_across_groups"] = all(
        I[(1, n)]["bII"] == I[(g, n)]["bII"] for n in range(1, 24) for g in (2, 3, 4))
    # B. h- formula for G3 and G4 (article Table 8: h- = 20 h+ + Max[c_ij]; scope of Max not stated)
    B = {}
    for g in (3, 4):
        cnt = {"matrix_max": 0, "ten": 0, "both": 0, "neither": 0}; neither = []
        for n in range(1, 24):
            x = I[(g, n)]; gm = max(max(r) for r in x["c"])
            for it in x["items"]:
                hp, hm = it[-2], it[-1]
                tol = 20 * 0.5 * 10 ** -decimals(hp) + 0.5 * 10 ** -decimals(hm) + 1e-9
                a = abs(hm - (20 * hp + gm)) <= tol; b = abs(hm - (20 * hp + 10)) <= tol
                k = "both" if a and b else "matrix_max" if a else "ten" if b else "neither"
                cnt[k] += 1
                if k == "neither": neither.append((f"G{g}-{n}", it[0], hp, hm, round(hm - 20 * hp, 4), gm))
        B[f"G{g}"] = {"counts": cnt, "neither": neither}
    R["B_hminus"] = B
    # C. G4 relations
    C = []
    for n in range(1, 24):
        g1, g3, g4 = I[(1, n)], I[(3, n)], I[(4, n)]
        for m in range(g1["M"]):
            for a, b in zip(g1["mt"][m][-g1["T"]:], g4["mt"][m][-g4["T"]:]):
                if abs(0.9 * a - b) > 1.0: C.append(f"G4-{n}: cap {b} vs 0.9*G1 {0.9*a:.1f}")
        for key in ("d", "mat"):
            if g1[key] != g4[key]: C.append(f"G4-{n}: {key} differs from G1")
        if [it[-2:] for it in g3["items"]] != [it[-2:] for it in g4["items"]]: C.append(f"G4-{n}: h+/h- differ from G3")
        for it in g4["items"]:
            if not 0.5 - 1e-9 <= it[-2] <= 2 + 1e-9: C.append(f"G4-{n}: h+ outside [0.5,2]")
    R["C_G4"] = C
    # D. Table 2: real vs generated
    D = []
    P = {n: I[(1, n)] for n in range(1, 24)}
    for n, x in P.items():
        p = x["params"]
        for k, val in (("tc_I", 50), ("tc_II", 300), ("te^I_max", 1445), ("te^II_max", 2885)):
            got = next((vv for kk, vv in p.items() if kk.strip() == k), None)
            if got != val: D.append(f"G1-{n}: {k}={got}, article says {val} for all instances")
    for n in REAL:
        x = P[n]
        if x["J"] != 5: D.append(f"G1-{n}: |J|={x['J']} (article: five items)")
        if any(it[0 + 1] != 2.4 for it in x["items"]): D.append(f"G1-{n}: rho not 2.4 for all items")
        for m in range(x["M"]):
            if any(c != 8550 for c in x["mt"][m][-x["T"]:]): D.append(f"G1-{n}: capacity not 8550")
        for name in ("bI", "bII"):
            off = {x[name][i][j] for i in range(x["J"]) for j in range(x["J"]) if i != j}
            if len(off) != 1: D.append(f"G1-{n}: {name} not sequence-independent (distinct off-diagonals {sorted(off)[:4]})")
    # E. Table 5 penalties and Table 4 ranges, G1
    E = []
    for n, x in P.items():
        J = x["J"]; items = x["items"]
        if n in REAL:
            if any(it[-2] != 10 or it[-1] != 100 for it in items): E.append(f"G1-{n}: real penalties h+=10,h-=100 not all met")
            if any(x["c"][i][j] != 1 for i in range(J) for j in range(J) if i != j): E.append(f"G1-{n}: c_ij not 1")
        else:
            for it in items:
                if not 10 - 1e-9 <= it[-2] <= 20 + 1e-9: E.append(f"G1-{n}: h+ {it[-2]} outside [10,20]")
                if abs(it[-1] - 10 * it[-2]) > 10 * 0.5 * 10 ** -decimals(it[-2]) + 0.5 * 10 ** -decimals(it[-1]) + 1e-9:
                    E.append(f"G1-{n}: h- {it[-1]} != 10 h+ {10*it[-2]:.4g}")
            tot = [[x["bI"][i][j] + x["bII"][i][j] for j in range(J)] for i in range(J)]
            mx_all = max(max(r) for r in tot); mx_ex1 = max(tot[i][j] for i in range(1, J) for j in range(1, J)) if J > 2 else None
            ok_all = ok_ex = 0; tot_n = 0
            for i in range(J):
                for j in range(J):
                    if i == j: continue
                    tot_n += 1
                    if abs(x["c"][i][j] - 10 * tot[i][j] / mx_all) <= 0.06: ok_all += 1
                    if mx_ex1 and abs(x["c"][i][j] - 10 * tot[i][j] / mx_ex1) <= 0.06: ok_ex += 1
            if ok_all != tot_n: E.append(f"G1-{n}: c_ij matches 10*b/max(b) over all pairs in {ok_all}/{tot_n} (excluding item 1: {ok_ex}/{tot_n})")
        # Table 4 ranges
        for it in items:
            rho, lb, ub = it[1], it[2], it[3] if False else it[3]
        # items layout: [name, rho, lb, ub, h+, h-]
        if n not in REAL:
            for it in items:
                if not 0.9 - 1e-9 <= it[1] <= 12 + 1e-9: E.append(f"G1-{n}: rho {it[1]} outside [0.9,12]")
                if not 10000 <= it[3] <= 20000: E.append(f"G1-{n}: ub {it[3]} outside [10000,20000]")
                if not 0.2 - 1e-6 <= it[2] / it[3] <= 0.6 + 1e-3: E.append(f"G1-{n}: lb/ub {it[2]/it[3]:.3f} outside [0.2,0.6]")
            for s in x["s"]:
                if not 40 <= s <= 200: E.append(f"G1-{n}: s_m {s} outside [40,200]")
    R["D_table2"] = D
    R["E_table4_5"] = E
    # F. Q and O formulas
    F = []
    for n, x in P.items():
        J, M, T = x["J"], x["M"], x["T"]
        pr = {kk.strip(): vv for kk, vv in x["params"].items()}
        te1, te2, tc2 = pr["te^I_max"], pr["te^II_max"], pr["tc_II"]
        maxub = max(it[3] for it in x["items"])
        for m in range(M):
            row = x["mt"][m]            # [m, Q1 x T, Q2 x T, O x T, cap x T]
            Q1, Q2, O, cap = (row[1+k*T:1+(k+1)*T] for k in range(4))
            for t in range(T):
                e = ((cap[t] - (cap[t] / te2 + 1) * tc2) * x["s"][m]) / (0.75 * maxub)
                if Q1[t] != math.ceil(cap[t] / te1): F.append(f"G1-{n} m={m+1} t={t+1}: Q^I {Q1[t]} vs ceil(cap/te1)")
                if Q2[t] != math.ceil(cap[t] / te2): F.append(f"G1-{n} m={m+1} t={t+1}: Q^II {Q2[t]} vs ceil(cap/te2)")
                if O[t] not in (math.floor(e), math.ceil(e), round(e)):
                    F.append(f"G1-{n} m={m+1} t={t+1}: O {O[t]} vs article formula {e:.2f} (not floor, ceil or round)")
    R["F_QO"] = F
    json.dump(R, open(OUT, "w"), indent=1, default=str)
    summary = {k: (len(v) if hasattr(v, "__len__") else v) for k, v in R.items() if k != "B_hminus"}
    summary["B"] = {g: R["B_hminus"][g]["counts"] for g in R["B_hminus"]}
    print(json.dumps(summary, indent=1))

if __name__ == "__main__":
    main()
