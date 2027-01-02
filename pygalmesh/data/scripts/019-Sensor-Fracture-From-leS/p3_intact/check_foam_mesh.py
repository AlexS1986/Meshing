#!/usr/bin/env python3
"""Netz eines Schaumriegels vor der Leitungsrechnung pruefen (seriell, liest nur; numpy, scipy, h5py).

  1. Zusammenhang: Teile, die an keiner Elektrode haengen, machen das Gleichungssystem singulaer.
     Gezaehlt wird ueber gemeinsame Knoten (so leitet der Strom im FE-Modell) und ueber gemeinsame
     Flaechen. Teile, die nur ueber einen Knoten oder eine Kante haengen, leiten im Modell, obwohl
     der Querschnitt null ist; ihr Volumenanteil steht im Bericht.
  2. Schale: Materialanteil ueber dem Abstand zu jeder Quaderflaeche. Innerhalb der angegebenen Dicke
     muss er 1 sein, dahinter der des Schaums.
  3. Relative Dichte: ganz (mit Schale) und im Kern (ohne Schale), Zellen nach ihrem Mittelpunkt
     gezaehlt und aus der Gesamtdichte unter der Annahme einer vollen Schale. intact_resistance.py
     rechnet die Kerndichte genauer; dessen Wert gilt.

Aufruf: python3 check_foam_mesh.py <dlfx_mesh.h5> --thickness TX TY TZ [--out bericht.json]
Exit 0: ein Teil, Schale wie angegeben. Exit 1: sonst.
"""
import argparse
import json
import sys

import h5py
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("mesh_h5")
ap.add_argument("--thickness", type=float, nargs=3, required=True, help="Schalendicke an x, y, z in mm")
ap.add_argument("--out", default=None)
args = ap.parse_args()

with h5py.File(args.mesh_h5, "r") as f:
    x, t = f["/Mesh/mesh/geometry"][:], f["/Mesh/mesh/topology"][:].astype(np.int64)
p = x[t]
vol = np.abs(np.einsum("ij,ij->i", p[:, 1] - p[:, 0], np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]))) / 6.0
mid = p.mean(axis=1)
lo, hi = x.min(axis=0), x.max(axis=0)
L, th = hi - lo, np.array(args.thickness)

# --- Zusammenhang ueber Knoten ---
n, m = len(x), len(t)
graph = coo_matrix((np.ones(3 * m, dtype=np.int8), (np.repeat(t[:, 0], 3), t[:, 1:].ravel())), shape=(n, n))
label = connected_components(graph, directed=False)[1][t[:, 0]]
v_node = np.sort(np.bincount(label, weights=vol)[np.unique(label)])[::-1]
# --- Zusammenhang ueber Flaechen ---
ts = np.sort(t, axis=1)
faces = np.concatenate([ts[:, [0, 1, 2]], ts[:, [0, 1, 3]], ts[:, [0, 2, 3]], ts[:, [1, 2, 3]]])
owner = np.tile(np.arange(m), 4)
key = (faces[:, 0] * n + faces[:, 1]) * n + faces[:, 2] if n < 2_000_000 else None
if key is None:
    sys.exit("Netz zu gross fuer den Flaechenschluessel (64 Bit)")
order = np.argsort(key, kind="stable")
same = np.flatnonzero(key[order][1:] == key[order][:-1])
pairs = coo_matrix((np.ones(same.size, dtype=np.int8), (owner[order][same], owner[order][same + 1])), shape=(m, m))
ncf, labf = connected_components(pairs, directed=False)
v_face = np.sort(np.bincount(labf, weights=vol))[::-1]

# --- Schale und Dichte ---
shell, shell_ok = {}, True
for k, a in enumerate("xyz"):
    for side, d in (("min", mid[:, k] - lo[k]), ("max", hi[k] - mid[:, k])):
        area = L.prod() / L[k]
        frac = lambda d0, d1: float(vol[(d >= d0) & (d < d1)].sum() / ((d1 - d0) * area))
        inside, behind = frac(0.0, th[k]), frac(th[k] + 0.1, th[k] + 0.6)
        shell[f"{a}_{side}"] = {"solid_fraction_in_shell": inside, "solid_fraction_0.1_to_0.6_mm_behind": behind}
        # Zellen zaehlen nach ihrem Mittelpunkt: sind sie groesser als die Schale, liegt der Wert ueber 1
        shell_ok &= 0.95 < inside < 1.15 and behind < 0.75
core = ((mid - lo > th) & (hi - mid > th)).all(axis=1)
Lc = L - 2 * th
report = {
    "mesh": args.mesh_h5, "points": n, "cells": m, "box_mm": L.tolist(), "thickness_mm": th.tolist(),
    "components_by_node": int(v_node.size), "components_by_face": int(ncf),
    "volume_fraction_outside_largest_by_face": float(1.0 - v_face[0] / v_face.sum()),
    "relative_density_total": float(vol.sum() / L.prod()),
    "relative_density_core": float(vol[core].sum() / Lc.prod()),
    "relative_density_core_if_shell_is_solid": float((vol.sum() - L.prod() + Lc.prod()) / Lc.prod()),
    "core_box_mm": Lc.tolist(), "shell": shell, "shell_ok": bool(shell_ok),
}
ok = report["components_by_node"] == 1 and shell_ok
report["ok"] = bool(ok)
text = json.dumps(report, indent=1)
if args.out:
    with open(args.out, "w") as f:
        f.write(text + "\n")
print(text)
sys.exit(0 if ok else 1)
