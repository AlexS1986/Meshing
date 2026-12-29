"""
078 / case 07 -- graded 316L / 17-4 PH bar under tension: plastic strain -> resistivity ->
segment-wise read-out. A numerical counterpart of the interrupted tensile tests of C04
(description of 30.10.2026, Fig. 1b: resistivity of eight 1 mm segments along the gauge length
at total strains of 0.2, 0.5, 1.0 and 1.5 %).

Bar [0, 10] x [0, 2] mm, plane strain. 316L for x < 3 mm, linear transition over 4 mm, 17-4 PH for
x > 7 mm (yield stress and resistivity graded, same elastic constants). J2 plasticity with linear
hardening (alex.plasticity, StaticPhaseFieldProblem_plasticity_noll with the phase field held
at s = 1), monolithic solution with adaptive time stepping as in 077.

After every step the potential is solved with
    rho = rho_0(x) * (1 + c_p * alpha)                 material part (alpha = accumulated plastic strain)
    gamma_ref = gamma * (I - 2 eps_p)                  geometric part of the permanent deformation
and the apparent resistivity of the eight segments is evaluated from nine potential probes.

All material data are PLACEHOLDERS for orientation (yield stress, hardening, c_p). The resistivities
0.73 and 0.97 Ohm mm^2/m are read from Fig. 1b of the C04 description. Nothing is calibrated.

Checks: the read-out equals the segment average of the local resistivity (series connection), the
plastic strain is confined to the 316L and the transition zone, the stress level is plausible.
"""
import argparse
import os
import sys

import numpy as np
import ufl
import basix
import dolfinx as dlfx
from mpi4py import MPI

import alex.os
import alex.util
import alex.phasefield as pf
import alex.plasticity
import alex.boundaryconditions as bc
import alex.postprocessing as pp
import alex.solution as sol
import alex.linearelastic as le
import alex.multiphysics as mf

import mf_common as mfc

parser = argparse.ArgumentParser(description="078 case 07: graded bar, plastic strain and resistivity")
parser.add_argument("--L", type=float, default=10.0, help="gauge length (mm)")
parser.add_argument("--H", type=float, default=2.0, help="height (mm)")
parser.add_argument("--h", type=float, default=0.125, help="element size (mm)")
parser.add_argument("--transition", type=float, default=4.0, help="width of the transition zone (mm), 3 to 5 mm in [Hoff25]")
parser.add_argument("--E", type=float, default=190.0e3, help="MPa, placeholder")
parser.add_argument("--nu", type=float, default=0.3)
parser.add_argument("--sigy_316L", type=float, default=300.0, help="MPa, placeholder")
parser.add_argument("--sigy_174PH", type=float, default=800.0, help="MPa, placeholder")
parser.add_argument("--hard", type=float, default=2000.0, help="linear hardening modulus (MPa), placeholder")
parser.add_argument("--rho_316L", type=float, default=0.73, help="Ohm mm^2/m, Fig. 1b of the C04 description")
parser.add_argument("--rho_174PH", type=float, default=0.97, help="Ohm mm^2/m, Fig. 1b of the C04 description")
parser.add_argument("--c_p", type=float, default=1.0, help="rho = rho_0 (1 + c_p alpha), placeholder")
parser.add_argument("--strain_end", type=float, default=0.015, help="total strain at the end")
parser.add_argument("--interruptions", type=float, nargs="+", default=[0.002, 0.005, 0.010, 0.015])
args = parser.parse_args()

# This case is in MPa and mm. Nodal forces are of the order sigma_y * h = 40 N/mm, so the residual
# cannot fall below about 1e-10 (round-off) and the default absolute tolerance of the Newton solver
# (1e-10, chosen for the normalised problems) is never reached: the iteration stalls at 1.05e-10
# and the time step is halved for ever. alex.solution reads the tolerance from the environment.
os.environ.setdefault("NEWTON_ATOL", "1e-7")

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0]
res_dir = mfc.results_dir(script_path)
logfile_path = alex.os.logfile_full_path(res_dir, script_name_without_extension)
outputfile_graph_path = alex.os.outputfile_graph_full_path(res_dir, script_name_without_extension)
outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(res_dir, script_name_without_extension)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)
if rank == 0:
    alex.util.print_dolfinx_version()

L, H = args.L, args.H
domain = dlfx.mesh.create_rectangle(comm, [np.array([0.0, 0.0]), np.array([L, H])],
                                    [int(round(L / args.h)), int(round(H / args.h))], cell_type=dlfx.mesh.CellType.triangle)
