"""
078 / case 03 -- crack closure: the diffuse crack as a unilateral electrical contact.

A crack interrupts the current only while it is open. When the faces touch, current passes again
(crack "shorting", the reason why the potential drop method underestimates the length of a closed
fatigue crack). In the phase-field model this is the electrical counterpart of the
tension-compression split of the energy: the conductivity of the broken band is restored with the
fraction kappa when the normal strain in the band is negative.

Strip [0, W] x [-L, L] with a prescribed edge crack (phase field fixed), strained to +e (crack
opens) and to -e (crack closes). Mechanics: StaticPhaseFieldProblem_eigenstrain with the
volumetric-deviatoric split, displacement solved for the given phase field. Then the resistance
between the electrodes at y = -L and y = +L.

Expected: open crack -> resistance of the cracked strip (Johnson), independent of kappa.
          closed crack, kappa = 1 -> resistance of the uncracked strip, kappa = 0 -> as open.
"""
import argparse
import os

import numpy as np
import ufl
import dolfinx as dlfx

import alex.os
import alex.multiphysics as mf
import alex.phasefield as pf
import alex.linearelastic as le
import alex.boundaryconditions as bc
import alex.postprocessing as pp

import mf_common as mfc

parser = argparse.ArgumentParser(description="078 case 03: electrical contact of a closed crack")
parser.add_argument("--W", type=float, default=1.0)
parser.add_argument("--L", type=float, default=2.0)
parser.add_argument("--a", type=float, default=0.5)
parser.add_argument("--eps", type=float, default=0.01, help="phase-field length epsilon")
parser.add_argument("--h_ratio", type=float, default=2.0, help="epsilon / h")
parser.add_argument("--strain", type=float, default=1.0e-3, help="applied strain +/- e")
parser.add_argument("--E", type=float, default=1.0)
parser.add_argument("--nu", type=float, default=0.3)
parser.add_argument("--eta", type=float, default=1.0e-5)
parser.add_argument("--kappa", type=float, nargs="+", default=[0.0, 0.5, 1.0])
args = parser.parse_args()

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0]
outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(mfc.results_dir(script_path), script_name_without_extension)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)

W, L, a, eps, gamma, dV = args.W, args.L, args.a, args.eps, 1.0, 1.0
h = eps / args.h_ratio
domain = mfc.graded_strip_mesh(comm, W, L, h_min=h, h_max=0.1, y_fine=8.0 * eps)
tol = 1.0e-6 * h
atol = 1.0e-8
bottom = bc.get_bottom_boundary_of_box_as_function(domain, comm, atol=atol)
top = bc.get_top_boundary_of_box_as_function(domain, comm, atol=atol)

s = mf.solve_crack_profile(domain, eps, lambda x: np.logical_and(np.abs(x[1]) < tol, x[0] <= a + tol), comm)

lam = dlfx.fem.Constant(domain, le.get_lambda(args.E, args.nu))
mu = dlfx.fem.Constant(domain, le.get_mu(args.E, args.nu))
eta = dlfx.fem.Constant(domain, args.eta)
phaseFieldProblem = mf.StaticPhaseFieldProblem_eigenstrain(degradationFunction=pf.quadratic_degradation(),
                                                           psisurf=pf.psisurf_from_function, split="volumetric")

conduction = mf.ConductionProblem(domain, comm)
bcs_el = [conduction.dirichlet(-0.5 * dV, bottom), conduction.dirichlet(+0.5 * dV, top)]
degradation = mf.threshold_transport_degradation()

