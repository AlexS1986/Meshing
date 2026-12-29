"""Helpers shared by the scripts of study 078 (multifunctional extension): graded strip mesh,
result files, pass/fail bookkeeping."""
import json
import math
import os

import numpy as np
import dolfinx as dlfx
from mpi4py import MPI


def results_dir(script_path: str) -> str:
    path = os.path.join(script_path, "results")
    os.makedirs(path, exist_ok=True)
    return path


def write_json(path: str, data: dict, rank: int = 0):
    if rank == 0:
        with open(path, "w") as f:
            json.dump(data, f, indent=2, sort_keys=False, default=float)


class Checks:
    """Collects comparisons with reference values and prints a table."""

    def __init__(self, rank: int = 0):
        self.rows = []
        self.rank = rank

    def add(self, name: str, value: float, reference: float, tol: float, absolute: bool = False):
        err = abs(value - reference) if absolute else abs(value - reference) / abs(reference)
        ok = bool(err <= tol)
        self.rows.append({"check": name, "value": float(value), "reference": float(reference),
                          "error": float(err), "tolerance": float(tol),
                          "kind": "abs" if absolute else "rel", "passed": ok})
        return ok

    def all_passed(self) -> bool:
        return all(r["passed"] for r in self.rows)

    def report(self):
        if self.rank != 0:
            return
        print("\n{:<58s} {:>13s} {:>13s} {:>10s} {:>9s}  {}".format("check", "value", "reference", "error", "tol", "result"))
        for r in self.rows:
            print("{:<58s} {:>13.6e} {:>13.6e} {:>10.2e} {:>9.1e}  {}".format(
                r["check"][:58], r["value"], r["reference"], r["error"], r["tolerance"],
                "PASS" if r["passed"] else "FAIL"))
        print("ALL PASSED" if self.all_passed() else "SOME CHECKS FAILED", flush=True)


def graded_strip_mesh(comm: MPI.Intracomm, W: float, L: float, h_min: float, h_max: float,
                      y_fine: float = 0.0, diagonal=dlfx.mesh.DiagonalType.right) -> dlfx.mesh.Mesh:
    """Triangle mesh of the strip [0, W] x [-L, L] with a mesh line on y = 0.

    Element size h_min in x everywhere and in y for |y| <= y_fine. For |y| > y_fine the element
    height grows geometrically up to h_max. The mesh is a structured mesh whose rows are moved, so
    y = 0 stays a line of nodes (needed to prescribe a crack on it).
    """
    nx = max(int(round(W / h_min)), 1)
    # row heights of the upper half
    heights = []
    y = 0.0
    n_fine = int(math.ceil(y_fine / h_min - 1e-9))
    for _ in range(n_fine):
        heights.append(h_min)
        y += h_min
    h = h_min
    while y < L - 1e-12:
        h = min(h * 1.15, h_max)
        heights.append(h)
        y += h
    heights = np.array(heights)
    heights *= L / heights.sum()          # fit exactly to L (changes the sizes by a few percent)
    y_nodes_half = np.concatenate(([0.0], np.cumsum(heights)))
    ny_half = len(heights)
    domain = dlfx.mesh.create_rectangle(comm, [np.array([0.0, -1.0]), np.array([W, 1.0])],
                                        [nx, 2 * ny_half], cell_type=dlfx.mesh.CellType.triangle,
                                        diagonal=diagonal)
    X = domain.geometry.x
    eta = X[:, 1]
    idx = np.rint(np.abs(eta) * ny_half).astype(int)       # row index 0..ny_half
    X[:, 1] = np.sign(eta) * y_nodes_half[idx]
    X[np.abs(X[:, 1]) < 1e-14, 1] = 0.0
    return domain


def solve_displacement(domain, comm, pf_problem, s, lam, mu, eta, make_bcs, dx=None, max_iters: int = 30):
    """Displacement field for a GIVEN phase field s (s is not solved for): stationarity of the
    elastic energy of pf_problem with respect to u. Used by the verification cases that need a
    mechanical state but no crack growth. make_bcs(V) returns the Dirichlet conditions on the
    displacement space V. Returns (u, V, iterations)."""
    import ufl
    import alex.solution as sol
    gdim = domain.geometry.dim
    V = dlfx.fem.functionspace(domain, ("Lagrange", 1, (gdim,)))
    u = dlfx.fem.Function(V, name="u")
    du, ddu = ufl.TestFunction(V), ufl.TrialFunction(V)
    dx = ufl.dx(domain=domain) if dx is None else dx
    pot = pf_problem.psiel_degraded(s, eta, u, lam, mu) * dx
    Res = ufl.derivative(pot, u, du)
    dRes = ufl.derivative(Res, u, ddu)
    solver, problem = sol.get_solver(u, comm, max_iters, Res, dRes, make_bcs(V))
    iters, converged = solver.solve(u)
    u.x.scatter_forward()
    if not converged:
        raise RuntimeError("solve_displacement: Newton did not converge")
    return u, V, iters


def region_average(expr, indicator, domain, comm, dx=None) -> float:
    """Average of a UFL expression over the region where indicator (UFL, 0 or 1) is 1."""
    import ufl
    dx = ufl.dx(domain=domain) if dx is None else dx
    num = comm.allreduce(dlfx.fem.assemble_scalar(dlfx.fem.form(expr * indicator * dx)), MPI.SUM)
    den = comm.allreduce(dlfx.fem.assemble_scalar(dlfx.fem.form(indicator * dx)), MPI.SUM)
    return num / den