dim = domain.topology.dim
x = ufl.SpatialCoordinate(domain)

# Simulation parameters ####
dt_global = dlfx.fem.Constant(domain, 0.005)
t_global = dlfx.fem.Constant(domain, 0.0)           # t = 1 is the end strain
trestart_global = dlfx.fem.Constant(domain, 0.0)
dt_max = dlfx.fem.Constant(domain, 0.01)
Tend = 1.0 + 1.5 * dt_max.value                     # the load of a step belongs to its start time: run past t = 1

# graded material: xi = 0 in the 316L, 1 in the 17-4 PH
x_c, w_t = 0.5 * L, args.transition
xi = ufl.max_value(ufl.min_value((x[0] - (x_c - 0.5 * w_t)) / w_t, 1.0), 0.0)
sig_y = args.sigy_316L + (args.sigy_174PH - args.sigy_316L) * xi
hard = args.hard
rho_0 = args.rho_316L + (args.rho_174PH - args.rho_316L) * xi

la = dlfx.fem.Constant(domain, le.get_lambda(args.E, args.nu))
mu = dlfx.fem.Constant(domain, le.get_mu(args.E, args.nu))
eta = dlfx.fem.Constant(domain, 1.0e-5)
epsilon = dlfx.fem.Constant(domain, 0.5)
gc = dlfx.fem.Constant(domain, 1.0e3)                # no fracture in this case, s is held at 1 (see get_bcs)
Mob = dlfx.fem.Constant(domain, 1000.0)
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

deg_quad = 1
_, alpha_n, alpha_tmp, e_p_11_n, e_p_22_n, e_p_12_n, e_p_33_n, e_p_11_n_tmp, e_p_22_n_tmp, e_p_12_n_tmp, e_p_33_n_tmp = \
    alex.plasticity.define_internal_state_variables_basix_2D(domain, deg_quad, quad_scheme="default")
dx = alex.plasticity.define_custom_integration_measure_that_matches_quadrature_degree_and_scheme(domain, deg_quad, "default")
quadrature_points, cells = alex.plasticity.get_quadraturepoints_and_cells_for_inter_polation_at_gauss_points(domain, deg_quad)

tdim = domain.topology.dim
fdim = tdim - 1
domain.topology.create_connectivity(fdim, tdim)

e_p_n_3D = ufl.as_tensor([[e_p_11_n, e_p_12_n, 0.0],
                          [e_p_12_n, e_p_22_n, 0.0],
                          [0.0, 0.0, e_p_33_n]])
phaseFieldProblem = pf.StaticPhaseFieldProblem_plasticity_noll(degradationFunction=pf.cubic_degradation(beta=0.2),
                                                               psisurf=pf.psisurf_from_function, dx=dx, sig_y=sig_y, hard=hard,
                                                               alpha_n=alpha_n, e_p_n=e_p_n_3D)

# multifunctional extension: conduction with the internal variables of the plasticity ####
conduction = mf.ConductionProblem(domain, comm, dx=dx)
atol = 1.0e-8 * L
left = bc.get_left_boundary_of_box_as_function(domain, comm, atol=atol)
right = bc.get_right_boundary_of_box_as_function(domain, comm, atol=atol)
bottom = bc.get_bottom_boundary_of_box_as_function(domain, comm, atol=atol)
dV = 1.0
bcs_el = [conduction.dirichlet(0.0, left), conduction.dirichlet(dV, right)]
eps_p_2D = ufl.as_tensor([[e_p_11_n, e_p_12_n], [e_p_12_n, e_p_22_n]])
rho_material = rho_0 * mf.resistivity_factor_plastic(alpha_n, args.c_p)
gamma_material = (1.0 / rho_material) * ufl.Identity(2)                    # material part only
gamma_geometry = (1.0 / rho_0) * (ufl.Identity(2) - 2.0 * eps_p_2D)       # geometric part only
gamma_both = (1.0 / rho_material) * (ufl.Identity(2) - 2.0 * eps_p_2D)    # both
probes_x = np.arange(1.0, 9.0 + 1e-9, 1.0)                                # nine probes, eight 1 mm segments
probes = np.column_stack((probes_x, np.full_like(probes_x, H)))
segments = list(zip(probes_x[:-1], probes_x[1:]))


def read_out(gamma_tensor):
    conduction.solve(gamma_tensor, bcs_el)
    R = conduction.resistance_between_electrodes(gamma_tensor, dV)
    R_seg = mf.segment_resistances(conduction.phi, probes, dV / R, comm)
    return R, mf.apparent_resistivity(R_seg, np.diff(probes_x), H)


