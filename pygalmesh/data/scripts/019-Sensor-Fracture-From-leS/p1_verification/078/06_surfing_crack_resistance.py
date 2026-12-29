"""
078 / case 06 -- "material as a sensor": a crack is driven through a strip with the surfing
boundary condition (as in the numerical experiments of the group, e.g. 036), and the electrical
resistance of the strip is read out after every converged step.

Strip [0, W] x [-L, L], initial crack of length a0 on y = 0, K_I displacement field on the
boundary with the tip moving at the speed v. Electrodes at y = -L and y = +L (current across the
crack plane), threshold function, anisotropic.

Compared after every step:
  x_tip    position of the crack tip from the phase field: largest x with s < 0.05
           (x_ct, the tracker of the group with s < 0.005, is written as well. With the viscous
           regularisation s stays at 0.01 to 0.03 on a fresh crack, so x_ct lags behind.)
  a_gamma  crack length from the crack surface functional, int gamma(s, grad s) dx / (1 + h/(4 eps))
  a_el     crack length that the measured resistance implies (inverse of Johnson's formula)
The sensor is right if a_el grows as x_tip grows (slope 1). A constant offset is expected: the
phase field of a growing AT2 crack falls off gradually ahead of the tip, and the conductivity
threshold (s between 0.3 and 0.5) lies about 1.5 to 2.5 epsilon ahead of the point s = 0.05.
Also reported: J-integral on the outer boundary (should equal the numerical crack resistance
J_c (1 + h/(4 epsilon)) during steady growth) and the potential drop at the crack mouth.

Normalised: lambda = mu = 1, J_c = 1, gamma = 1.
"""
import argparse
import math
import os
import sys

import numpy as np
import ufl
import basix
import dolfinx as dlfx
from mpi4py import MPI
from petsc4py import PETSc as petsc

import alex.os
import alex.util
import alex.phasefield as pf
import alex.boundaryconditions as bc
import alex.postprocessing as pp
import alex.solution as sol
import alex.linearelastic
import alex.multiphysics as mf

import mf_common as mfc

parser = argparse.ArgumentParser(description="078 case 06: surfing crack with resistance read-out")
parser.add_argument("--W", type=float, default=4.0)
parser.add_argument("--L", type=float, default=6.0)
parser.add_argument("--a0", type=float, default=1.0, help="initial crack length")
parser.add_argument("--a_end", type=float, default=2.5, help="position of the K-field tip at the end")
parser.add_argument("--eps", type=float, default=0.1, help="phase-field length epsilon")
parser.add_argument("--h_ratio", type=float, default=2.0, help="epsilon / h")
parser.add_argument("--gc", type=float, default=1.0)
parser.add_argument("--lam", type=float, default=1.0)
parser.add_argument("--mu", type=float, default=1.0)
parser.add_argument("--eta", type=float, default=1.0e-5)
parser.add_argument("--mob", type=float, default=1000.0)
parser.add_argument("--overload", type=float, default=1.5, help="K1^2/E' divided by J_c")
parser.add_argument("--v", type=float, default=1.0, help="speed of the K-field tip")
parser.add_argument("--dt_max", type=float, default=0.01)
parser.add_argument("--dt_min", type=float, default=1.0e-9)
parser.add_argument("--split", type=str, default="none", choices=["none", "volumetric"])
parser.add_argument("--eta_e", type=float, default=1.0e-8)
parser.add_argument("--tag", type=str, default="")
args = parser.parse_args()

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0] + args.tag
res_dir = mfc.results_dir(script_path)
logfile_path = alex.os.logfile_full_path(res_dir, script_name_without_extension)
outputfile_graph_path = alex.os.outputfile_graph_full_path(res_dir, script_name_without_extension)
outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(res_dir, script_name_without_extension)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)
if rank == 0:
    alex.util.print_dolfinx_version()

