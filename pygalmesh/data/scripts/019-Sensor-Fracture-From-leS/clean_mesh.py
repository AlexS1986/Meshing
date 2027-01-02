#!/usr/bin/env python3
"""Lose Teile und Scharniere aus einem Tetraedernetz entfernen (Eingabe wird nur gelesen; numpy, scipy, h5py).

Regel wie in 017 (make_mesh_dlfx_compatible_cluster.py, drop_floating_components und
drop_hinge_components): behalten wird der groesste ueber Dreiecksflaechen zusammenhaengende Teil und
jeder Nebenteil mit mindestens --min_anchor Knoten, die naeher als --boundary_tol an der Aussenflaeche
liegen. Alles andere faellt weg: frei schwebende Teile (das Gleichungssystem ist singulaer) und
Teile, die nur ueber Knoten oder Kanten haengen (sie koennen sich drehen, die Steifigkeit ist fast
singulaer, und sie leiten Strom ueber einen Querschnitt null).

016 hat diesen Filter nicht. Befund vom 02.01.2027 am Netz medium (Job 60023993): 2 schwebende Teile und
511 Nebenteile ohne gemeinsame Flaeche, zusammen 0,02 % des Volumens.

Aufruf: python3 clean_mesh.py <dlfx_mesh.h5> <neuer Ordner> [--boundary_tol 0.4] [--min_anchor 4]
Schreibt dlfx_mesh.h5, dlfx_mesh.xdmf (Aufbau wie DOLFINx) und clean_report.json.
"""
import argparse
import json
import os
import sys

import h5py
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

XDMF = """<?xml version="1.0"?>
<!DOCTYPE Xdmf SYSTEM "Xdmf.dtd" []>
<Xdmf Version="3.0" xmlns:xi="https://www.w3.org/2001/XInclude">
  <Domain>
    <Grid Name="mesh" GridType="Uniform">
      <Topology TopologyType="Tetrahedron" NumberOfElements="{m}" NodesPerElement="4">
        <DataItem Dimensions="{m} 4" NumberType="Int" Format="HDF">dlfx_mesh.h5:/Mesh/mesh/topology</DataItem>
      </Topology>
      <Geometry GeometryType="XYZ">
        <DataItem Dimensions="{n} 3" Format="HDF">dlfx_mesh.h5:/Mesh/mesh/geometry</DataItem>
      </Geometry>
    </Grid>
  </Domain>
</Xdmf>
"""

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("mesh_h5")
ap.add_argument("out_dir")
ap.add_argument("--boundary_tol", type=float, default=0.4)
ap.add_argument("--min_anchor", type=int, default=4)
args = ap.parse_args()
os.makedirs(args.out_dir)   # bricht ab, wenn es den Ordner schon gibt

with h5py.File(args.mesh_h5, "r") as f:
    gx, gt = f["/Mesh/mesh/geometry"], f["/Mesh/mesh/topology"]
    x, t, tx, tt = gx[:], gt[:], gx.dtype, gt.dtype
n, m = len(x), len(t)
if n >= 2_000_000:
    sys.exit("Netz zu gross fuer den Flaechenschluessel (64 Bit)")

ts = np.sort(t.astype(np.int64), axis=1)
faces = np.concatenate([ts[:, [0, 1, 2]], ts[:, [0, 1, 3]], ts[:, [0, 2, 3]], ts[:, [1, 2, 3]]])
owner = np.tile(np.arange(m), 4)
key = (faces[:, 0] * n + faces[:, 1]) * n + faces[:, 2]
order = np.argsort(key, kind="stable")
same = np.flatnonzero(key[order][1:] == key[order][:-1])
ncomp, label = connected_components(
    coo_matrix((np.ones(same.size, np.int8), (owner[order][same], owner[order][same + 1])), shape=(m, m)), directed=False)
cells = np.bincount(label, minlength=ncomp)
main = int(np.argmax(cells))

lo, hi = x.min(axis=0), x.max(axis=0)
near = (np.minimum(x - lo, hi - x) < args.boundary_tol).any(axis=1)
pairs = np.unique(np.stack([np.repeat(label, 4), t.ravel()], axis=1)[near[t.ravel()]], axis=0)
anchor = np.bincount(pairs[:, 0], minlength=ncomp)
keep = anchor >= max(args.min_anchor, 1)
keep[main] = True
new = t[keep[label]]

used = np.zeros(n, bool)
used[new.ravel()] = True
newid = np.cumsum(used) - 1
x_new, t_new = x[used].astype(tx), newid[new].astype(tt)
p = x[t]
vol = np.abs(np.einsum("ij,ij->i", p[:, 1] - p[:, 0], np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]))) / 6.0
report = {
    "source": args.mesh_h5, "boundary_tol": args.boundary_tol, "min_anchor": args.min_anchor,
    "points_before": n, "cells_before": m, "points_after": len(x_new), "cells_after": len(t_new),
    "components_by_face": int(ncomp), "components_dropped": int((~keep).sum()),
    "components_kept_besides_main": int(keep.sum()) - 1,
    "cells_dropped": int(m - len(t_new)), "volume_fraction_dropped": float(vol[~keep[label]].sum() / vol.sum()),
    "largest_dropped_cells": sorted((int(c) for c in cells[~keep]), reverse=True)[:10],
    "box_unchanged": bool(np.array_equal(x_new.min(axis=0), lo) and np.array_equal(x_new.max(axis=0), hi)),
}
with h5py.File(os.path.join(args.out_dir, "dlfx_mesh.h5"), "w", track_order=False) as f:
    f.create_dataset("/Mesh/mesh/geometry", data=x_new, track_times=False)
    f.create_dataset("/Mesh/mesh/topology", data=t_new, track_times=False)
with open(os.path.join(args.out_dir, "dlfx_mesh.xdmf"), "w") as f:
    f.write(XDMF.format(n=len(x_new), m=len(t_new)))
text = json.dumps(report, indent=1)
with open(os.path.join(args.out_dir, "clean_report.json"), "w") as f:
    f.write(text + "\n")
print(text)
sys.exit(0 if report["box_unchanged"] else 1)
