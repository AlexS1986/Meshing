"""
078 / case 04 -- thermo-mechanical coupling: residual stress from a thermal eigenstrain, checked
against closed-form results (no crack, s = 1).

(a) Bar clamped at both ends, cooled by dT: sigma_xx = -E alpha dT / (1 - nu) (plane strain,
    sides free). Checks thermal_eigenstrain() including the plane-strain factor (1 + nu).
(b) Symmetric laminate 316L | 17-4 PH | 316L, free on all sides, cooled by dT. The mismatch of the
    thermal expansion coefficients leaves tension in the 316L and compression in the 17-4 PH:
        sigma_i = E'_i (e - (1 + nu) alpha_i dT),  E' = E/(1 - nu^2),
        e = sum(h_i E'_i (1 + nu) alpha_i dT) / sum(h_i E'_i)
    (uniform axial strain e, no bending because of the symmetry, away from the free ends).

Units: mm, MPa, K. Material data are handbook values for orientation (316L: E = 193 GPa,
alpha = 16.5e-6/K; 17-4 PH: E = 197 GPa, alpha = 11.0e-6/K), not measured values of the CRC.
dT is an effective difference to the stress-free temperature and only sets the scale.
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

parser = argparse.ArgumentParser(description="078 case 04: thermal residual stress")
parser.add_argument("--dT", type=float, default=-300.0, help="temperature change (K), negative = cooling")
parser.add_argument("--nu", type=float, default=0.3)
parser.add_argument("--E_316L", type=float, default=193.0e3)
parser.add_argument("--E_174PH", type=float, default=197.0e3)
parser.add_argument("--alpha_316L", type=float, default=16.5e-6)
parser.add_argument("--alpha_174PH", type=float, default=11.0e-6)
parser.add_argument("--h", type=float, default=0.125, help="element size (mm)")
args = parser.parse_args()

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0]
outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(mfc.results_dir(script_path), script_name_without_extension)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)
checks = mfc.Checks(rank)
results = {"parameters": vars(args)}
nu, dT = args.nu, args.dT


def clamp(V, where_dofs_fn, component, value=0.0):
    """Dirichlet condition on one displacement component at the dofs selected geometrically."""
    Vc, _ = V.sub(component).collapse()
    dofs = dlfx.fem.locate_dofs_geometrical((V.sub(component), Vc), where_dofs_fn)
    zero = dlfx.fem.Function(Vc)
    zero.x.array[:] = value
    return dlfx.fem.dirichletbc(zero, dofs, V.sub(component))


# (a) clamped bar -----------------------------------------------------------------------------
Lb, Hb = 10.0, 1.0
domain = dlfx.mesh.create_rectangle(comm, [np.array([0.0, 0.0]), np.array([Lb, Hb])],
                                    [int(round(Lb / args.h)), int(round(Hb / args.h))], cell_type=dlfx.mesh.CellType.triangle)
E, alpha_T = args.E_316L, args.alpha_316L
lam = dlfx.fem.Constant(domain, le.get_lambda(E, nu))
mu = dlfx.fem.Constant(domain, le.get_mu(E, nu))
eta = dlfx.fem.Constant(domain, 0.0)
dtheta = dlfx.fem.Constant(domain, dT)
eps0 = mf.thermal_eigenstrain(alpha_T, dtheta, 2, lam=lam, mu=mu)
problem = mf.StaticPhaseFieldProblem_eigenstrain(pf.quadratic_degradation(), pf.psisurf_from_function, eps0=eps0, split="volumetric")
s_intact = dlfx.fem.Constant(domain, 1.0)
tol = 1.0e-8


def bcs_bar(V):
    return [clamp(V, lambda x: np.isclose(x[0], 0.0, atol=tol), 0), clamp(V, lambda x: np.isclose(x[0], Lb, atol=tol), 0),
            clamp(V, lambda x: np.isclose(x[1], 0.0, atol=tol), 1)]


u, V, iters = mfc.solve_displacement(domain, comm, problem, s_intact, lam, mu, eta, bcs_bar)
sig = problem.sigma_undegraded(u, lam, mu)
one = dlfx.fem.Constant(domain, 1.0)
sxx = mfc.region_average(sig[0, 0], one, domain, comm)
syy = mfc.region_average(sig[1, 1], one, domain, comm)
sxx_exact = -E * alpha_T * dT / (1.0 - nu)
checks.add("(a) clamped bar, sigma_xx = -E alpha dT/(1 - nu)  [MPa]", sxx, sxx_exact, 1.0e-8)
checks.add("(a) clamped bar, sigma_yy = 0  [MPa]", syy, 0.0, 1.0e-6 * abs(sxx_exact), absolute=True)
results["a"] = {"sigma_xx": sxx, "sigma_xx_exact": sxx_exact, "sigma_yy": syy, "newton_iterations": iters}

# (b) symmetric laminate ----------------------------------------------------------------------
Ll, h_out, h_in = 20.0, 1.0, 2.0
Hl = 2.0 * h_out + h_in
domain = dlfx.mesh.create_rectangle(comm, [np.array([0.0, 0.0]), np.array([Ll, Hl])],
                                    [int(round(Ll / args.h)), int(round(Hl / args.h))], cell_type=dlfx.mesh.CellType.triangle)
x = ufl.SpatialCoordinate(domain)
inner_layer = ufl.conditional(ufl.And(ufl.gt(x[1], h_out), ufl.lt(x[1], h_out + h_in)), 1.0, 0.0)   # 17-4 PH
E_f = args.E_316L + (args.E_174PH - args.E_316L) * inner_layer
alpha_f = args.alpha_316L + (args.alpha_174PH - args.alpha_316L) * inner_layer
lam = E_f * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
mu = E_f / (2.0 * (1.0 + nu))
eta = dlfx.fem.Constant(domain, 0.0)
dtheta = dlfx.fem.Constant(domain, dT)
eps0 = mf.thermal_eigenstrain(alpha_f, dtheta, 2, lam=lam, mu=mu)
problem = mf.StaticPhaseFieldProblem_eigenstrain(pf.quadratic_degradation(), pf.psisurf_from_function, eps0=eps0, split="volumetric")
s_intact = dlfx.fem.Constant(domain, 1.0)


def bcs_laminate(V):   # symmetry lines only, the laminate is free
    return [clamp(V, lambda x: np.isclose(x[0], 0.5 * Ll, atol=tol), 0), clamp(V, lambda x: np.isclose(x[1], 0.5 * Hl, atol=tol), 1)]


u, V, iters = mfc.solve_displacement(domain, comm, problem, s_intact, lam, mu, eta, bcs_laminate)
sig = problem.sigma_undegraded(u, lam, mu)
centre = ufl.conditional(ufl.lt(abs(x[0] - 0.5 * Ll), 1.0), 1.0, 0.0)
s_in = mfc.region_average(sig[0, 0], centre * inner_layer, domain, comm)
s_out = mfc.region_average(sig[0, 0], centre * (1.0 - inner_layer), domain, comm)
Ep_out, Ep_in = args.E_316L / (1.0 - nu ** 2), args.E_174PH / (1.0 - nu ** 2)
e = (2.0 * h_out * Ep_out * (1.0 + nu) * args.alpha_316L + h_in * Ep_in * (1.0 + nu) * args.alpha_174PH) * dT / (2.0 * h_out * Ep_out + h_in * Ep_in)
s_out_exact = Ep_out * (e - (1.0 + nu) * args.alpha_316L * dT)
s_in_exact = Ep_in * (e - (1.0 + nu) * args.alpha_174PH * dT)
checks.add("(b) laminate, sigma_xx in 316L (outer layers)  [MPa]", s_out, s_out_exact, 1.0e-3)
checks.add("(b) laminate, sigma_xx in 17-4 PH (inner layer)  [MPa]", s_in, s_in_exact, 1.0e-3)
checks.add("(b) laminate, axial force balance  [MPa mm]", 2.0 * h_out * s_out + h_in * s_in, 0.0, 1.0e-3 * abs(s_out_exact) * Hl, absolute=True)
results["b"] = {"sigma_316L": s_out, "sigma_316L_exact": s_out_exact, "sigma_174PH": s_in, "sigma_174PH_exact": s_in_exact,
                "mismatch_strain": (1.0 + nu) * (args.alpha_316L - args.alpha_174PH) * dT}

# stress field of the laminate for the output
TEN = dlfx.fem.functionspace(domain, ("DP", 0, (2, 2)))
sig_out = dlfx.fem.Function(TEN, name="sigma_residual")
sig_out.interpolate(dlfx.fem.Expression(sig, TEN.element.interpolation_points()))
pp.write_meshoutputfile(domain, outputfile_xdmf_path, comm)
pp.write_vector_field(domain, outputfile_xdmf_path, u, 0.0, comm)
pp.write_tensor_fields(domain, comm, [sig_out], ["sigma_residual"], outputfile_xdmf_path, 0.0)

checks.report()
results["checks"] = checks.rows
results["all_passed"] = checks.all_passed()
mfc.write_json(os.path.join(mfc.results_dir(script_path), script_name_without_extension + ".json"), results, rank)
if not checks.all_passed():
    raise SystemExit(1)
