"""
078 / case 02 -- electrical condition on a diffuse crack: a prescribed phase-field crack in a
strip, compared with the sharp insulating crack (Johnson's formula of the potential drop method).

Strip [0, W] x [-L, L], electrodes at y = -L and y = +L, sides insulated.

(A) crack ACROSS the current: edge crack of length a on y = 0. Reference: Johnson,
        R = [2L + (4W/pi) ln sec(pi a/(2W))] / (gamma W)
    Reported: R, the crack length a_el that R implies (inverse of the formula), and the potential
    drop between two probes on the cracked edge at y = -y0 and y = +y0.
(B) crack ALONG the current: crack on x = W/2, |y| <= b. A sharp crack of zero thickness does not
    change the resistance at all, R = 2L/(gamma W). Whatever the model adds is spurious.

The phase field of the crack is the minimiser of the crack surface functional with s = 0 on the
crack line (no mechanics). Variants of the conductivity: power law g_e = s^2 (isotropic, the usual
choice), threshold function g_e = 0 for s <= s_lo (isotropic and anisotropic, i.e. only the current
across the crack is blocked). epsilon/h = 1 is included on purpose: there the threshold s_lo = 0.3
is below the phase-field value of the first row of nodes (0.39) and the crack leaks.

Normalised: W = 1, gamma = 1.
"""
import argparse
import os
import time

import numpy as np
import dolfinx as dlfx

import alex.os
import alex.multiphysics as mf
import alex.boundaryconditions as bc
import alex.postprocessing as pp

import mf_common as mfc

parser = argparse.ArgumentParser(description="078 case 02: diffuse crack against Johnson's formula")
parser.add_argument("--W", type=float, default=1.0)
parser.add_argument("--L", type=float, default=2.0)
parser.add_argument("--a", type=float, nargs="+", default=[0.25, 0.5, 0.75], help="crack lengths of configuration A")
parser.add_argument("--b", type=float, default=0.5, help="half length of the crack of configuration B")
parser.add_argument("--eps", type=float, nargs="+", default=[0.05, 0.025, 0.0125, 0.00625], help="phase-field lengths epsilon")
parser.add_argument("--h_ratio", type=float, nargs="+", default=[1.0, 2.0, 4.0], help="epsilon / h")
parser.add_argument("--s_lo", type=float, default=0.3, help="threshold function: insulating for s <= s_lo")
parser.add_argument("--s_hi", type=float, default=0.5, help="threshold function: intact for s >= s_hi")
parser.add_argument("--y0", type=float, default=0.1, help="probe distance from the crack plane")
parser.add_argument("--eta_e", type=float, default=1.0e-8)
parser.add_argument("--quick", action="store_true", help="only eps = 0.02, h_ratio = 2, a = 0.5")
args = parser.parse_args()
if args.quick:
    args.eps, args.h_ratio, args.a = [0.025], [2.0], [0.5]

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0]
outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(mfc.results_dir(script_path), script_name_without_extension)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)

W, L, gamma, dV = args.W, args.L, 1.0, 1.0

# variants of the conductivity: name -> (degradation function, anisotropic)
MODELS = {
    "power2_iso": (mf.power_transport_degradation(2.0), False),
    "threshold_iso": (mf.threshold_transport_degradation(args.s_lo, args.s_hi), False),
    "threshold_aniso": (mf.threshold_transport_degradation(args.s_lo, args.s_hi), True),
}


def solve_configuration(domain, s, model):
    degradation, anisotropic = MODELS[model]
    conduction = mf.ConductionProblem(domain, comm)
    atol = 1.0e-8
    bcs = [conduction.dirichlet(-0.5 * dV, bc.get_bottom_boundary_of_box_as_function(domain, comm, atol=atol)),
           conduction.dirichlet(+0.5 * dV, bc.get_top_boundary_of_box_as_function(domain, comm, atol=atol))]
    K = mf.conductivity_tensor(gamma, 2, s=s, degradation=degradation, eta_e=args.eta_e, anisotropic=anisotropic)
    conduction.solve(K, bcs)
    R = conduction.resistance_between_electrodes(K, dV)
    return conduction, R


