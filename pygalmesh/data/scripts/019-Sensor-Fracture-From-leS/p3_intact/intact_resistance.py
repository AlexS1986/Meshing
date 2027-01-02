#!/usr/bin/env python3
"""P3: Widerstand ohne Riss in x, y und z fuer ein Schaumnetz und den Vollblock gleicher Masse.

Gerechnet wird mit derselben Klasse wie im Bruchlauf (ResistanceReadout), die Leitfaehigkeit des
Aluminiums ist 1 (R in 1/mm). Zwei Groessen je Richtung:

  R0       Bezugswert der Auslesung: Elektroden an den Aussenflaechen, die Schale an den Elektroden
           leitet wie das Aluminium. Das ist der Nenner von R/R0 im Bruchlauf.
  R_core   dasselbe mit einer Elektrodenschale, die 1000-mal besser leitet: Widerstand des
           Schaumkerns allein. Daraus gamma_eff/gamma_s = L_core / (A_core R_core).

Der Kern ohne Schale wird mit der relativen Dichte rho des Kerns verglichen. Streng gilt (Prinzip von
Dirichlet, lineares Vergleichsfeld) gamma_eff/gamma_s <= rho (Voigt). Schaerfer ist dieselbe Schranke mit
einem Vergleichsfeld, das nur von der Stromrichtung abhaengt: 1/Mittelwert(1/rho(x)) ueber Scheiben quer
zum Strom; sie zeigt, wie viel der Richtungsabhaengigkeit schon aus dem Dichteprofil kommt. Die obere Schranke von Hashin und
Shtrikman, 2 rho/(3 - rho), gilt nur fuer isotrope Stoffe, die Naeherung rho/3 fuer duenne Stege; beide
stehen zum Einordnen daneben und entscheiden nichts.
Die Leitfaehigkeit des intakten Schaums ist hier nur Bezugswert (Vereinbarung vom 02.10.2026, A01).

  --mesh <dlfx_mesh.xdmf>       Schaumnetz
  --block LX LY LZ              statt dessen Vollblock dieser Masse, Zellgrenzen auf der Schale

Exit 0: alle Pruefungen bestanden. Exit 1: sonst.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p2_readout", "00_template"))

import numpy as np
import dolfinx as dlfx
import ufl
from mpi4py import MPI

from sensor_readout import ResistanceReadout

CORE_GAMMA = 1.0e3
comm = MPI.COMM_WORLD
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
src = ap.add_mutually_exclusive_group(required=True)
src.add_argument("--mesh")
src.add_argument("--block", type=float, nargs=3, metavar=("LX", "LY", "LZ"))
ap.add_argument("--thickness", type=float, nargs=3, required=True, help="Schalendicke an x, y, z in mm")
ap.add_argument("--electrode_tol", type=float, default=None,
                help="mm; fuer Netze mit welligen Aussenflaechen (017: 0.05). Ohne Angabe: exakt ebene Flaechen (016, 068)")
ap.add_argument("--cells", type=int, default=40, help="Vollblock: Zellen je Achse im Kern")
ap.add_argument("--solver", nargs="+", default=["cg_hypre"], help="mumps und/oder cg_hypre; der erste zaehlt")
ap.add_argument("--epsilon", type=float, default=1.03206, help="nur fuer den Bericht minimum_threshold(h_max)")
ap.add_argument("--expect_processes", type=int, required=True)
ap.add_argument("--name", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()
if comm.size != args.expect_processes:
    sys.exit(f"MPI meldet {comm.size} Prozesse, verlangt sind {args.expect_processes}")
th = np.array(args.thickness)
say = lambda *a: print(*a, flush=True) if comm.rank == 0 else None

if args.mesh:
    with dlfx.io.XDMFFile(comm, args.mesh, "r") as f:
        domain = f.read_mesh()
else:
    # Regelmaessiges Netz, in Schale (je 2 Zellen) und Kern stueckweise gestreckt.
    nc, ns = args.cells, 2
    domain = dlfx.mesh.create_box(comm, [np.zeros(3), np.ones(3)], [nc + 2 * ns] * 3, dlfx.mesh.CellType.tetrahedron)
    for k in range(3):
        L = args.block[k]
        knots = np.array([0.0, ns, ns + nc, nc + 2 * ns]) / (nc + 2 * ns)
        domain.geometry.x[:, k] = np.interp(domain.geometry.x[:, k], knots, [0.0, th[k], L - th[k], L])
tdim = domain.topology.dim
imap = domain.topology.index_map(tdim)
say(f"MPI: {comm.size} process(es)\nmesh: {args.name}, {imap.size_global} cells, {domain.topology.index_map(0).size_global} nodes")

x = domain.geometry.x
lo = np.array([comm.allreduce(float(x[:, k].min()), MPI.MIN) for k in range(3)])
hi = np.array([comm.allreduce(float(x[:, k].max()), MPI.MAX) for k in range(3)])
size, core_size = hi - lo, hi - lo - 2 * th

# --- relative Dichte im Ganzen und im Kern ---
D0 = dlfx.fem.functionspace(domain, ("DG", 0))
vol = dlfx.fem.assemble_vector(dlfx.fem.form(ufl.TestFunction(D0) * ufl.dx)).array[:imap.size_local]
rho = comm.allreduce(float(vol.sum()), MPI.SUM) / size.prod()
# Dichteprofil im Kern: das Volumen jeder Zelle gleichmaessig auf 20 Punkte verteilt. Nach dem
# Mittelpunkt zu zaehlen reicht nicht, wenn die Zellen so gross sind wie die Scheiben.
SLICE, N = 0.25, 3
bary = np.array([(a, b, c, N - a - b - c) for a in range(N + 1) for b in range(N + 1 - a) for c in range(N + 1 - a - b)])
bary = (bary + 0.25) / (N + 1)
corners = x[domain.geometry.dofmap[:imap.size_local]]
bins = np.maximum(1, np.round(core_size / SLICE).astype(int))
prof = [np.zeros(n) for n in bins]
for w in bary:
    pt = np.einsum("j,ijk->ik", w, corners)
    inside = ((pt - lo > th) & (hi - pt > th)).all(axis=1)
    for k in range(3):
        prof[k] += np.histogram(pt[inside, k], bins=bins[k], range=(lo[k] + th[k], hi[k] - th[k]),
                                weights=vol[inside] / len(bary))[0]
prof = [comm.allreduce(p, MPI.SUM) / (core_size.prod() / n) for p, n in zip(prof, bins)]
rho_core = float(prof[0].mean())
if args.block:   # Kern voll; seine gestreckten Zellen sind groesser als die Scheiben
    prof = [np.ones(n) for n in bins]
slice_bound = {d: float(1.0 / np.mean(1.0 / prof[k])) for k, d in enumerate("xyz")}
slice_range = {d: [float(prof[k].min()), float(prof[k].max())] for k, d in enumerate("xyz")}

common = dict(thicknesses=tuple(th), electrode_tol=args.electrode_tol, anisotropic=False, allow_small_threshold=True)
runs = {}
for solver in args.solver:
    for kind, g in (("R0", 1.0), ("R_core", CORE_GAMMA)):
        t0 = time.perf_counter()
        r = ResistanceReadout(domain, comm, args.epsilon, solver=solver, electrode_gamma=g, **common)
        R, check = r.evaluate(None)
        runs[f"{solver}:{kind}"] = {"R": R, "check": check, "wall_s": time.perf_counter() - t0}
        say(f"{solver:9s} {kind:6s}", {d: f"{v:.8g}" for d, v in R.items()},
            "Bilanz", f"{max(c['balance'] for c in check.values()):.1e}",
            "Loesung", [round(c["solve_s"], 1) for c in check.values()], "s")
main = args.solver[0]
R0, Rc = runs[f"{main}:R0"]["R"], runs[f"{main}:R_core"]["R"]

checks, rows = {}, {}
for k, d in enumerate("xyz"):
    area, length = core_size.prod() / core_size[k], core_size[k]
    ideal_core = length / area
    g_eff = ideal_core / Rc[d]
    rows[d] = {"R0": R0[d], "R_core": Rc[d], "gamma_eff_over_gamma_s": g_eff, "gamma_eff_over_rho_core": g_eff / rho_core,
               "L_core_over_A_core": ideal_core,
               "slice_bound": slice_bound[d], "slice_density_min_max": slice_range[d], "share_of_electrode_shell_in_R0": 1.0 - Rc[d] / R0[d]}
    c = checks
    c[f"{d}: Strombilanz <= 1e-5, kein Ersatzloeser"] = all(
        v["check"][d]["balance"] <= 1e-5 and not v["check"][d]["fallback"] for v in runs.values())
    c[f"{d}: R aus Leistung = R aus Elektrodenstrom (1e-5)"] = all(
        abs(v["check"][d]["R_from_current"] / v["R"][d] - 1) <= 1e-5 for v in runs.values())
    c[f"{d}: R_core < R0"] = Rc[d] < R0[d]
    if len(args.solver) > 1:
        c[f"{d}: Loeser gleich (1e-8)"] = all(
            abs(runs[f"{s}:{q}"]["R"][d] / runs[f"{main}:{q}"]["R"][d] - 1) <= 1e-8 for s in args.solver[1:] for q in ("R0", "R_core"))
    if args.mesh:
        c[f"{d}: gamma_eff/gamma_s <= Scheibenschranke <= rho_core"] = g_eff <= slice_bound[d] <= rho_core * (1 + 1e-9)
    else:
        # Kern voll: zwischen Kern allein und Kern plus Elektrodenschale mit dem Querschnitt des Kerns
        c[f"{d}: Vollblock R_core = L/A (2e-3)"] = abs(g_eff - 1.0) <= 2e-3
        c[f"{d}: Vollblock R0 zwischen den Schranken"] = ideal_core <= R0[d] <= ideal_core * size[k] / length
report = {
    "name": args.name, "source": os.path.basename(args.mesh) if args.mesh else "Vollblock", "processes": comm.size,
    "cells": imap.size_global, "nodes": domain.topology.index_map(0).size_global, "h_max": r.h_max,
    "minimum_threshold_h_max": r.s_min_needed, "epsilon": args.epsilon, "box_mm": size.tolist(),
    "thickness_mm": th.tolist(), "core_box_mm": core_size.tolist(), "rho_total": rho, "rho_core": rho_core,
    "hashin_shtrikman_upper_isotropic": 2 * rho_core / (3 - rho_core), "rho_core_over_3": rho_core / 3,
    "electrode_tol_mm": args.electrode_tol, "electrode_area_fraction": r.info["electrode_area_fraction"], "solver": main, "rows": rows, "runs": runs,
    "checks": {k: bool(v) for k, v in checks.items()},
}
ok = all(checks.values())
if comm.rank == 0:
    with open(args.out, "w") as f:
        json.dump(report, f, indent=1)
    print(f"rho gesamt {rho:.4f}, Kern {rho_core:.4f}; HS oben (isotrop) {report['hashin_shtrikman_upper_isotropic']:.4f}, rho/3 {rho_core / 3:.4f}")
    for d, v in rows.items():
        print(f"  {d}: R0 = {v['R0']:.6g} 1/mm, gamma_eff/gamma_s = {v['gamma_eff_over_gamma_s']:.4f}, Scheibenschranke {v['slice_bound']:.4f} (rho {v['slice_density_min_max'][0]:.3f} bis {v['slice_density_min_max'][1]:.3f}), Anteil Elektrodenschale {v['share_of_electrode_shell_in_R0']:.2%}")
    for k, v in checks.items():
        print("  PASS " if v else "  FAIL ", k)
    print("ALL PASSED" if ok else "SOME CHECKS FAILED", flush=True)
sys.exit(0 if ok else 1)
