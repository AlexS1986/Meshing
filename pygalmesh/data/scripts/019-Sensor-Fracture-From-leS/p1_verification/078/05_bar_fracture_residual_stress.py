"""
078 / case 05 -- residual stress and fracture: the 1D bar of study 077 with an eigenstrain,
monolithic phase-field solution with adaptive time stepping (the structure of the fracture
simulations of the group), plus the electrical read-out in after_timestep_success.

Bar [-1, 1] x [0, 1], u_y = 0 on all nodes, u_x = -/+ t at the ends, 100 x 1 triangles, weak zone
0.99 J_c around x = 0, cubic degradation (beta = 0.2), mu = 1, lambda = 0, epsilon = 0.1, M = 1000:
the elastic run [Eq J_c] of 077 (sigma* = 1.7227, eps* = 0.9666).

Run 1: no eigenstrain. Must reproduce 077 with the new class StaticPhaseFieldProblem_eigenstrain
       (--split none: the bar is in tension throughout, the energy is then the one of 077).
Run 2: uniaxial eigenstrain eps0 = e0 e_x (x) e_x with e0 < 0 (the bar wants to shrink but is held:
       tensile residual stress sigma_res = -2 mu e0 before loading). The elastic strain is
       t - e0, so the whole response is shifted by e0: same peak stress, peak at eps* + e0.

With --split volumetric the plain Newton solver of dolfinx fails in the brutal failure of the bar (the
phase field heals in one step and the time step then collapses, observed 2026-11-11). With the SNES
line search of alex.solution (NEWTON_TYPE=snes) the run passes with identical numbers.

During both runs the resistance of the bar is measured between its ends (threshold function,
anisotropic). Before the crack it is R_0 = 2 (length 2, height 1, gamma = 1), it rises when the
crack forms and is cut off at the resistance that eta_e leaves.
"""
import argparse
import os
import sys

import numpy as np
import ufl
import basix
import dolfinx as dlfx

import alex.os
import alex.util
import alex.phasefield as pf
import alex.boundaryconditions as bc
import alex.postprocessing as pp
import alex.solution as sol
import alex.multiphysics as mf

import mf_common as mfc

parser = argparse.ArgumentParser(description="078 case 05: 1D bar [-1,1]x[0,1] with eigenstrain, u_x = -t/+t at the ends")
parser.add_argument("--gc", type=float, default=1.0, help="J_c (weak zone: 0.99*gc around x = 0)")
parser.add_argument("--beta", type=float, default=0.2, help="cubic degradation parameter")
parser.add_argument("--mu", type=float, default=1.0)
parser.add_argument("--lam", type=float, default=0.0)
parser.add_argument("--eta", type=float, default=1.0e-5)
parser.add_argument("--eps", type=float, default=0.1, help="phase-field length epsilon")
parser.add_argument("--mob", type=float, default=1000.0, help="mobility M")
parser.add_argument("--tend", type=float, default=1.25)
parser.add_argument("--e0", type=float, default=-0.2, help="uniaxial eigenstrain of run 2")
parser.add_argument("--eta_e", type=float, default=1.0e-6, help="residual conductivity of the broken band")
parser.add_argument("--split", type=str, default="none", choices=["none", "volumetric"],
                    help="energy split. none = the formulation of 077 (the bar is in tension throughout)")
parser.add_argument("--dt_min", type=float, default=1.0e-9, help="stop when the time step falls below this value")
parser.add_argument("--tag", type=str, default="", help="suffix of the output file names")
args = parser.parse_args()

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0] + args.tag
res_dir = mfc.results_dir(script_path)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)
if rank == 0:
    alex.util.print_dolfinx_version()


