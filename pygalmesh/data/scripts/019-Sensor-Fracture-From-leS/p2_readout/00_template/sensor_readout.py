"""Elektrische Auslesung des Bruchlaufs: Widerstand in x, y und z zu einem gegebenen Phasenfeld.

Studie 019, Paket P2. Benutzt alex.multiphysics (ConductionProblem, conductivity_tensor,
threshold_transport_degradation); hier stehen nur die Teile, die zum Schaumriegel gehoeren:

  Elektroden   die zwei ebenen Endflaechen der jeweiligen Stromrichtung, Spannung 1, alle anderen
               Oberflaechen isoliert.
  Schale       Der Schaum steckt in einer Schale aus vollem Aluminium (0,4008 mm an y und z) und in
               Endbloecken (4,008 mm an x); die Netze von 017 haben andere Dicken (Option
               thicknesses). Sie ist im Netz nicht markiert und wird ueber den
               Abstand des Zellmittelpunkts zur Quaderflaeche erkannt. Je Stromrichtung leitet nur
               das Elektrodenpaar, die anderen Schalenteile bekommen die Leitfaehigkeit eta_e.
               Sonst laeuft der Strom durch die Schale am Schaum und am Riss vorbei.
  Riss         Schwellenfunktion, nie s^2. s_lo muss ueber minimum_threshold(h_max, epsilon)
               liegen, sonst leiten die Zellen an der Risslinie. Wird beim Start geprueft.
               Die Form (isotrop oder anisotrop) muss jede Variante angeben. Befund vom 02.01.2027
               (check_crack_tightness.py, readout_from_fields.py): die anisotrope Form sperrt auf
               unregelmaessigen Tetraedernetzen nicht ab, auch nicht bei h <= epsilon/2.

Die Leitfaehigkeit des Werkstoffs ist 1. R hat damit die Einheit 1/Laenge (Netz in mm: 1/mm), der
Widerstand in Ohm folgt durch Division mit der Leitfaehigkeit. R/R0 braucht sie nicht.

Die Kopplung geht nur in eine Richtung: das Modul liest das Phasenfeld und schreibt nichts zurueck.
"""
import json
import os
import time

import numpy as np
import ufl
import dolfinx as dlfx
import dolfinx.fem.petsc  # noqa: F401
from mpi4py import MPI

import alex.multiphysics as mf

AXES = "xyz"
BALANCE_TOL = 1.0e-5   # Strombilanz, ab der eine Loesung als misslungen gilt
SOLVERS = {
    "mumps": None,  # Voreinstellung von ConductionProblem: LU, MUMPS
    "cg_hypre": {"ksp_type": "cg", "pc_type": "hypre", "pc_hypre_type": "boomeramg",
                 "pc_hypre_boomeramg_strong_threshold": 0.5, "ksp_rtol": 1.0e-10,
                 "ksp_atol": 1.0e-30, "ksp_max_it": 2000},
    "cg_gamg": {"ksp_type": "cg", "pc_type": "gamg", "ksp_rtol": 1.0e-10,
                "ksp_atol": 1.0e-30, "ksp_max_it": 2000},
}
DEFAULTS = {
    "shell_thickness": 0.4008, "end_block_thickness": 4.008, "shell_margin": 0.0,
    "thicknesses": None,      # (x, y, z): Dicke je Achse, ersetzt die beiden Werte darueber
    "electrode_tol": None,    # Abstand zur Quaderflaeche in mm, bis zu dem eine Randflaeche Elektrode ist
    "electrode_gamma": 1.0,   # Leitfaehigkeit der Schale am Elektrodenpaar; gross: R des Schaums allein
    "s_lo": 0.3, "s_hi": 0.5, "anisotropic": None, "eta_e": 1.0e-8,
    "directions": "xyz", "solver": "mumps", "quadrature_degree": None,
    "allow_small_threshold": False,
}