W_strip, L_strip = args.W, args.L
h = args.eps / args.h_ratio
domain = mfc.graded_strip_mesh(comm, W_strip, L_strip, h_min=h, h_max=5.0 * args.eps, y_fine=8.0 * args.eps)
dim = domain.topology.dim
x_min_all, x_max_all, y_min_all, y_max_all, z_min_all, z_max_all = pp.compute_bounding_box(comm, domain)
if rank == 0:
    pp.print_bounding_box(rank, x_min_all, x_max_all, y_min_all, y_max_all, z_min_all, z_max_all)
    print(f"cells: {domain.topology.index_map(2).size_global}, h = {h:g}, epsilon/h = {args.h_ratio:g}", flush=True)

# Simulation parameters ####
dt_start = 0.001
dt_global = dlfx.fem.Constant(domain, dt_start)
t_global = dlfx.fem.Constant(domain, 0.0)
trestart_global = dlfx.fem.Constant(domain, 0.0)
dt_max = dlfx.fem.Constant(domain, args.dt_max)
Tend = (args.a_end - args.a0) / args.v

la = dlfx.fem.Constant(domain, args.lam)
mu = dlfx.fem.Constant(domain, args.mu)
gc = dlfx.fem.Constant(domain, args.gc)
eta = dlfx.fem.Constant(domain, args.eta)
epsilon = dlfx.fem.Constant(domain, args.eps)
Mob = dlfx.fem.Constant(domain, args.mob)
iMob = dlfx.fem.Constant(domain, 1.0 / Mob.value)

# Function space and FE functions ########################################################
Ve = basix.ufl.element("P", domain.basix_cell(), 1, shape=(domain.geometry.dim,))
Se = basix.ufl.element("P", domain.basix_cell(), 1, shape=())
W = dlfx.fem.functionspace(domain, basix.ufl.mixed_element([Ve, Se]))

w = dlfx.fem.Function(W)
u, s = w.split()
wrestart = dlfx.fem.Function(W)
wm1 = dlfx.fem.Function(W)
dw = ufl.TestFunction(W)
ddw = ufl.TrialFunction(W)

# load: K_I field with G = overload * J_c (plane strain)
nu = alex.linearelastic.get_nu(lam=args.lam, mu=args.mu)
E_mod = alex.linearelastic.get_emod(lam=args.lam, mu=args.mu)
E_prime = E_mod / (1.0 - nu ** 2)
K1 = dlfx.fem.Constant(domain, math.sqrt(args.overload * args.gc * E_prime))
Gc_num = args.gc * (1.0 + h / (4.0 * args.eps))        # numerical crack resistance of the AT2 model with linear elements

# initial crack
tdim = domain.topology.dim
fdim = tdim - 1
domain.topology.create_connectivity(fdim, tdim)


def crack(x):
    return np.logical_and(np.isclose(x[1], 0.0, atol=0.01 * h), x[0] < args.a0 + 0.01 * h)


crackfacets = dlfx.mesh.locate_entities(domain, fdim, crack)
crackdofs = dlfx.fem.locate_dofs_topological(W.sub(1), fdim, crackfacets)
bccrack = dlfx.fem.dirichletbc(0.0, crackdofs, W.sub(1))

phaseFieldProblem = mf.StaticPhaseFieldProblem_eigenstrain(degradationFunction=pf.quadratic_degradation(),
                                                           psisurf=pf.psisurf,
                                                           split=False if args.split == "none" else args.split)

# multifunctional extension: conduction problem ####
conduction = mf.ConductionProblem(domain, comm)
dV = 1.0
bcs_el = [conduction.dirichlet(-0.5 * dV, bc.get_bottom_boundary_of_box_as_function(domain, comm, atol=1.0e-8)),
          conduction.dirichlet(+0.5 * dV, bc.get_top_boundary_of_box_as_function(domain, comm, atol=1.0e-8))]
u_w, s_w = ufl.split(w)
gamma_tensor = mf.conductivity_tensor(1.0, 2, s=s_w, degradation=mf.threshold_transport_degradation(),
                                      eta_e=args.eta_e, anisotropic=True)
R_0 = 2.0 * L_strip / W_strip
y_probe = 5.0 * args.eps
probes = np.array([[0.0, -y_probe], [0.0, y_probe]])

timer = dlfx.common.Timer()