def run(e0_value: float, tag: str):
    logfile_path = alex.os.logfile_full_path(res_dir, script_name_without_extension + tag)
    outputfile_graph_path = alex.os.outputfile_graph_full_path(res_dir, script_name_without_extension + tag)
    outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(res_dir, script_name_without_extension + tag)

    N = 100
    element_size = 2.0 / 200.0
    domain = dlfx.mesh.create_rectangle(comm, [np.array([-1.0, 0.0]), np.array([1.0, 1.0])], [N, 1], cell_type=dlfx.mesh.CellType.triangle)

    # Simulation parameters (as 077) ####
    dt_start = 0.0001
    dt_max_in_critical_area = 2.0e-7
    dt_global = dlfx.fem.Constant(domain, dt_start)
    t_global = dlfx.fem.Constant(domain, 0.0)
    trestart_global = dlfx.fem.Constant(domain, 0.0)
    dt_global.value = dt_max_in_critical_area
    dt_max = dlfx.fem.Constant(domain, 50 * dt_start)
    Tend = args.tend

    la = dlfx.fem.Constant(domain, args.lam)
    mu = dlfx.fem.Constant(domain, args.mu)
    eta = dlfx.fem.Constant(domain, args.eta)
    epsilon = dlfx.fem.Constant(domain, args.eps)
    Mob = dlfx.fem.Constant(domain, args.mob)
    iMob = dlfx.fem.Constant(domain, 1.0 / Mob.value)

    # Function space and FE functions
    Ve = basix.ufl.element("P", domain.basix_cell(), 1, shape=(domain.geometry.dim,))
    Se = basix.ufl.element("P", domain.basix_cell(), 1, shape=())
    W = dlfx.fem.functionspace(domain, basix.ufl.mixed_element([Ve, Se]))
    SS = dlfx.fem.functionspace(domain, Se)
    x = ufl.SpatialCoordinate(domain)
    gc_expr = dlfx.fem.Expression(ufl.conditional(ufl.Or(ufl.le(x[0], -15.0 * element_size), ufl.ge(x[0], 15.0 * element_size)),
                                                  args.gc, 0.99 * args.gc), SS.element.interpolation_points())
    gc = dlfx.fem.Function(SS)
    gc.interpolate(gc_expr)

    w = dlfx.fem.Function(W)
    u, s = w.split()
    wrestart = dlfx.fem.Function(W)
    wm1 = dlfx.fem.Function(W)
    wm1.x.array[:] = np.zeros_like(wm1.x.array[:])
    dw = ufl.TestFunction(W)
    ddw = ufl.TrialFunction(W)

    tdim = domain.topology.dim
    fdim = tdim - 1
    domain.topology.create_connectivity(fdim, tdim)

    # multifunctional extension: eigenstrain and conduction problem ####
    e0 = dlfx.fem.Constant(domain, e0_value)
    eps0 = ufl.as_tensor([[e0, 0.0], [0.0, 0.0]])
    phaseFieldProblem = mf.StaticPhaseFieldProblem_eigenstrain(degradationFunction=pf.cubic_degradation(beta=args.beta),
                                                               psisurf=pf.psisurf_from_function, eps0=eps0,
                                                               split=False if args.split == "none" else args.split)
    conduction = mf.ConductionProblem(domain, comm)
    atol = 0.0
    left = bc.get_left_boundary_of_box_as_function(domain, comm, atol=atol)
    right = bc.get_right_boundary_of_box_as_function(domain, comm, atol=atol)
    bcs_el = [conduction.dirichlet(0.0, left), conduction.dirichlet(1.0, right)]
    degradation_e = mf.threshold_transport_degradation()
    u_s, s_s = ufl.split(w)
    gamma_tensor = mf.conductivity_tensor(1.0, 2, s=s_s, degradation=degradation_e, eta_e=args.eta_e, anisotropic=True)

    timer = dlfx.common.Timer()
    history = []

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
        # the adaptive time stepping has no lower bound: stop instead of halving dt for ever
        if dt < args.dt_min:
            raise RuntimeError(f"time step collapsed (dt = {dt:.3e} at t = {t:.6f})")

    def get_residuum_and_gateaux(delta_t: dlfx.fem.Constant):
        return phaseFieldProblem.prep_newton(w=w, wm1=wm1, dw=dw, ddw=ddw, lam=la, mu=mu, Gc=gc, epsilon=epsilon, eta=eta,
                                             iMob=iMob, delta_t=delta_t)

    def all(x):
        return np.full_like(x[0], True)

    allfacets = dlfx.mesh.locate_entities(domain, fdim, all)
    all_ydofs = dlfx.fem.locate_dofs_topological(W.sub(0).sub(1), fdim, allfacets)
    bc_y_all = dlfx.fem.dirichletbc(0.0, all_ydofs, W.sub(0).sub(1))

    def get_bcs(t):
        bc_x_left = bc.define_dirichlet_bc_from_value(domain, -t, 0, left, W, 0)
        bc_x_right = bc.define_dirichlet_bc_from_value(domain, t, 0, right, W, 0)
        bcs = [bc_y_all, bc_x_right, bc_x_left]
        if abs(t) > sys.float_info.epsilon * 5:
            bcs.append(pf.irreversibility_bc(domain, W, wm1))
        return bcs

    n = ufl.FacetNormal(domain)
    right_surface_tag = 9
    right_surface_tags = pp.tag_part_of_boundary(domain, right, right_surface_tag)
    ds_right_tagged = ufl.Measure('ds', domain=domain, subdomain_data=right_surface_tags)
    success_timestep_counter = dlfx.fem.Constant(domain, 0.0)
    postprocessing_interval = dlfx.fem.Constant(domain, 20.0)

    def after_timestep_success(t, dt, iters):
        sigma = phaseFieldProblem.sigma_degraded(u, s, la, mu, eta)
        Rx_right, Ry_right = pp.reaction_force(sigma, n=n, ds=ds_right_tagged(right_surface_tag), comm=comm)

        # electrical read-out on the converged state (one-way coupling)
        conduction.solve(gamma_tensor, bcs_el)
        R_el = conduction.resistance_between_electrodes(gamma_tensor, 1.0)
        s_min = comm.allreduce(np.min(w.sub(1).collapse().x.array), MPI.MIN)

        if rank == 0:
            sol.write_to_newton_logfile(logfile_path, t, dt, iters)
            pp.write_to_graphs_output_file(outputfile_graph_path, t, Rx_right, R_el, s_min)
        history.append((float(t), float(Rx_right), float(R_el), float(s_min)))   # t is a view of the Constant: copy it

        wm1.x.array[:] = w.x.array[:]
        wrestart.x.array[:] = w.x.array[:]
        success_timestep_counter.value = success_timestep_counter.value + 1.0
        if not int(success_timestep_counter.value) % int(postprocessing_interval.value) == 0:
            return
        pp.write_phasefield_mixed_solution(domain, outputfile_xdmf_path, w, t, comm)
        pp.write_field(domain, outputfile_xdmf_path, conduction.phi, t, comm)

    def after_timestep_restart(t, dt, iters):
        w.x.array[:] = wrestart.x.array[:]

    def after_last_timestep():
        pp.write_phasefield_mixed_solution(domain, outputfile_xdmf_path, w, t_global.value, comm)
        timer.stop()
        if rank == 0:
            runtime = timer.elapsed()
            sol.print_runtime(runtime)
            sol.write_runtime_to_newton_logfile(logfile_path, runtime)
            pp.print_graphs_plot(outputfile_graph_path, res_dir, legend_labels=["Rx", "R_el", "s_min"],
                                 filename=script_name_without_extension + tag + "_graphs.png")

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
    )
    return np.array(history)