def segment_average(expr):
    return np.array([mfc.region_average(expr, ufl.conditional(ufl.And(ufl.gt(x[0], a), ufl.lt(x[0], b)), 1.0, 0.0), domain, comm, dx=dx)
                     for a, b in segments])


timer = dlfx.common.Timer()
records = []
pending = sorted(args.interruptions)


def before_first_time_step():
    timer.start()
    w.sub(1).x.array[:] = np.ones_like(w.sub(1).x.array[:])
    wm1.sub(1).x.array[:] = np.ones_like(wm1.sub(1).x.array[:])
    wrestart.x.array[:] = wm1.x.array[:]
    if rank == 0:
        sol.prepare_newton_logfile(logfile_path)
        pp.prepare_graphs_output_file(outputfile_graph_path)
    pp.write_meshoutputfile(domain, outputfile_xdmf_path, comm)
    R, rho_app = read_out(gamma_both)
    records.append({"strain_total": 0.0, "stress": 0.0, "R": R, "rho_app_both": rho_app.tolist(),
                    "rho_app_material": rho_app.tolist(), "rho_app_geometry": rho_app.tolist(),
                    "alpha_segment": [0.0] * len(segments), "rho_segment_average": segment_average(rho_material).tolist()})


def before_each_time_step(t, dt):
    if dt < 1.0e-9:
        raise RuntimeError(f"time step collapsed (dt = {dt:.3e} at t = {t:.6f})")


def get_residuum_and_gateaux(delta_t: dlfx.fem.Constant):
    return phaseFieldProblem.prep_newton(w=w, wm1=wm1, dw=dw, ddw=ddw, lam=la, mu=mu, Gc=gc, epsilon=epsilon, eta=eta,
                                         iMob=iMob, delta_t=delta_t)


def all(x):
    return np.full_like(x[0], True)


allfacets = dlfx.mesh.locate_entities(domain, fdim, all)
all_sdofs = dlfx.fem.locate_dofs_topological(W.sub(1), fdim, allfacets)
bc_s_intact = dlfx.fem.dirichletbc(1.0, all_sdofs, W.sub(1))     # no fracture: phase field held at 1


def get_bcs(t):
    u_end = min(float(t), 1.0) * args.strain_end * L
    bcs = [bc.define_dirichlet_bc_from_value(domain, 0.0, 0, left, W, 0),
           bc.define_dirichlet_bc_from_value(domain, u_end, 0, right, W, 0),
           bc.define_dirichlet_bc_from_value(domain, 0.0, 1, bottom, W, 0),
           bc_s_intact]
    return bcs


n = ufl.FacetNormal(domain)
right_surface_tag = 9
right_surface_tags = pp.tag_part_of_boundary(domain, right, right_surface_tag)
ds_right_tagged = ufl.Measure('ds', domain=domain, subdomain_data=right_surface_tags)
TEN = dlfx.fem.functionspace(domain, ("DP", deg_quad - 1, (dim, dim)))
S0 = dlfx.fem.functionspace(domain, ("DP", 0))
success_timestep_counter = dlfx.fem.Constant(domain, 0.0)


def after_timestep_success(t, dt, iters):
    sigma = phaseFieldProblem.sigma_degraded(u, s, la, mu, eta)
    sigma_interpolated = dlfx.fem.Function(TEN)
    sigma_interpolated.interpolate(dlfx.fem.Expression(sigma, TEN.element.interpolation_points()))
    Rx_right, Ry_right = pp.reaction_force(sigma_interpolated, n=n, ds=ds_right_tagged(right_surface_tag), comm=comm)

    alex.plasticity.update_e_p_n_and_alpha_arrays_2D(u, e_p_11_n_tmp, e_p_22_n_tmp, e_p_12_n_tmp, e_p_33_n_tmp,
                                                     e_p_11_n, e_p_22_n, e_p_12_n, e_p_33_n,
                                                     alpha_tmp, alpha_n, domain, cells, quadrature_points, sig_y, hard, mu)

    strain_total = min(float(t), 1.0) * args.strain_end
    stress = float(Rx_right) / H
    R, rho_app = read_out(gamma_both)
    if rank == 0:
        sol.write_to_newton_logfile(logfile_path, t, dt, iters)
        pp.write_to_graphs_output_file(outputfile_graph_path, strain_total, stress, R, *rho_app)

    # interruption reached (first step at or beyond the interruption strain)
    while pending and strain_total >= pending[0] - 1.0e-9:
        target = pending.pop(0)
        _, rho_mat = read_out(gamma_material)
        _, rho_geo = read_out(gamma_geometry)
        records.append({"strain_total": strain_total, "strain_target": target, "stress": stress, "R": R,
                        "rho_app_both": rho_app.tolist(), "rho_app_material": rho_mat.tolist(), "rho_app_geometry": rho_geo.tolist(),
                        "alpha_segment": segment_average(alpha_n).tolist(),
                        "rho_segment_average": segment_average(rho_material).tolist()})
        alpha_out = dlfx.fem.Function(S0, name="alpha")
        alpha_out.x.array[:] = alex.plasticity.interpolate_quadrature(domain, cells, quadrature_points, alpha_n)[:len(alpha_out.x.array)]
        pp.write_phasefield_mixed_solution(domain, outputfile_xdmf_path, w, strain_total, comm)
        pp.write_field(domain, outputfile_xdmf_path, conduction.phi, strain_total, comm)
        pp.write_scalar_fields(domain, comm, [alpha_out], ["alpha"], outputfile_xdmf_path, strain_total)

    wm1.x.array[:] = w.x.array[:]
    wrestart.x.array[:] = w.x.array[:]
    success_timestep_counter.value = success_timestep_counter.value + 1.0


