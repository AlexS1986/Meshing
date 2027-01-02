#!/usr/bin/env python3
"""Sperrt der diffuse Riss den Strom auch auf einem unregelmaessigen Tetraedernetz?

Vorgegebener Riss (mf.solve_crack_profile, s = 0 auf allen Knoten mit |y - y_mid| < Band, x < a),
Strom in y, also quer zum Riss. Verglichen werden die anisotrope und die isotrope Form der
Leitfaehigkeit fuer mehrere epsilon auf demselben Netz. Ganz durchgerissen (a = Breite) muss R
gegen unendlich gehen (Grenze eta_e); ein endlicher Wert ist ein Leck.

  --case block   Vollblock 1 x 2L x T, mit gmsh unregelmaessig vernetzt; Vergleich mit Johnson
  --case foam    das Netz in --mesh (Schaumriegel mit Schale), R/R0
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "00_template"))

import numpy as np
import ufl
import dolfinx as dlfx
from mpi4py import MPI

import alex.multiphysics as mf
from sensor_readout import ResistanceReadout

comm = MPI.COMM_WORLD
parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--case", choices=["block", "foam"], required=True)
parser.add_argument("--mesh", default=None)
parser.add_argument("--lc", type=float, default=0.04, help="block: Zielkantenlaenge von gmsh")
parser.add_argument("--h_over_eps", type=float, nargs="+", default=[0.9, 0.5, 0.33], help="Median h / epsilon")
parser.add_argument("--a", type=float, nargs="+", default=[0.5, 1.0], help="Risslaenge / Breite")
parser.add_argument("--eps", type=float, nargs="+", default=None, help="epsilon direkt statt --h_over_eps")
parser.add_argument("--solver", default="mumps", help="Loeser der Auslesung: mumps oder cg_hypre")
parser.add_argument("--expect_processes", type=int, default=None)
parser.add_argument("--out", required=True)
args = parser.parse_args()
if args.expect_processes is not None and comm.size != args.expect_processes:
    sys.exit(f"MPI meldet {comm.size} Prozesse, verlangt sind {args.expect_processes}")
W, L, T = 1.0, 1.5, 0.25

if args.case == "block":
    import gmsh
    from dolfinx.io import gmshio
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    if comm.rank == 0:
        box = gmsh.model.occ.addBox(0, -L, 0, W, 2 * L, T)
        gmsh.model.occ.synchronize()
        gmsh.model.addPhysicalGroup(3, [box], 1)
        gmsh.option.setNumber("Mesh.MeshSizeMax", args.lc)
        gmsh.option.setNumber("Mesh.MeshSizeMin", args.lc)
        gmsh.model.mesh.generate(3)
    domain = gmshio.model_to_mesh(gmsh.model, comm, 0)[0]
    gmsh.finalize()
    shell = {"shell_thickness": 0.0, "end_block_thickness": 0.0}
else:
    with dlfx.io.XDMFFile(comm, args.mesh, "r") as f:
        domain = f.read_mesh()
    shell = {}

tdim = domain.topology.dim
n = domain.topology.index_map(tdim).size_local
h = np.concatenate(comm.allgather(np.asarray(dlfx.cpp.mesh.h(domain._cpp_object, tdim, np.arange(n, dtype=np.int32)))))
h_med, h_max = float(np.median(h)), float(h.max())
x = domain.geometry.x
lo = np.array([comm.allreduce(float(x[:, k].min()), MPI.MIN) for k in range(3)])
hi = np.array([comm.allreduce(float(x[:, k].max()), MPI.MAX) for k in range(3)])
y_mid, width = 0.5 * (lo[1] + hi[1]), hi[0] - lo[0]
band = 0.45 * h_med   # Knotenschicht, die das Netz trennt, ohne breiter als noetig zu sein

result = {"case": args.case, "cells": int(h.size), "h_median": h_med, "h_max": h_max, "band": band,
          "processes": comm.size, "solver": args.solver, "rows": []}
for ratio in ([h_med / e for e in args.eps] if args.eps else args.h_over_eps):
    eps = h_med / ratio
    for a in args.a:
        tip = lo[0] + a * width + (1e-9 if a >= 1.0 else 0.0)
        s = mf.solve_crack_profile(domain, eps, lambda X: (np.abs(X[1] - y_mid) < band) & (X[0] <= tip), comm)
        row = {"h_med_over_eps": ratio, "minimum_threshold_h_max": mf.minimum_threshold(h_max, eps), "a_over_W": a, "R_over_R0": {},
               "solve_s": {}, "balance": {}, "fallback": {}}
        for name, s_lo, s_hi, aniso in (("aniso_0.3_0.5", .3, .5, True), ("aniso_0.5_0.7", .5, .7, True),
                                        ("iso_0.3_0.5", .3, .5, False), ("iso_0.5_0.7", .5, .7, False)):
            r = ResistanceReadout(domain, comm, eps, directions="y", s_lo=s_lo, s_hi=s_hi, anisotropic=aniso,
                                  allow_small_threshold=True, solver=args.solver, **shell)
            R0 = r.evaluate(None)[0]["y"]
            R, check = r.evaluate(s)
            row["R_over_R0"][name] = R["y"] / R0
            for key in ("solve_s", "balance", "fallback"):
                row[key][name] = check["y"][key]
        if args.case == "block" and a < 1.0:
            row["johnson"] = mf.johnson_resistance(a, W, L) / mf.johnson_resistance(0.0, W, L)
        result["rows"].append(row)
        if comm.rank == 0:
            print(f"{args.case} h/eps={ratio:<5g} min_thr={row['minimum_threshold_h_max']:.3f} a/W={a:<4g}",
                  {k: f"{v:.5g}" for k, v in row["R_over_R0"].items()}, "Johnson", row.get("johnson"),
                  "Loesung s", [round(v, 1) for v in row["solve_s"].values()], "Ersatzloeser", sum(row["fallback"].values()), flush=True)
if comm.rank == 0:
    with open(args.out, "w") as f:
        json.dump(result, f, indent=1)