from mpi4py import MPI  # noqa: E402  (used inside run)

hist_0 = run(0.0, "_e0_0")
hist_1 = run(args.e0, f"_e0_{args.e0:g}")


def evaluate(hist):
    t, Rx, R_el, s_min = hist.T
    i = int(np.argmax(Rx))
    broken = np.where(Rx[i:] < 0.1 * Rx[i])[0]
    i_f = i + int(broken[0]) if len(broken) > 0 else len(t) - 1
    # first step at which the resistance has doubled: the electrical signal of the crack
    doubled = np.where(R_el > 2.0 * R_el[0])[0]
    return {"sigma_peak": float(Rx[i]), "strain_at_peak": float(t[i]), "strain_at_collapse": float(t[i_f]),
            "R_initial": float(R_el[0]), "R_at_peak": float(R_el[i]), "R_final": float(R_el[-1]),
            "strain_R_doubled": float(t[doubled[0]]) if len(doubled) > 0 else float("nan"),
            "s_min_at_peak": float(s_min[i]), "steps": int(len(t))}


r0, r1 = evaluate(hist_0), evaluate(hist_1)
checks = mfc.Checks(rank)
checks.add("run 1: peak stress against 077 [Eq J_c] (1.7227)", r0["sigma_peak"], 1.7227, 2.0e-3)
checks.add("run 1: strain at the peak against 077 (0.9666)", r0["strain_at_peak"], 0.9666, 1.0e-2)
checks.add("run 2: peak stress unchanged by the eigenstrain", r1["sigma_peak"], r0["sigma_peak"], 1.0e-3)
checks.add("run 2: peak shifted by e0", r1["strain_at_peak"] - r0["strain_at_peak"], args.e0, 1.0e-2, absolute=True)
checks.add("run 2: collapse shifted by e0", r1["strain_at_collapse"] - r0["strain_at_collapse"], args.e0, 1.0e-2, absolute=True)
checks.add("run 1: resistance of the intact bar R_0 = 2", r0["R_initial"], 2.0, 1.0e-8)
checks.add("run 1: resistance rises by > 100 when the bar breaks", float(r0["R_final"] > 100.0 * r0["R_initial"]), 1.0, 0.0, absolute=True)
if rank == 0:
    print("\nrun 1 (no eigenstrain):", r0)
    print(f"run 2 (e0 = {args.e0:g}):   ", r1)
checks.report()
mfc.write_json(os.path.join(res_dir, script_name_without_extension + ".json"),
               {"parameters": vars(args), "run_1": r0, "run_2": r1, "checks": checks.rows, "all_passed": checks.all_passed()}, rank)
if not checks.all_passed():
    raise SystemExit(1)