class ResistanceReadout:
    def __init__(self, domain, comm, epsilon, **options):
        unknown = set(options) - set(DEFAULTS)
        if unknown:
            raise ValueError(f"ResistanceReadout: unbekannte Optionen {sorted(unknown)}")
        self.opt = {**DEFAULTS, **options}
        o = self.opt
        if o["anisotropic"] is None:
            raise ValueError("ResistanceReadout: anisotropic muss angegeben werden (0 isotrop, 1 anisotrop). "
                             "Die anisotrope Form laesst auf unregelmaessigen Netzen Strom durch den Riss.")
        self._direct_options = mf.ConductionProblem(domain, comm).petsc_options
        self.domain, self.comm, self.epsilon = domain, comm, float(epsilon)
        self.directions = o["directions"]
        tdim = domain.topology.dim
        ncells = domain.topology.index_map(tdim).size_local + domain.topology.index_map(tdim).num_ghosts
        cells = np.arange(ncells, dtype=np.int32)

        x = domain.geometry.x
        self.lo = np.array([comm.allreduce(float(x[:, k].min()), MPI.MIN) for k in range(3)])
        self.hi = np.array([comm.allreduce(float(x[:, k].max()), MPI.MAX) for k in range(3)])
        size = self.hi - self.lo

        # --- Netzweite gegen Schwelle ---
        h = domain.h(tdim, cells) if hasattr(domain, "h") else dlfx.cpp.mesh.h(domain._cpp_object, tdim, cells)
        self.h_max = comm.allreduce(float(h.max()) if h.size else 0.0, MPI.MAX)
        self.s_min_needed = mf.minimum_threshold(self.h_max, self.epsilon)
        if o["s_lo"] < self.s_min_needed and not o["allow_small_threshold"]:
            raise ValueError(
                f"Auslesung: s_lo = {o['s_lo']:g} liegt unter minimum_threshold(h_max = {self.h_max:.4g}, "
                f"epsilon = {self.epsilon:.4g}) = {self.s_min_needed:.4f}. Zellen an der Risslinie wuerden "
                "leiten. s_lo anheben oder das Netz verfeinern.")

        # --- leitende Zellen je Stromrichtung ---
        mid = dlfx.mesh.compute_midpoints(domain, tdim, cells)
        thickness = np.array(o["thicknesses"] if o["thicknesses"] is not None else
                             [o["end_block_thickness"], o["shell_thickness"], o["shell_thickness"]]) + o["shell_margin"]
        in_shell = np.minimum(mid - self.lo, self.hi - mid) < thickness  # Spalte k: Schale oder Block an Achse k
        D0 = dlfx.fem.functionspace(domain, ("DG", 0))
        dof0 = D0.dofmap.list.reshape(-1)[:ncells]
        owned = np.arange(ncells) < domain.topology.index_map(tdim).size_local

        dx = ufl.dx(domain=domain) if o["quadrature_degree"] is None else \
            ufl.Measure("dx", domain=domain, metadata={"quadrature_degree": int(o["quadrature_degree"])})
        degradation = mf.threshold_transport_degradation(o["s_lo"], o["s_hi"])
        self.S = dlfx.fem.functionspace(domain, ("Lagrange", 1))
        self.s = dlfx.fem.Function(self.S, name="s_readout")
        self.problem, self.K, self.bcs, self.electrode_dofs = {}, {}, {}, {}
        self._reaction, self._power = {}, {}
        self.info = {"h_max": self.h_max, "minimum_threshold": self.s_min_needed, "epsilon": self.epsilon,
                     "box_min": self.lo.tolist(), "box_max": self.hi.tolist(), "options": dict(o),
                     "insulated_cells": {}, "electrode_area_fraction": {}}
        fdim = tdim - 1
        for d in self.directions:
            k = AXES.index(d)
            others = [j for j in range(3) if j != k]
            off = in_shell[:, others].any(axis=1) & ~in_shell[:, k]
            gamma = dlfx.fem.Function(D0, name=f"gamma_{d}")
            gamma.x.array[dof0] = np.where(off, o["eta_e"], np.where(in_shell[:, k], o["electrode_gamma"], 1.0))
            self.info["insulated_cells"][d] = comm.allreduce(int((off & owned).sum()), MPI.SUM)
            self.K[d] = mf.conductivity_tensor(gamma, 3, s=self.s, degradation=degradation,
                                               eta_e=o["eta_e"], anisotropic=o["anisotropic"])
            p = mf.ConductionProblem(domain, comm, dx=dx, name=f"phi_{d}", petsc_options=self._petsc_options(o["solver"]))
            tol = 1.0e-6 * size[k] if o["electrode_tol"] is None else float(o["electrode_tol"])
            where = [lambda X, k=k: np.abs(X[k] - self.lo[k]) < tol, lambda X, k=k: np.abs(X[k] - self.hi[k]) < tol]
            self.bcs[d] = [p.dirichlet(1.0, where[0]), p.dirichlet(0.0, where[1])]
            n_owned = p.V.dofmap.index_map.size_local
            facets = [dlfx.mesh.locate_entities_boundary(domain, fdim, w) for w in where]
            self.electrode_dofs[d] = []
            fractions = []
            for side, f in enumerate(facets):
                dofs = dlfx.fem.locate_dofs_topological(p.V, fdim, f)
                self.electrode_dofs[d].append(dofs[dofs < n_owned])
                tags = dlfx.mesh.meshtags(domain, fdim, np.sort(f), np.full(f.size, 1, dtype=np.int32))
                area = mf.assemble_scalar_global(
                    dlfx.fem.Constant(domain, 1.0) * ufl.Measure("ds", domain=domain, subdomain_data=tags)(1), comm)
                fractions.append(area * size[k] / float(np.prod(size)))
            self.info["electrode_area_fraction"][d] = fractions
            if min(fractions) < 0.5:
                raise ValueError(f"Auslesung: Elektrode {d} deckt nur {min(fractions):.2f} der Quaderflaeche ab.")
            v = ufl.TestFunction(p.V)
            self._reaction[d] = dlfx.fem.form(ufl.inner(ufl.dot(self.K[d], ufl.grad(p.phi)), ufl.grad(v)) * dx)
            self._power[d] = dlfx.fem.form(ufl.inner(ufl.dot(self.K[d], ufl.grad(p.phi)), ufl.grad(p.phi)) * dx)
            self.problem[d] = p
        self.fallback_count = 0

    def _petsc_options(self, name):
        if name not in SOLVERS:
            raise ValueError(f"Auslesung: Loeser {name} unbekannt, moeglich: {sorted(SOLVERS)}")
        return None if SOLVERS[name] is None else dict(SOLVERS[name])

    def evaluate(self, s=None):
        """Widerstaende zum Phasenfeld s (Function, auch Teilfunktion des gemischten Raums). s = None:
        rissfreier Zustand s = 1. Liefert (R, Pruefwerte), je ein dict ueber die Stromrichtungen.

        Pruefwerte: Strombilanz |I_1 + I_2| / |I_1| aus den Knotenstroemen der Elektroden (bei einer
        exakten Loesung null, bei einer schlechten nicht), Widerstand aus dem Elektrodenstrom,
        Loesungszeit in s. ConductionProblem meldet nicht, wenn ein iterativer Loeser abbricht; die
        Bilanz zeigt es. Liegt sie ueber BALANCE_TOL, wird mit dem direkten Loeser wiederholt."""
        if s is None:
            self.s.x.array[:] = 1.0
        else:
            self.s.interpolate(s)
        self.s.x.scatter_forward()
        R, check = {}, {}
        for d in self.directions:
            p = self.problem[d]
            self.comm.Barrier()
            t0 = time.perf_counter()
            p.solve(self.K[d], self.bcs[d])
            power, current = self._currents(d)
            balance = abs(current[0] + current[1]) / max(abs(current[0]), 1.0e-300)
            fallback = self.opt["solver"] != "mumps" and not balance <= BALANCE_TOL
            if fallback:
                self.fallback_count += 1
                options = p.petsc_options
                p.petsc_options = self._direct_options
                p.solve(self.K[d], self.bcs[d])
                p.petsc_options = options
                power, current = self._currents(d)
                balance = abs(current[0] + current[1]) / max(abs(current[0]), 1.0e-300)
            elapsed = time.perf_counter() - t0
            good = balance <= BALANCE_TOL and power > 0.0
            R[d] = 1.0 / power if good else float("nan")
            check[d] = {"balance": balance, "fallback": bool(fallback),
                        "R_from_current": 1.0 / current[0] if current[0] != 0.0 else float("nan"),
                        "solve_s": self.comm.allreduce(elapsed, MPI.MAX)}
        return R, check

    def _currents(self, d):
        """Verlustleistung und Knotenstroeme an den beiden Elektroden zur aktuellen Loesung."""
        power = self.comm.allreduce(dlfx.fem.assemble_scalar(self._power[d]), MPI.SUM)
        b = dlfx.fem.assemble_vector(self._reaction[d])
        b.scatter_reverse(dlfx.la.InsertMode.add)
        return power, [self.comm.allreduce(float(b.array[dofs].sum()), MPI.SUM) for dofs in self.electrode_dofs[d]]


