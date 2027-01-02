#!/usr/bin/env python3
"""Wirkt die Auslesung auf den Bruchlauf zurueck, und stimmt die Knotenreihenfolge fuer x_tip?

1. Gemischte Funktionen w, wm1, wrestart wie im Bruchlauf, mit Zufallswerten; Auslesung aufrufen;
   die Felder muessen danach Byte fuer Byte gleich sein.
2. alex.postprocessing.crack_bounding_box_3D sucht die Rissspitze ueber den Knotenindex des Netzes,
   das Phasenfeld liegt in der Reihenfolge der Freiheitsgrade. Beide muessen gleich sein.
Aufruf: mpirun -np N python3 check_no_feedback.py <netz.xdmf>   Exit 0: beides in Ordnung.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "00_template"))
import basix.ufl
import numpy as np
import dolfinx as dlfx
from mpi4py import MPI
from sensor_readout import SensorLog

comm = MPI.COMM_WORLD
with dlfx.io.XDMFFile(comm, sys.argv[1], "r") as f:
    domain = f.read_mesh()
cell = domain.basix_cell()
W = dlfx.fem.functionspace(domain, basix.ufl.mixed_element([basix.ufl.element("P", cell, 1, shape=(3,)), basix.ufl.element("P", cell, 1)]))
fields = [dlfx.fem.Function(W) for _ in range(3)]
rng = np.random.default_rng(comm.rank)
for w in fields:
    w.x.array[:] = rng.random(w.x.array.size)
    w.x.scatter_forward()
before = [w.x.array.tobytes() for w in fields]
sensor = SensorLog(domain, comm, 0.71, {"iso": dict(s_lo=.5, s_hi=.7, anisotropic=0), "aniso": dict(s_lo=.5, s_hi=.7, anisotropic=1)}, "/tmp/readout_test.txt")
values = sensor.update(fields[0].split()[1], 0.0, 0.0, 0.0)
same = comm.allreduce(all(a == w.x.array.tobytes() for a, w in zip(before, fields)), MPI.LAND)
S = dlfx.fem.functionspace(domain, ("Lagrange", 1))
X, D = domain.geometry.x, S.tabulate_dof_coordinates()
order = comm.allreduce(X.shape == D.shape and bool(np.allclose(X, D, atol=1e-12)), MPI.LAND)
if comm.rank == 0:
    print(f"{comm.size} Prozesse: Felder unveraendert: {same}; Werte endlich: {bool(np.isfinite(values).all())}; "
          f"Knotenreihenfolge Netz = Freiheitsgrade: {order}", flush=True)
sys.exit(0 if same and order else 1)