def before_first_time_step():
    timer.start()
    w.sub(1).x.array[:] = np.ones_like(w.sub(1).x.array[:])
    wm1.sub(1).x.array[:] = np.ones_like(wm1.sub(1).x.array[:])
    wrestart.x.array[:] = wm1.x.array[:]
    if rank == 0:
        sol.prepare_newton_logfile(logfile_path)
        pp.prepare_graphs_output_file(outputfile_graph_path)
    pp.write_meshoutputfile(domain, outputfile_xdmf_path, comm)


def before_each_time_step(t, dt):
    if rank == 0:
        sol.print_time_and_dt(t, dt)
    if dt < args.dt_min:
        raise RuntimeError(f"time step collapsed (dt = {dt:.3e} at t = {t:.6f})")


def get_residuum_and_gateaux(delta_t: dlfx.fem.Constant):
    return phaseFieldProblem.prep_newton(w=w, wm1=wm1, dw=dw, ddw=ddw, lam=la, mu=mu, Gc=gc, epsilon=epsilon, eta=eta,
                                         iMob=iMob, delta_t=delta_t)


# setup tracking
S = dlfx.fem.functionspace(domain, Se)
s_zero_for_tracking_at_nodes = dlfx.fem.Function(S)
c = dlfx.fem.Constant(domain, petsc.ScalarType(1))
s_zero_for_tracking_at_nodes.interpolate(dlfx.fem.Expression(c, S.element.interpolation_points()))
n_owned_S = S.dofmap.index_map.size_local
S_coords = S.tabulate_dof_coordinates()[:n_owned_S]

atol = (x_max_all - x_min_all) * 0.000

# surfing BCs
xtip = np.array([0.0, 0.0, 0.0], dtype=dlfx.default_scalar_type)
xK1 = dlfx.fem.Constant(domain, xtip)
vcrack_const = dlfx.fem.Constant(domain, np.array([args.v, 0.0, 0.0], dtype=dlfx.default_scalar_type))
crack_start = dlfx.fem.Constant(domain, np.array([args.a0, 0.0, 0.0], dtype=dlfx.default_scalar_type))
w_D = dlfx.fem.Function(W)


def compute_surf_displacement():
    x = ufl.SpatialCoordinate(domain)
    xxK1 = crack_start + vcrack_const * t_global
    dx = x[0] - xxK1[0]
    dy = x[1] - xxK1[1]
    r = ufl.sqrt(ufl.inner(dx, dx) + ufl.inner(dy, dy))
    theta = ufl.atan2(dy, dx)
    u_x = K1 / (2.0 * mu * math.sqrt(2.0 * math.pi)) * ufl.sqrt(r) * (3.0 - 4.0 * nu - ufl.cos(theta)) * ufl.cos(0.5 * theta)
    u_y = K1 / (2.0 * mu * math.sqrt(2.0 * math.pi)) * ufl.sqrt(r) * (3.0 - 4.0 * nu - ufl.cos(theta)) * ufl.sin(0.5 * theta)
    return ufl.as_vector([u_x, u_y])


bc_expression = dlfx.fem.Expression(compute_surf_displacement(), W.sub(0).element.interpolation_points())
boundary_surfing_bc = bc.get_2D_boundary_of_box_as_function(domain, comm, atol=atol * 0.0, epsilon=epsilon.value)
facets_at_boundary = dlfx.mesh.locate_entities_boundary(domain, fdim, boundary_surfing_bc)
dofs_at_boundary = dlfx.fem.locate_dofs_topological(W.sub(0), fdim, facets_at_boundary)


def get_bcs(t):
    bcs = []
    xtip[0] = args.a0 + args.v * t
    xtip[1] = 0.0
    w_D.sub(0).interpolate(bc_expression)
    bc_surf: dlfx.fem.DirichletBC = dlfx.fem.dirichletbc(w_D, dofs_at_boundary)
    if abs(t) > sys.float_info.epsilon * 5:
        bcs.append(pf.irreversibility_bc(domain, W, wm1))
    bcs.append(bccrack)
    bcs.append(bc_surf)
    return bcs


n = ufl.FacetNormal(domain)
external_surface_tag = 5
external_surface_tags = pp.tag_part_of_boundary(domain, bc.get_boundary_of_box_as_function(domain, comm, atol=atol * 0.0), external_surface_tag)
ds = ufl.Measure('ds', domain=domain, subdomain_data=external_surface_tags)

