#!/usr/bin/env python3
"""Auslesung nachtraeglich aus gespeicherten Phasenfeldern eines Bruchlaufs (liest nur).

Liest Netz und s aus der Ausgabe des Bruchlaufs (pfmfrac_function.xdmf/.h5) und rechnet R_x, R_y, R_z
fuer mehrere Zustaende und mehrere Varianten der Leitfaehigkeit oder des Loesers. Damit laesst sich
pruefen, ob der Riss dicht ist, ohne den Bruchlauf zu wiederholen.

  mpirun -np 8 python3 readout_from_fields.py <pfmfrac_function.xdmf> --eps 0.7097 \
      --every 10 --variant a50:s_lo=0.5,s_hi=0.7 --variant i50:s_lo=0.5,s_hi=0.7,anisotropic=0 --out r.json

Zu jedem Zustand kommt eine Pruefung ohne Leitungsrechnung: ist der leitende Schaum zwischen den
y-Elektroden noch zusammenhaengend, wenn man alle Knoten mit s < 0,01 entfernt (separated_y)?
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "00_template"))

import h5py
import numpy as np
import dolfinx as dlfx
from mpi4py import MPI

from sensor_readout import ResistanceReadout

comm = MPI.COMM_WORLD
parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("xdmf")
parser.add_argument("--eps", type=float, required=True)
parser.add_argument("--every", type=int, default=1, help="nur jeder n-te gespeicherte Zustand")
parser.add_argument("--states", type=int, nargs="*", default=None, help="Nummern der Zustaende statt --every")
parser.add_argument("--variant", action="append", required=True, help="name:option=wert,...")
parser.add_argument("--directions", default="xyz")
parser.add_argument("--expect-processes", type=int, default=None)
parser.add_argument("--out", required=True)
args = parser.parse_args()
if args.expect_processes is not None and comm.size != args.expect_processes:
    sys.exit(f"MPI meldet {comm.size} Prozesse, erwartet {args.expect_processes}")


def convert(v):
    for kind in (int, float):
        try:
            return kind(v)
        except ValueError:
            pass
    return v


variants = {}
for item in args.variant:
    name, _, rest = item.partition(":")
    variants[name] = {k: convert(v) for k, v in (q.split("=") for q in rest.split(",") if q)}
    variants[name].setdefault("directions", args.directions)
    variants[name].setdefault("allow_small_threshold", True)

with dlfx.io.XDMFFile(comm, args.xdmf, "r") as f:
    domain = f.read_mesh()
S = dlfx.fem.functionspace(domain, ("Lagrange", 1))
s = dlfx.fem.Function(S)
# P1: Knoten der Zelle und Freiheitsgrade der Zelle haben dieselbe Reihenfolge
geom = domain.geometry.dofmap.reshape(-1)
dofs = S.dofmap.list.reshape(-1)
original = np.asarray(domain.geometry.input_global_indices)[geom]

h5 = h5py.File(os.path.splitext(args.xdmf)[0] + ".h5", "r")
group = h5["/Function/s"]
keys = sorted(group.keys(), key=lambda k: float(k.replace("_", ".")))
keys = [k for k in keys if float(k.replace("_", ".")) > 0.0]   # der letzte Zustand steht doppelt unter t = 0
numbers = args.states if args.states else list(range(0, len(keys), args.every))
if not args.states and numbers[-1] != len(keys) - 1:
    numbers.append(len(keys) - 1)

separation = None
if comm.rank == 0:
    import scipy.sparse as sp
    import scipy.sparse.csgraph as csgraph
    X = h5["/Mesh/mesh/geometry"][:]
    T = h5["/Mesh/mesh/topology"][:]
    lo, hi = X.min(axis=0), X.max(axis=0)
    mid = X[T].mean(axis=1)
    dist = np.minimum(mid - lo, hi - mid)
    shell = dist < np.array([4.008, 0.4008, 0.4008])
    T_y = T[~((shell[:, 0] | shell[:, 2]) & ~shell[:, 1])]

    def separation(values, limit=0.01):
        ok = (values >= limit)
        t = T_y[ok[T_y].all(axis=1)]
        n = len(X)
        g = sp.coo_matrix((np.ones(3 * len(t)), (np.repeat(t[:, 0], 3), t[:, 1:].ravel())), (n, n))
        _, lab = csgraph.connected_components(g, directed=False)
        used = np.zeros(n, bool)
        used[t.ravel()] = True
        a = set(lab[used & (np.abs(X[:, 1] - lo[1]) < 1e-6)])
        b = set(lab[used & (np.abs(X[:, 1] - hi[1]) < 1e-6)])
        return not (a & b)

out = {"xdmf": args.xdmf, "processes": comm.size, "states_in_file": len(keys), "variants": {}, "states": []}
readouts = {}
for name, options in variants.items():
    t0 = time.perf_counter()
    readouts[name] = ResistanceReadout(domain, comm, args.eps, **options)
    R0, c0 = readouts[name].evaluate(None)
    out["variants"][name] = {"info": readouts[name].info, "R0": R0, "check0": c0, "setup_and_R0_s": time.perf_counter() - t0}
    if comm.rank == 0:
        print(name, "R0", {d: f"{v:.10g}" for d, v in R0.items()},
              "Bilanz", {d: f"{c['balance']:.1e}" for d, c in c0.items()},
              "Zeit", {d: f"{c['solve_s']:.1f}" for d, c in c0.items()}, flush=True)

for i in numbers:
    values = group[keys[i]][:].reshape(-1)
    s.x.array[dofs] = values[original]
    s.x.scatter_forward()
    state = {"state": int(i), "t": float(keys[i].replace("_", ".")), "R": {}, "check": {}}
    if comm.rank == 0:
        broken = values < 0.005
        state["x_tip"] = float(X[broken, 0].max()) if broken.any() else None
        state["separated_y"] = bool(separation(values))
    for name, r in readouts.items():
        state["R"][name], state["check"][name] = r.evaluate(s)
    out["states"].append(state)
    if comm.rank == 0:
        print(i, f"t={state['t']:.5f} x_tip={state['x_tip']:.2f} getrennt={state['separated_y']}",
              {n: {d: f"{v / out['variants'][n]['R0'][d]:.6g}" for d, v in R.items()} for n, R in state["R"].items()}, flush=True)
        with open(args.out, "w") as f:
            json.dump(out, f, indent=1)
if comm.rank == 0:
    print("fertig:", args.out)
