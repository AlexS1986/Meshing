#!/usr/bin/env python3
"""Ergebnisse von intact_resistance.py zusammenstellen oder zwei Laeufe vergleichen (nur Standardbibliothek).

  summarize_p3.py TABELLE.md schaum.json[:block.json] ...   Tabelle R0 je Richtung, mit R0/R_Vollblock
  summarize_p3.py --compare a.json b.json TOL               Exit 0, wenn alle R auf TOL gleich sind
  summarize_p3.py --tight mumps.json hypre.json             Riss quer durch den Schaum: dicht? Loeser gleich?
"""
import json
import sys

load = lambda p: json.load(open(p))


def compare(pa, pb, tol):
    a, b = load(pa), load(pb)
    worst = 0.0
    for key in sorted(set(a["runs"]) & set(b["runs"])):
        for d, v in a["runs"][key]["R"].items():
            worst = max(worst, abs(b["runs"][key]["R"][d] / v - 1.0))
    ok = worst <= tol
    print(f"{'PASS' if ok else 'FAIL'}  {a['processes']} gegen {b['processes']} Prozesse: groesste relative Abweichung {worst:.1e} (Grenze {tol:g})")
    return ok


def tight(pa, pb):
    a, b, ok = load(pa), load(pb), True
    for ra, rb in zip(a["rows"], b["rows"]):
        for name, v in ra["R_over_R0"].items():
            w = rb["R_over_R0"][name]
            full = ra["a_over_W"] >= 1.0
            # Ganz durchgerissen ist R/R0 durch eta_e begrenzt und schlecht konditioniert: nur Groessenordnung
            same = abs(w / v - 1.0) <= (1.0e-2 if full else 1.0e-6)
            sealed = not full or not name.startswith("iso") or v > 1.0e4
            ok &= same and sealed
            print(f"{'PASS' if same and sealed else 'FAIL'}  a/W = {ra['a_over_W']:g}  {name:13s} R/R0 = {v:.5g} ({a['solver']}, {ra['solve_s'][name]:.1f} s), "
                  f"{w:.5g} ({b['solver']}, {rb['solve_s'][name]:.1f} s{', Ersatzloeser' if rb['fallback'][name] else ''})")
    return ok


def table(out, specs):
    rows = ["| Netz | rho gesamt | rho Kern | Richtung | R0 [1/mm] | R0/R_Vollblock | gamma_eff/gamma_s | Scheibenschranke | rho/3 | Anteil Elektrodenschale |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    ok = True
    for spec in specs:
        foam, _, block = spec.partition(":")
        f, b = load(foam), load(block) if block else None
        ok &= all(f["checks"].values()) and (b is None or all(b["checks"].values()))
        if b and any(abs(x - y) > 1e-3 for x, y in zip(f["box_mm"] + f["thickness_mm"], b["box_mm"] + b["thickness_mm"])):
            sys.exit(f"{foam}: Vollblock hat andere Masse")
        for d, v in f["rows"].items():
            ratio = f"{v['R0'] / b['rows'][d]['R0']:.2f}" if b else "-"
            rows.append(f"| {f['name']} | {f['rho_total']:.4f} | {f['rho_core']:.4f} | {d} | {v['R0']:.6g} | {ratio} | {v['gamma_eff_over_gamma_s']:.4f} "
                        f"| {v['slice_bound']:.4f} | {f['rho_core_over_3']:.4f} | {v['share_of_electrode_shell_in_R0']:.2%} |")
    with open(out, "w") as h:
        h.write("\n".join(rows) + "\n")
    print("\n".join(rows))
    return ok


if sys.argv[1] == "--compare":
    good = compare(sys.argv[2], sys.argv[3], float(sys.argv[4]))
elif sys.argv[1] == "--tight":
    good = tight(sys.argv[2], sys.argv[3])
else:
    good = table(sys.argv[1], sys.argv[2:])
sys.exit(0 if good else 1)
