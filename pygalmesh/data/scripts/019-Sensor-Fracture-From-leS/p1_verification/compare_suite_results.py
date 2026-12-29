"""Vergleicht die Ergebnisdateien (JSON) eines Laufs der 078-Suite mit gespeicherten Ergebnissen.

    python3 compare_suite_results.py <neue results> <Referenz> [--tol 1e-6]

Je Datei: Zahl der verglichenen Werte, groesste relative Abweichung (Werte mit Betrag > 1e-6)
und groesste absolute Abweichung (kleinere Werte), Zahl der Pruefungen und ob alle bestanden
sind. Exit 1, wenn eine Datei fehlt, eine Pruefung nicht bestanden ist oder eine Abweichung
ueber der Toleranz liegt. Zwei Rechner mit verschiedener Architektur stimmten bisher auf 4e-8
ueberein (README von 078).
"""
import argparse
import glob
import json
import os
import sys

parser = argparse.ArgumentParser()
parser.add_argument("new")
parser.add_argument("reference")
parser.add_argument("--tol", type=float, default=1.0e-6)
args = parser.parse_args()


def leaves(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f"{path}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, f"{path}[{i}]")
    else:
        yield path, x


ok_all, n_checks = True, 0
print("{:<46s} {:>7s} {:>12s} {:>12s} {:>7s}  {}".format("Datei", "Werte", "max rel", "max abs", "checks", "Ergebnis"))
for ref_path in sorted(glob.glob(os.path.join(args.reference, "*.json"))):
    name = os.path.basename(ref_path)
    new_path = os.path.join(args.new, name)
    if not os.path.exists(new_path):
        print(f"{name:<46s} fehlt im neuen Lauf  FAIL")
        ok_all = False
        continue
    with open(ref_path) as f:
        ref = dict(leaves(json.load(f)))
    with open(new_path) as f:
        data = json.load(f)
    new = dict(leaves(data))
    n, d_rel, d_abs, other = 0, 0.0, 0.0, 0
    for key, vr in ref.items():
        if key not in new:
            other += 1
            continue
        vn = new[key]
        if isinstance(vr, bool) or not isinstance(vr, (int, float)):
            other += int(vn != vr)
            continue
        n += 1
        if abs(vr) > 1.0e-6:
            d_rel = max(d_rel, abs(vn - vr) / abs(vr))
        else:
            d_abs = max(d_abs, abs(vn - vr))
    checks = data.get("checks", [])
    n_checks += len(checks)
    ok = bool(data.get("all_passed", False)) and d_rel <= args.tol and d_abs <= args.tol and other == 0
    ok_all = ok_all and ok
    print("{:<46s} {:>7d} {:>12.2e} {:>12.2e} {:>7d}  {}{}".format(
        name[:46], n, d_rel, d_abs, len(checks), "PASS" if ok else "FAIL",
        "" if other == 0 else f"  ({other} Eintraege fehlen oder sind anders)"))
print(f"Pruefungen insgesamt: {n_checks}")
print("ALL PASSED" if ok_all else "SOME CHECKS FAILED")
sys.exit(0 if ok_all else 1)