def after_timestep_restart(t, dt, iters):
    w.x.array[:] = wrestart.x.array[:]


def after_last_timestep():
    timer.stop()
    if rank == 0:
        runtime = timer.elapsed()
        sol.print_runtime(runtime)
        sol.write_runtime_to_newton_logfile(logfile_path, runtime)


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
    print_bool=False,
    t=t_global,
    dt_max=dt_max,
    trestart=trestart_global,
    # plastic steps need 5 to 10 Newton iterations. With the defaults (max 8, dt grows only below 4
    # iterations) the time step shrinks for good (note of 05.09.2026 in alex.solution).
    max_iters=25,
    min_iters=12,
)

# ---- report --------------------------------------------------------------------------------
centres = 0.5 * (probes_x[:-1] + probes_x[1:])
if rank == 0:
    print("\nApparent resistivity of the 1 mm segments (Ohm mm^2/m), material + geometry")
    print("segment centre (mm)   " + " ".join(f"{c:7.1f}" for c in centres))
    for r in records:
        print(f"eps_t = {100 * r['strain_total']:5.2f} %       " + " ".join(f"{v:7.4f}" for v in r["rho_app_both"]) + f"   stress {r['stress']:6.1f} MPa")
    last, first = records[-1], records[0]
    print("\nAt the last interruption: change of the apparent resistivity against the initial state (%)")
    print("accumulated plastic strain (%)  " + " ".join(f"{100 * v:7.3f}" for v in last["alpha_segment"]))
    for key, label in (("rho_app_material", "material part (c_p alpha)     "), ("rho_app_geometry", "geometric part (permanent)    "),
                       ("rho_app_both", "both                          ")):
        print(label + "  " + " ".join(f"{100 * (a / b - 1):7.3f}" for a, b in zip(last[key], first["rho_app_both"])))

checks = mfc.Checks(rank)
last, first = records[-1], records[0]
for i in range(len(segments)):
    # the probes sit on the surface and the plastic strain varies a little over the height in the
    # transition zone, so the read-out differs from the section average by a few 0.1 %
    checks.add(f"segment {i + 1}: material read-out = segment average of rho", last["rho_app_material"][i], last["rho_segment_average"][i], 5.0e-3)
alpha_seg = np.array(last["alpha_segment"])
checks.add("no plastic strain in the 17-4 PH segments (7 and 8)", float(alpha_seg[6:].max()), 0.0, 1.0e-6, absolute=True)
checks.add("plastic strain in the 316L segments (1 and 2) > total strain", float(alpha_seg[:2].min() > args.strain_end), 1.0, 0.0, absolute=True)
checks.add("stress at the end between sigma_y(316L) and 1.6 sigma_y(316L)", float(args.sigy_316L < last["stress"] < 1.6 * args.sigy_316L), 1.0, 0.0, absolute=True)
checks.add("all interruptions recorded", len(records) - 1, len(args.interruptions), 0.0, absolute=True)
checks.report()
mfc.write_json(os.path.join(res_dir, script_name_without_extension + ".json"),
               {"parameters": vars(args), "segment_centres_mm": centres.tolist(), "records": records,
                "checks": checks.rows, "all_passed": checks.all_passed()}, rank)
if not checks.all_passed():
    raise SystemExit(1)