success_timestep_counter = dlfx.fem.Constant(domain, 0.0)
postprocessing_interval = dlfx.fem.Constant(domain, 20.0)
TEN = dlfx.fem.functionspace(domain, ("DP", 0, (dim, dim)))
history = []


def after_timestep_success(t, dt, iters):
    if rank == 0:
        sol.write_to_newton_logfile(logfile_path, t, dt, iters)

    # J-integral on the outer boundary
    eshelby = phaseFieldProblem.getEshelby(w, eta, la, mu)
    eshelby_interpolated = dlfx.fem.Function(TEN)
    eshelby_interpolated.interpolate(dlfx.fem.Expression(eshelby, TEN.element.interpolation_points()))
    Jx, Jy = alex.linearelastic.get_J_2D(eshelby_interpolated, n, ds=ds(external_surface_tag), comm=comm)

    # crack tip from the phase field
    wm1.x.array[:] = w.x.array[:]
    wrestart.x.array[:] = w.x.array[:]
    s_zero_for_tracking_at_nodes.interpolate(s)
    max_x, max_y, min_x, min_y = pp.crack_bounding_box_2D(domain, pf.get_dynamic_crack_locator_function(wm1, s_zero_for_tracking_at_nodes), comm)
    x_ct = max_x
    s_nodes = s_zero_for_tracking_at_nodes.x.array[:n_owned_S]
    x_tip = comm.allreduce(np.max(S_coords[s_nodes < 0.05, 0], initial=-1.0), op=MPI.MAX)
    a_gamma = pf.get_surf_area(s, epsilon=epsilon, dx=ufl.dx, comm=comm) / (1.0 + h / (4.0 * args.eps))

    # electrical read-out on the converged state (one-way coupling)
    conduction.solve(gamma_tensor, bcs_el)
    R_el = conduction.resistance_between_electrodes(gamma_tensor, dV)
    a_el = mf.johnson_crack_length(R_el, W_strip, L_strip)
    v_probe = mf.evaluate_at_points(conduction.phi, probes, comm)
    pd_per_current = (v_probe[1] - v_probe[0]) * R_el / dV

    x_K = args.a0 + args.v * float(t)
    if rank == 0:
        print(f"K tip {x_K:.4f}  x_tip {x_tip:.4f}  a_gamma {a_gamma:.4f}  a_el {a_el:.4f}  R/R0 {R_el / R_0:.5f}  Jx {Jx:.4f}", flush=True)
        pp.write_to_graphs_output_file(outputfile_graph_path, t, x_K, x_tip, a_gamma, a_el, R_el, pd_per_current, Jx, x_ct)
    history.append((float(t), x_K, float(x_tip), float(a_gamma), a_el, R_el, pd_per_current, float(Jx), float(x_ct)))

    success_timestep_counter.value = success_timestep_counter.value + 1.0
    if not int(success_timestep_counter.value) % int(postprocessing_interval.value) == 0:
        return
    pp.write_phasefield_mixed_solution(domain, outputfile_xdmf_path, w, t, comm)
    pp.write_field(domain, outputfile_xdmf_path, conduction.phi, t, comm)


def after_timestep_restart(t, dt, iters):
    w.x.array[:] = wrestart.x.array[:]


def after_last_timestep():
    pp.write_phasefield_mixed_solution(domain, outputfile_xdmf_path, w, t_global.value, comm)
    pp.write_field(domain, outputfile_xdmf_path, conduction.phi, t_global.value, comm)
    timer.stop()
    if rank == 0:
        runtime = timer.elapsed()
        sol.print_runtime(runtime)
        sol.write_runtime_to_newton_logfile(logfile_path, runtime)
        pp.print_graphs_plot(outputfile_graph_path, res_dir, legend_labels=["x_K", "x_tip", "a_gamma", "a_el", "R", "PD/I", "Jx", "x_ct"],
                             filename=script_name_without_extension + "_graphs.png")