class SensorLog:
    """Auslesung im Bruchlauf: eine oder mehrere Varianten der Leitfaehigkeit, Ausgabe je Schritt.

    variants   dict Name -> Optionen von ResistanceReadout
    every      nur jeder n-te erfolgreiche Schritt wird ausgelesen, dazwischen steht nan
    Die Diagnosedatei haelt je Schritt Strombilanz, Loesungszeiten, Schrittzeit und (falls
    XDG_CACHE_HOME gesetzt ist) die Zahl der Dateien im Uebersetzungs-Cache fest."""

    def __init__(self, domain, comm, epsilon, variants, path, every=1):
        self.comm, self.every, self.path = comm, int(every), path
        self.readouts = {n: ResistanceReadout(domain, comm, epsilon, **o) for n, o in variants.items()}
        self.R0 = {}
        self.step = 0
        self.last = time.perf_counter()
        for n, r in self.readouts.items():
            self.R0[n], check = r.evaluate(None)
            r.info["R0"], r.info["check_R0"] = self.R0[n], check
        self.columns = [f"R_{d}_{n}" for n, r in self.readouts.items() for d in r.directions]
        if comm.rank == 0:
            with open(path, "w") as f:
                f.write("# Auslesung, Werte fuer den rissfreien Zustand und Einstellungen (JSON):\n# "
                        + json.dumps({n: r.info for n, r in self.readouts.items()}) + "\n")
                f.write("# step t x_tip A " + " ".join(self.columns) + " balance_max readout_s step_s fallbacks jit_files\n")

    def header_lines(self, first_columns):
        ref = " ".join(f"{v:.10e}" for n in self.readouts for v in self.R0[n].values())
        return [f"# columns: {' '.join(first_columns)} {' '.join(self.columns)}", f"# R0 (s = 1): {ref}"]

    def update(self, s, t, x_tip, A):
        """Werte in der Reihenfolge von self.columns."""
        values, balance, t0 = [], 0.0, time.perf_counter()
        active = self.step % self.every == 0
        for n, r in self.readouts.items():
            if active:
                R, check = r.evaluate(s)
                values += [R[d] for d in r.directions]
                balance = max([balance] + [c["balance"] for c in check.values()])
            else:
                values += [float("nan")] * len(r.directions)
        now = time.perf_counter()
        if self.comm.rank == 0:
            cache = os.path.join(os.environ.get("XDG_CACHE_HOME", "/nonexistent"), "fenics")
            files = len(os.listdir(cache)) if os.path.isdir(cache) else -1
            with open(self.path, "a") as f:
                f.write(f"{self.step} {t:.8e} {x_tip:.6e} {A:.8e} " + " ".join(f"{v:.12e}" for v in values)
                        + f" {balance:.2e} {now - t0:.2f} {now - self.last:.2f}"
                        + f" {sum(r.fallback_count for r in self.readouts.values())} {files}\n")
            if active and not balance <= BALANCE_TOL:
                print(f"[AUSLESUNG] Strombilanz {balance:.1e} > {BALANCE_TOL:g} im Schritt {self.step}: Wert verworfen (nan)", flush=True)
        self.last = now
        self.step += 1
        return values