R_0 = 2.0 * L / (gamma * W)
R_J = mf.johnson_resistance(a, W, L, gamma)
rows = []
fdim = domain.topology.dim - 1
pp.write_meshoutputfile(domain, outputfile_xdmf_path, comm)
pp.write_field(domain, outputfile_xdmf_path, s, 0.0, comm)
for label, e in (("tension", +args.strain), ("compression", -args.strain)):

    def make_bcs(V, e=e):
        bcs = []
        for where, uy in ((bottom, -e * L), (top, +e * L)):
            facets = dlfx.mesh.locate_entities_boundary(domain, fdim, where)
            dofs = dlfx.fem.locate_dofs_topological(V, fdim, facets)
            bcs.append(dlfx.fem.dirichletbc(np.array([0.0, uy], dtype=dlfx.default_scalar_type), dofs, V))
        return bcs

    u, V, iters = mfc.solve_displacement(domain, comm, phaseFieldProblem, s, lam, mu, eta, make_bcs)
    # crack mouth opening: jump of u_y across the crack at the edge x = 0, measured outside the band
    u_y = u.sub(1).collapse()
    v = mf.evaluate_at_points(u_y, np.array([[0.0, -10.0 * eps], [0.0, 10.0 * eps]]), comm)
    cmod = v[1] - v[0] - e * 20.0 * eps
    for anisotropic in (True, False):
        for kappa in [None] + list(args.kappa):
            K = mf.conductivity_tensor(gamma, 2, s=s, degradation=degradation, anisotropic=anisotropic,
                                       u=u, closure_kappa=kappa)
            conduction.solve(K, bcs_el)
            R = conduction.resistance_between_electrodes(K, dV)
            rows.append({"load": label, "strain": e, "newton_iterations": iters, "cmod": cmod,
                         "anisotropic": anisotropic, "kappa": kappa, "R": R,
                         "R_over_R0": R / R_0, "crack_signal": (R - R_0) / (R_J - R_0)})
    u.name = "u_" + label
    pp.write_vector_field(domain, outputfile_xdmf_path, u, 0.0, comm)

if rank == 0:
    print(f"\nR_0 (uncracked) = {R_0:.5f}, R_Johnson (a = {a:g}) = {R_J:.5f}")
    print("crack signal = (R - R_0)/(R_Johnson - R_0): 1 = crack fully visible, 0 = crack invisible")
    print("{:<12s} {:>11s} {:>6s} {:>6s} {:>10s} {:>13s}".format("load", "CMOD", "aniso", "kappa", "R", "crack signal"))
    for r in rows:
        print("{:<12s} {:>+11.3e} {:>6s} {:>6s} {:>10.5f} {:>13.4f}".format(
            r["load"], r["cmod"], "yes" if r["anisotropic"] else "no", "-" if r["kappa"] is None else f"{r['kappa']:g}", r["R"], r["crack_signal"]))


def get(load, aniso, kappa):
    return next(r for r in rows if r["load"] == load and r["anisotropic"] == aniso and r["kappa"] == kappa)


checks = mfc.Checks(rank)
for aniso in (True, False):
    tag = "aniso" if aniso else "iso"
    R_open = get("tension", aniso, None)["R"]
    # a few elements at the crack tip are under compression across the band also in tension
    checks.add(f"{tag}: open crack, kappa = 1 changes R by < 1e-4", get("tension", aniso, 1.0)["R"], R_open, 1.0e-4)
    checks.add(f"{tag}: closed crack, kappa = 1 -> uncracked strip", get("compression", aniso, 1.0)["R"], R_0, 1.0e-4)
    checks.add(f"{tag}: closed crack, kappa = 0 -> as open", get("compression", aniso, 0.0)["R"], R_open, 1.0e-8)
checks.add("aniso: open crack against Johnson", get("tension", True, None)["R"], R_J, 1.0e-2)
checks.add("crack opens in tension (CMOD > 0)", float(get("tension", True, None)["cmod"] > 0.0), 1.0, 0.0, absolute=True)
checks.report()
mfc.write_json(os.path.join(mfc.results_dir(script_path), script_name_without_extension + ".json"),
               {"parameters": vars(args), "R_uncracked": R_0, "R_johnson": R_J, "rows": rows,
                "checks": checks.rows, "all_passed": checks.all_passed()}, rank)
if not checks.all_passed():
    raise SystemExit(1)