sol.solve_with_newton_adaptive_time_stepping(
    domain, w, Tend, dt_global,
    before_first_timestep_hook=before_first_time_step,
    after_last_timestep_hook=after_last_timestep,
    before_each_timestep_hook=before_each_time_step,
    get_residuum_and_gateaux=get_residuum_and_gateaux,
    get_bcs=get_bcs,
    after_timestep_restart_hook=after_timestep_restart,
    after_timestep_success_hook=after_timestep_success,
    comm=comm,
    print_bool=True,
    t=t_global,
    dt_max=dt_max,
    trestart=trestart_global,
)

# ---- evaluation --------------------------------------------------------------------------------
hist = np.array(history)
t, x_K, x_tip, a_gamma, a_el, R_el, pd, Jx, x_ct = hist.T
# steady growth: the tip has moved by more than 3 epsilon and is more than 10 epsilon from the far side
growth = np.logical_and(x_tip > args.a0 + 3.0 * args.eps, x_tip < W_strip - 10.0 * args.eps)
results = {"parameters": vars(args), "cells": int(domain.topology.index_map(2).size_global), "steps": int(len(t)),
           "Gc_num": Gc_num, "crack_growth": float(x_tip[-1] - args.a0), "steps_in_steady_growth": int(growth.sum()),
           "R_over_R0_start_end": [float(R_el[0] / R_0), float(R_el[-1] / R_0)]}
checks = mfc.Checks(rank)
checks.add("crack has grown by more than 10 epsilon", float(results["crack_growth"] > 10.0 * args.eps), 1.0, 0.0, absolute=True)
if growth.sum() > 5:
    off_tip = (a_el[growth] - x_tip[growth]) / args.eps
    off_gamma = (a_el[growth] - a_gamma[growth]) / args.eps
    slope_tip = float(np.polyfit(x_tip[growth], a_el[growth], 1)[0])
    slope_gamma = float(np.polyfit(a_gamma[growth], a_el[growth], 1)[0])
    pd_J = np.array([2.0 * float(mf.johnson_potential(0.0, y_probe, a, W_strip, 1.0 / W_strip)) for a in x_tip[growth]])
    results.update({
        "a_el_minus_x_tip_over_eps": {"mean": float(off_tip.mean()), "min": float(off_tip.min()), "max": float(off_tip.max())},
        "a_el_minus_a_gamma_over_eps": {"mean": float(off_gamma.mean()), "min": float(off_gamma.min()), "max": float(off_gamma.max())},
        "x_tip_minus_x_K_over_eps": float((x_tip[growth] - x_K[growth]).mean() / args.eps),
        "slope_a_el_vs_x_tip": slope_tip, "slope_a_el_vs_a_gamma": slope_gamma,
        "J_over_Gc_num": {"mean": float(Jx[growth].mean() / Gc_num), "min": float(Jx[growth].min() / Gc_num), "max": float(Jx[growth].max() / Gc_num)},
        "PD_over_Johnson_at_x_tip_minus_1": {"mean": float((pd[growth] / pd_J - 1.0).mean())}})
    checks.add("slope d(a_el)/d(x_tip) during steady growth", slope_tip, 1.0, 0.05)
    checks.add("offset (a_el - x_tip)/epsilon, mean in (0, 3)", float(off_tip.mean()), 1.5, 1.5, absolute=True)
    # x_tip is a node position (steps of h), so compare a_el with the straight line x_tip + mean offset
    rms = float(np.sqrt(np.mean((off_tip - off_tip.mean()) ** 2)))
    results["a_el_minus_x_tip_over_eps"]["rms_about_mean"] = rms
    checks.add("scatter of (a_el - x_tip)/epsilon about its mean (rms) < 0.25", rms, 0.0, 0.25, absolute=True)
    checks.add("J-integral / (J_c (1 + h/(4 eps))) during steady growth", results["J_over_Gc_num"]["mean"], 1.0, 0.1)
if rank == 0:
    print({k: v for k, v in results.items() if k != "parameters"})
checks.report()
results["checks"] = checks.rows
results["all_passed"] = checks.all_passed()
mfc.write_json(os.path.join(res_dir, script_name_without_extension + ".json"), results, rank)
if not checks.all_passed():
    raise SystemExit(1)
