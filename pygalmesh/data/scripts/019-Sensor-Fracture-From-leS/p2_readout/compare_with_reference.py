#!/usr/bin/env python3
"""Vergleicht einen Lauf mit Auslesung mit einem frueheren Lauf ohne Auslesung (nur numpy).

  python3 compare_with_reference.py <graphs neu> <graphs alt> [--log <log neu> <log alt>] [--fields r.json --variant iso]

1. Die ersten 15 Spalten (t, J, x_tip, Kraefte, Arbeit, Rissflaeche) Zeile fuer Zeile.
2. Mit --log: Zeit, Schrittweite und Newton-Iterationen je Schritt.
3. Mit --fields: Widerstaende des Laufs gegen die Auslesung aus gespeicherten Feldern (readout_from_fields.py).
Exit 0: alle Zeilen gleich (relative Abweichung <= --tol bezogen auf den groessten Betrag der Spalte).
"""
import argparse
import json
import sys

import numpy as np

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("new"); p.add_argument("old")
p.add_argument("--log", nargs=2, default=None)
p.add_argument("--fields", default=None); p.add_argument("--variant", default="iso")
p.add_argument("--tol", type=float, default=2.0e-4, help="die Dateien haben 5 Stellen")
a = p.parse_args()
names = ["t", "Jx", "Jy", "Jz", "Jx/tz", "Jy/tz", "Jz/tz", "x_tip", "xtip", "Rx", "Ry", "Rz", "dW", "W", "A"]
new, old = np.loadtxt(a.new, ndmin=2), np.loadtxt(a.old, ndmin=2)
n = min(len(new), len(old))
dev = np.abs(new[:n, :15] - old[:n, :15]) / np.abs(old[:n, :15]).max(axis=0)
identical = (new[:n, :15] == old[:n, :15]).all(axis=1)
print(f"{n} Schritte verglichen, {identical.sum()} Zeilen in allen gedruckten Stellen gleich")
for k, name in enumerate(names):
    print(f"  {name:6s} groesste Abweichung / groesster Betrag {dev[:, k].max():.1e} (Schritt {int(dev[:, k].argmax())})")
ok = bool((dev <= a.tol).all())
if a.log:
    L = [np.array([[float(v) for v in l.split()] for l in open(f) if l.strip() and not l.startswith("#")]) for f in a.log]
    m = min(len(L[0]), len(L[1]))
    same = (L[0][:m] == L[1][:m]).all(axis=1)
    print(f"Newton-Protokoll: {m} Schritte, {same.sum()} mit gleicher Zeit, Schrittweite und Iterationszahl")
    ok &= bool(same.all())
if a.fields:
    head = [l for l in open(a.new) if l.startswith("# columns:")][0].split()[2:]
    F = json.load(open(a.fields))
    t = new[:, 0]
    worst, count = {}, 0
    for s in F["states"]:
        i = int(np.argmin(np.abs(t - s["t"])))
        if abs(t[i] - s["t"]) > 1e-8 + 1e-4 * s["t"] or s["t"] > t[-1] * (1 + 1e-9):
            continue
        count += 1
        for d, R in s["R"][a.variant].items():
            e = abs(new[i, head.index(f"R_{d}_{a.variant}")] / R - 1.0)
            worst[d] = max(worst.get(d, 0.0), e)
    print(f"Auslesung im Lauf gegen gespeicherte Felder ({a.variant}): {count} Zustaende, groesste relative Abweichung",
          {d: f"{e:.1e}" for d, e in worst.items()})
sys.exit(0 if ok else 1)