rows_A, rows_B = [], []
t_start = time.time()
written = False
for eps in args.eps:
    for h_ratio in args.h_ratio:
        h = eps / h_ratio
        # the crack tips must be nodes of the mesh (true for the default values)
        for length in list(args.a) + [0.5 * W]:
            if abs(length / h - round(length / h)) > 1.0e-6:
                raise ValueError(f"crack tip at {length:g} is not a node of the mesh with h = {h:g}")
        domain = mfc.graded_strip_mesh(comm, W, L, h_min=h, h_max=0.1, y_fine=8.0 * eps)
        ncells = domain.topology.index_map(2).size_global
        tol = 1.0e-6 * h

        # ---- configuration A: crack across the current -------------------------------------
        for a in args.a:
            s = mf.solve_crack_profile(domain, eps, lambda x: np.logical_and(np.abs(x[1]) < tol, x[0] <= a + tol), comm)
            R_J = mf.johnson_resistance(a, W, L, gamma)
            R_0 = 2.0 * L / (gamma * W)
            for model in MODELS:
                conduction, R = solve_configuration(domain, s, model)
                I = dV / R
                a_el = mf.johnson_crack_length(R, W, L, gamma)
                # potential drop between the probes on the cracked edge, per unit current
                v = mf.evaluate_at_points(conduction.phi, np.array([[0.0, -args.y0], [0.0, args.y0]]), comm)
                pd = (v[1] - v[0]) / I
                E0 = 1.0 / (gamma * W)                       # far field for unit current
                pd_J = 2.0 * float(mf.johnson_potential(0.0, args.y0, a, W, E0))
                rows_A.append({"eps": eps, "h_ratio": h_ratio, "a": a, "model": model, "cells": ncells,
                               "R": R, "R_johnson": R_J, "R_uncracked": R_0,
                               "dR_error_rel": (R - R_J) / (R_J - R_0),
                               "a_electrical": a_el, "da_over_eps": (a_el - a) / eps,
                               "PD_per_current": pd, "PD_johnson": pd_J, "PD_error_rel": pd / pd_J - 1.0})
                if not written and eps == args.eps[min(1, len(args.eps) - 1)] and a == args.a[len(args.a) // 2] and model == "threshold_iso":
                    pp.write_meshoutputfile(domain, outputfile_xdmf_path, comm)
                    pp.write_field(domain, outputfile_xdmf_path, s, 0.0, comm)
                    pp.write_field(domain, outputfile_xdmf_path, conduction.phi, 0.0, comm)
                    written = True

        # ---- configuration B: crack along the current --------------------------------------
        xc = 0.5 * W
        s = mf.solve_crack_profile(domain, eps, lambda x: np.logical_and(np.abs(x[0] - xc) < tol, np.abs(x[1]) <= args.b + tol), comm)
        R_0 = 2.0 * L / (gamma * W)
        for model in MODELS:
            conduction, R = solve_configuration(domain, s, model)
            rows_B.append({"eps": eps, "h_ratio": h_ratio, "b": args.b, "model": model, "cells": ncells,
                           "R": R, "R_sharp": R_0, "dR_spurious_rel": R / R_0 - 1.0})
        if rank == 0:
            print(f"eps = {eps:g}, eps/h = {h_ratio:g}: {ncells} cells, {time.time() - t_start:.0f} s", flush=True)

# ---- report --------------------------------------------------------------------------------
if rank == 0:
    print("\nConfiguration A (crack across the current). dR error = (R - R_Johnson)/(R_Johnson - R_uncracked),")
    print("da/eps = (crack length implied by R - true crack length)/epsilon, PD error = PD/PD_Johnson - 1")
    print("{:>7s} {:>6s} {:>5s} {:<16s} {:>10s} {:>10s} {:>10s} {:>9s} {:>9s}".format(
        "eps", "eps/h", "a", "model", "R", "R_Johnson", "dR error", "da/eps", "PD error"))
    for r in rows_A:
        print("{:>7g} {:>6g} {:>5g} {:<16s} {:>10.5f} {:>10.5f} {:>+10.4f} {:>+9.3f} {:>+9.4f}".format(
            r["eps"], r["h_ratio"], r["a"], r["model"], r["R"], r["R_johnson"], r["dR_error_rel"], r["da_over_eps"], r["PD_error_rel"]))
    print("\nConfiguration B (crack along the current), sharp crack: no change of R")
    print("{:>7s} {:>6s} {:<16s} {:>10s} {:>12s}".format("eps", "eps/h", "model", "R", "R/R0 - 1"))
    for r in rows_B:
        print("{:>7g} {:>6g} {:<16s} {:>10.5f} {:>+12.5f}".format(r["eps"], r["h_ratio"], r["model"], r["R"], r["dR_spurious_rel"]))

# ---- checks --------------------------------------------------------------------------------
checks = mfc.Checks(rank)
eps_min, hr_max = min(args.eps), max(args.h_ratio)
for r in rows_A:
    if r["eps"] == eps_min and r["h_ratio"] == hr_max and r["model"].startswith("threshold"):
        # recommended model (anisotropic) within 1 %, isotropic within 2 % at the smallest epsilon
        checks.add(f"A, {r['model']}, a = {r['a']:g}, eps = {eps_min:g}: R against Johnson", r["R"], r["R_johnson"],
                   1.0e-2 if r["model"] == "threshold_aniso" else 2.0e-2)
    # without a leak the electrical crack is longer than the line s = 0 by 0 to 2 epsilon
    if r["model"].startswith("threshold") and mf.minimum_threshold(r["eps"] / r["h_ratio"], r["eps"]) <= args.s_lo:
        checks.add(f"A, {r['model']}, a = {r['a']:g}, eps = {r['eps']:g}, eps/h = {r['h_ratio']:g}: da/eps in (0, 2)",
                   r["da_over_eps"], 1.0, 1.0, absolute=True)
for r in rows_B:
    if r["eps"] == eps_min and r["h_ratio"] == hr_max and r["model"] == "threshold_aniso":
        checks.add(f"B, threshold_aniso, eps = {eps_min:g}: R against sharp crack", r["R"], r["R_sharp"], 1.0e-3)
checks.report()

mfc.write_json(os.path.join(mfc.results_dir(script_path), script_name_without_extension + ".json"),
               {"parameters": vars(args), "configuration_A": rows_A, "configuration_B": rows_B,
                "checks": checks.rows, "all_passed": checks.all_passed()}, rank)
if not checks.all_passed():
    raise SystemExit(1)
