"""
078 / case 08 -- the conduction problem in 3D and with MPI: bar with a prescribed through crack.

Bar [0, W] x [-L, L] x [0, T]. The crack is the plane y = 0, x <= a, through the whole thickness
(crack front parallel to z, growth direction +x). This is the arrangement of the CT fracture
runs: crack plane normal to y, growth in +x. The phase field of the crack is the minimiser of the
crack surface functional with s = 0 on the crack plane (no mechanics), as in case 02.

Three electrode pairs, the same three the read-out of the fracture runs uses:
    y: faces y = -L and y = +L   current ACROSS the crack. Reference: Johnson's formula over T,
                                     R_y = [2L + (4W/pi) ln sec(pi a/(2W))] / (gamma W T)
    x: faces x = 0 and x = W     current along the crack plane, normal to the crack front
    z: faces z = 0 and z = T     current along the crack front
For x and z a sharp insulating crack of zero thickness changes nothing:
    R_x = W/(gamma 2L T),  R_z = T/(gamma W 2L).

Nothing depends on z, so R_y * T and R_x * T must agree with the resistance per unit thickness
of the 2D problem. The 2D reference is solved in this script on the in-plane mesh of the bar
(same nodes, triangles instead of tetrahedra), always on one process.

What is checked
    * bar without crack: R in the three directions against the exact values, the potential at
      points (alex.multiphysics.evaluate_at_points) against the exact linear potential, also for
      points on the surface and just outside it (tolerance of the point search), the areas of the
      six faces from the facet tags, the currents through the electrodes (facet integrals)
    * bar with crack, threshold function, anisotropic and isotropic form: R_y T and R_x T against
      the 2D reference, the crack length that R_y implies against the true one, R_x and R_z of
      the anisotropic form against the sharp crack, the potential drop over the crack mouth
      against the 2D reference
    * with --compare: all result files of this case (one per number of processes) against the one
      with the fewest processes. R and the probe potentials must not depend on the partition.

Run
    python3 08_conduction_bar_3d_mpi.py                      serial
    mpirun -np 8 python3 08_conduction_bar_3d_mpi.py         parallel
    python3 08_conduction_bar_3d_mpi.py --compare            after runs with several process numbers
    (--min_processes 32: only the files with 32 or more processes, e.g. the runs of the cluster)
    --expect_processes N stops at once (exit code 3) when MPI does not report N processes. Use it
    in every job script: a launcher that does not connect the processes starts N serial runs, each
    of which passes all checks (seen on the cluster on 2026-12-29 with srun and Apptainer).
Result files: results/08_conduction_bar_3d_mpi<tag>_np<processes>.json

Normalised: W = 1, gamma = 1, potential difference 1.
"""
import argparse
import glob
import json
import math
import os
import platform
import re
import sys
import time

import numpy as np

parser = argparse.ArgumentParser(description="078 case 08: conduction in 3D and with MPI, bar with a through crack")
parser.add_argument("--W", type=float, default=1.0, help="width (x), the crack grows in +x")
parser.add_argument("--L", type=float, default=2.0, help="half length (y), the crack plane is y = 0")
parser.add_argument("--T", type=float, default=0.25, help="thickness (z), the crack front is parallel to z")
parser.add_argument("--a", type=float, nargs="+", default=[0.25, 0.5, 0.75], help="crack lengths")
parser.add_argument("--eps", type=float, default=0.05, help="phase-field length epsilon")
parser.add_argument("--h_ratio", type=float, default=2.0, help="epsilon / h (the threshold function needs >= 2)")
parser.add_argument("--h_max", type=float, default=0.1, help="largest element size in y away from the crack")
parser.add_argument("--s_lo", type=float, default=0.3, help="threshold function: insulating for s <= s_lo")
parser.add_argument("--s_hi", type=float, default=0.5, help="threshold function: intact for s >= s_hi")
parser.add_argument("--y0", type=float, default=0.1, help="distance of the potential probes from the crack plane")
parser.add_argument("--eta_e", type=float, default=1.0e-8, help="residual conductivity of the crack, relative")
parser.add_argument("--solver", choices=["mumps", "cg_hypre", "cg_gamg"], default="mumps",
                    help="linear solver of the conduction problem (mumps: default of ConductionProblem)")
parser.add_argument("--quadrature_degree", type=int, default=None,
                    help="quadrature degree of the conduction problem (default: estimate of UFL)")
parser.add_argument("--tag", type=str, default="", help="appended to the names of the result files")
parser.add_argument("--write_fields", action="store_true",
                    help="write phase field, potential and current density of one state to XDMF")
parser.add_argument("--compare", action="store_true",
                    help="no computation: compare the result files of all process numbers")
parser.add_argument("--tol_partition", type=float, default=1.0e-8,
                    help="--compare: allowed deviation between two process numbers (R relative, potentials absolute)")
parser.add_argument("--min_processes", type=int, default=1,
                    help="--compare: use only the result files with at least this number of processes "
                         "(e.g. only the runs of one machine)")
parser.add_argument("--expect_processes", type=int, default=None,
                    help="stop with exit code 3 unless MPI reports this number of processes")
args = parser.parse_args()

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0]
results_path = os.path.join(script_path, "results")
os.makedirs(results_path, exist_ok=True)

# parameters that define the problem (two result files are comparable if these agree)
PROBLEM_KEYS = ["W", "L", "T", "a", "eps", "h_ratio", "h_max", "s_lo", "s_hi", "y0", "eta_e", "solver",
                "quadrature_degree"]


# =============================================================================================
# --compare: independence of the number of processes (needs no dolfinx)
# =============================================================================================
def compare_process_numbers() -> int:
    pattern = os.path.join(results_path, f"{script_name_without_extension}{args.tag}_np*.json")
    files = []
    for path in glob.glob(pattern):
        m = re.search(r"_np(\d+)\.json$", path)
        if m and int(m.group(1)) >= args.min_processes:
            files.append((int(m.group(1)), path))
    files.sort()
    if len(files) < 2:
        print(f"--compare needs at least two result files {pattern}, found {len(files)}")
        return 1
    results = []
    for n, path in files:
        with open(path) as f:
            results.append((n, json.load(f)))
    n_ref, ref = results[0]

    def resistances(data):
        out = {f"uncracked R_{d}": data["uncracked"][f"R_{d}"] for d in "xyz"}
        for row in data["cracked"]:
            for d in "xyz":
                out[f"a = {row['a']:g}, {row['model']}, R_{d}"] = row[f"R_{d}"]
        return out

    def potentials(data):
        out = {}
        for row in data["cracked"]:
            for k, v in enumerate(row["probe_potentials"]):
                out[f"a = {row['a']:g}, {row['model']}, probe {k}"] = v
        return out

    rows, ok_all = [], True
    print(f"\nreference: {n_ref} process(es), {os.path.basename(files[0][1])}")
    print("{:>10s} {:>10s} {:>16s} {:>16s} {:>10s} {:>10s}  {}".format(
        "processes", "host", "max dR/R", "max |dphi|", "t_total/s", "t_solve/s", "result"))
    for n, data in results:
        same_problem = all(data["parameters"][k] == ref["parameters"][k] for k in PROBLEM_KEYS) \
            and data["mesh"]["cells"] == ref["mesh"]["cells"]
        R, R_ref = resistances(data), resistances(ref)
        P, P_ref = potentials(data), potentials(ref)
        if not same_problem or R.keys() != R_ref.keys() or P.keys() != P_ref.keys():
            print(f"{n:>10d}  other parameters or mesh than the reference -> not comparable  FAIL")
            rows.append({"processes": n, "comparable": False, "passed": False})
            ok_all = False
            continue
        dR = max(abs(R[k] - R_ref[k]) / abs(R_ref[k]) for k in R_ref)
        dP = max(abs(P[k] - P_ref[k]) for k in P_ref)
        worst_R = max(R_ref, key=lambda k: abs(R[k] - R_ref[k]) / abs(R_ref[k]))
        ok = bool(dR <= args.tol_partition and dP <= args.tol_partition and data["all_passed"])
        ok_all = ok_all and ok
        rows.append({"processes": n, "comparable": True, "host": data["environment"]["host"],
                     "machine": data["environment"]["machine"],
                     "max_rel_deviation_R": dR, "max_abs_deviation_potential": dP,
                     "largest_deviation_in": worst_R, "own_checks_passed": data["all_passed"],
                     "t_total": data["timing"]["total"], "t_conduction_solve_mean": data["timing"]["conduction_solve_mean"],
                     "tolerance": args.tol_partition, "passed": ok})
        print("{:>10d} {:>10s} {:>16.3e} {:>16.3e} {:>10.1f} {:>10.2f}  {}".format(
            n, data["environment"]["machine"][:10], dR, dP, data["timing"]["total"],
            data["timing"]["conduction_solve_mean"], "PASS" if ok else "FAIL"))
    print("ALL PASSED" if ok_all else "SOME CHECKS FAILED", flush=True)
    suffix = "" if args.min_processes <= 1 else f"_from{args.min_processes}"
    out = os.path.join(results_path, f"{script_name_without_extension}{args.tag}_compare{suffix}.json")
    with open(out, "w") as f:
        json.dump({"reference_processes": n_ref, "mesh": ref["mesh"],
                   "parameters": {k: ref["parameters"][k] for k in PROBLEM_KEYS},
                   "tolerance": args.tol_partition, "comparison": rows, "all_passed": ok_all}, f, indent=2)
    return 0 if ok_all else 1


if args.compare:
    sys.exit(compare_process_numbers())

# =============================================================================================
# computation
# =============================================================================================
import ufl
import dolfinx as dlfx
import dolfinx.io
from mpi4py import MPI
from petsc4py import PETSc

import alex.os
import alex.multiphysics as mf

import mf_common as mfc

comm, rank, size = alex.os.set_mpi()
if rank == 0:
    print(f"MPI: {size} process(es)", flush=True)
if args.expect_processes is not None and size != args.expect_processes:
    # every process of a not connected start is its own rank 0 and lands here
    print(f"ERROR: MPI reports {size} process(es), expected {args.expect_processes}. "
          "The launcher did not connect the processes.", flush=True)
    sys.exit(3)

W, L, T, gamma, dV = args.W, args.L, args.T, 1.0, 1.0
eps = args.eps
h = eps / args.h_ratio
y_fine = 8.0 * eps
nx = max(int(round(W / h)), 1)
nz = max(int(round(T / h)), 1)
for length in args.a:
    if abs(length / h - round(length / h)) > 1.0e-6:
        raise ValueError(f"crack tip at {length:g} is not a node of the mesh with h = {h:g}")

SOLVERS = {
    "mumps": None,   # default of ConductionProblem: LU, MUMPS
    "cg_hypre": {"ksp_type": "cg", "pc_type": "hypre", "pc_hypre_type": "boomeramg", "ksp_rtol": 1.0e-12,
                 "ksp_atol": 1.0e-30, "ksp_max_it": 5000, "ksp_error_if_not_converged": True},
    "cg_gamg": {"ksp_type": "cg", "pc_type": "gamg", "ksp_rtol": 1.0e-12, "ksp_atol": 1.0e-30,
                "ksp_max_it": 5000, "ksp_error_if_not_converged": True},
}
# variants of the conductivity: name -> (degradation function, anisotropic). No power law here:
# case 02 shows that s^2 leaks.
MODELS = {
    "threshold_aniso": (mf.threshold_transport_degradation(args.s_lo, args.s_hi), True),
    "threshold_iso": (mf.threshold_transport_degradation(args.s_lo, args.s_hi), False),
}


def row_coordinates() -> np.ndarray:
    """y coordinates of the node rows of the upper half, 0 ... L. Same rule as
    mf_common.graded_strip_mesh: size h for |y| <= y_fine, then geometric growth up to h_max."""
    heights = []
    y = 0.0
    for _ in range(int(math.ceil(y_fine / h - 1e-9))):
        heights.append(h)
        y += h
    hy = h
    while y < L - 1e-12:
        hy = min(hy * 1.15, args.h_max)
        heights.append(hy)
        y += hy
    heights = np.array(heights)
    heights *= L / heights.sum()          # fit exactly to L (changes the sizes by a few percent)
    return np.concatenate(([0.0], np.cumsum(heights)))


Y_ROWS = row_coordinates()
NY_HALF = len(Y_ROWS) - 1


def bar_mesh(mesh_comm: MPI.Intracomm, dim: int) -> dlfx.mesh.Mesh:
    """Structured mesh with the rows moved to Y_ROWS, y = 0 stays a plane of nodes. dim = 3:
    tetrahedra, six per brick. dim = 2: the in-plane mesh, two triangles per rectangle with the
    diagonal that the tetrahedra have in the x-y plane."""
    if dim == 3:
        domain = dlfx.mesh.create_box(mesh_comm, [np.array([0.0, -1.0, 0.0]), np.array([W, 1.0, T])],
                                      [nx, 2 * NY_HALF, nz], cell_type=dlfx.mesh.CellType.tetrahedron)
    else:
        domain = dlfx.mesh.create_rectangle(mesh_comm, [np.array([0.0, -1.0]), np.array([W, 1.0])],
                                            [nx, 2 * NY_HALF], cell_type=dlfx.mesh.CellType.triangle,
                                            diagonal=dlfx.mesh.DiagonalType.right)
    X = domain.geometry.x
    eta = X[:, 1]
    idx = np.rint(np.abs(eta) * NY_HALF).astype(int)       # row index 0..NY_HALF
    X[:, 1] = np.sign(eta) * Y_ROWS[idx]
    X[np.abs(X[:, 1]) < 1e-14, 1] = 0.0
    return domain


ATOL = 1.0e-6 * h
TOL_POINT = ATOL            # evaluate_at_points: a point may miss the mesh by this distance
# electrode pairs: direction -> (axis, coordinate of the lower face, of the upper face, facet tags)
PAIRS = {"x": (0, 0.0, W, 1, 2), "y": (1, -L, L, 3, 4), "z": (2, 0.0, T, 5, 6)}
R_INTACT = {"x": W / (gamma * 2.0 * L * T), "y": 2.0 * L / (gamma * W * T), "z": T / (gamma * W * 2.0 * L)}
FACE_AREA = {1: 2.0 * L * T, 2: 2.0 * L * T, 3: W * T, 4: W * T, 5: 2.0 * L * W, 6: 2.0 * L * W}


def on_face(axis: int, value: float):
    return lambda x: np.isclose(x[axis], value, atol=ATOL)


def tag_faces(domain: dlfx.mesh.Mesh) -> dlfx.mesh.MeshTags:
    """Facet tags 1..6 for the faces x = 0, x = W, y = -L, y = L, z = 0, z = T."""
    fdim = domain.topology.dim - 1
    indices, values = [], []
    for axis, lower, upper, tag_lower, tag_upper in PAIRS.values():
        for value, tag in ((lower, tag_lower), (upper, tag_upper)):
            facets = dlfx.mesh.locate_entities_boundary(domain, fdim, on_face(axis, value))
            indices.append(facets)
            values.append(np.full(facets.shape, tag, dtype=np.int32))
    indices, values = np.concatenate(indices), np.concatenate(values)
    order = np.argsort(indices)
    return dlfx.mesh.meshtags(domain, fdim, indices[order], values[order])


def where_crack(a: float):
    return lambda x: np.logical_and(np.abs(x[1]) < ATOL, x[0] <= a + ATOL)


# ---- 2D reference on one process -------------------------------------------------------------
def reference_2d() -> list:
    """Resistance per unit thickness and potential drop of the 2D problem on the in-plane mesh."""
    domain = bar_mesh(MPI.COMM_SELF, 2)
    conduction = mf.ConductionProblem(domain, MPI.COMM_SELF)
    rows = []
    for a in args.a:
        s = mf.solve_crack_profile(domain, eps, where_crack(a), MPI.COMM_SELF)
        for model, (degradation, anisotropic) in MODELS.items():
            K = mf.conductivity_tensor(gamma, 2, s=s, degradation=degradation, eta_e=args.eta_e, anisotropic=anisotropic)
            row = {"a": a, "model": model}
            for d in "xy":
                axis, lower, upper = PAIRS[d][:3]
                bcs = [conduction.dirichlet(-0.5 * dV, on_face(axis, lower)),
                       conduction.dirichlet(+0.5 * dV, on_face(axis, upper))]
                conduction.solve(K, bcs)
                row[f"R_{d}"] = conduction.resistance_between_electrodes(K, dV)
                if d == "y":
                    v = mf.evaluate_at_points(conduction.phi, np.array([[0.0, -args.y0], [0.0, args.y0]]), MPI.COMM_SELF,
                                              tolerance=TOL_POINT)
                    row["PD_per_current"] = (v[1] - v[0]) * row["R_y"] / dV
            rows.append(row)
    return rows


t_start = time.time()
ref_2d = reference_2d() if rank == 0 else None
ref_2d = comm.bcast(ref_2d, root=0)
ref_2d = {(r["a"], r["model"]): r for r in ref_2d}
t_reference = time.time() - t_start

# ---- 3D problem --------------------------------------------------------------------------------
t0 = time.time()
domain = bar_mesh(comm, 3)
ncells = domain.topology.index_map(3).size_global
nnodes = domain.topology.index_map(0).size_global
cells_local = comm.gather(domain.topology.index_map(3).size_local, root=0)
facet_tags = tag_faces(domain)
ds = ufl.Measure("ds", domain=domain, subdomain_data=facet_tags)
dx = None if args.quadrature_degree is None else \
    ufl.Measure("dx", domain=domain, metadata={"quadrature_degree": args.quadrature_degree})
normal = ufl.FacetNormal(domain)
conduction = mf.ConductionProblem(domain, comm, dx=dx, petsc_options=SOLVERS[args.solver])
t_mesh = time.time() - t0
if rank == 0:
    print(f"mesh: {ncells} tetrahedra, {nnodes} nodes, h = {h:g}, epsilon = {eps:g}, "
          f"cells per process {min(cells_local)} to {max(cells_local)}", flush=True)

t_conduction, t_profile = [], []


def solve_direction(K, direction: str) -> dict:
    """Potential for one electrode pair. Returns R (from the Joule power) and the currents
    through the two electrodes (facet integrals, both positive in the direction of the current)."""
    axis, lower, upper, tag_lower, tag_upper = PAIRS[direction]
    bcs = [conduction.dirichlet(-0.5 * dV, on_face(axis, lower)),
           conduction.dirichlet(+0.5 * dV, on_face(axis, upper))]
    t = time.time()
    conduction.solve(K, bcs)
    t_conduction.append(time.time() - t)
    return {"R": conduction.resistance_between_electrodes(K, dV),
            "I_out": conduction.flux_through(K, normal, ds(tag_lower)),     # leaves at the lower potential
            "I_in": -conduction.flux_through(K, normal, ds(tag_upper))}     # enters at the higher potential


checks = mfc.Checks(rank)

# ---- bar without crack ---------------------------------------------------------------------------
one = dlfx.fem.Constant(domain, dlfx.default_scalar_type(1.0))
areas = {tag: mf.assemble_scalar_global(one * ds(tag), comm) for tag in FACE_AREA}
area_error = max(abs(areas[tag] / FACE_AREA[tag] - 1.0) for tag in FACE_AREA)
checks.add("no crack: areas of the six faces from the facet tags, max rel. error", area_error, 0.0, 1.0e-12, absolute=True)

uncracked = {"areas": {str(tag): areas[tag] for tag in areas}}
for d in "xzy":                                   # y last: its potential is used for the probes below
    res = solve_direction(gamma, d)
    uncracked[f"R_{d}"] = res["R"]
    uncracked[f"I_in_{d}"], uncracked[f"I_out_{d}"] = res["I_in"], res["I_out"]
    checks.add(f"no crack: R_{d} against exact", res["R"], R_INTACT[d], 1.0e-9)
    checks.add(f"no crack: current into the bar, direction {d}, against dV/R", res["I_in"], dV / res["R"], 1.0e-9)
    checks.add(f"no crack: current out of the bar, direction {d}, against dV/R", res["I_out"], dV / res["R"], 1.0e-9)

# evaluate_at_points against the exact linear potential phi = dV * y / (2L): random points, a
# lattice with corners, edges and face centres, and nodes of the mesh (shared by many cells and,
# in parallel, by several processes). All processes use the same points.
rng = np.random.default_rng(0)
p_random = rng.random((200, 3)) * np.array([W, 2.0 * L, T]) + np.array([0.0, -L, 0.0])
p_lattice = np.array([[x, y, z] for x in (0.0, 0.5 * W, W) for y in (-L, -0.5 * L, 0.0, 0.5 * L, L) for z in (0.0, 0.5 * T, T)])
i_nodes = rng.integers(0, [nx + 1, 2 * NY_HALF + 1, nz + 1], size=(200, 3))
j = i_nodes[:, 1] - NY_HALF
p_nodes = np.column_stack((i_nodes[:, 0] * W / nx, np.sign(j) * Y_ROWS[np.abs(j)], i_nodes[:, 2] * T / nz))
p_all = np.vstack((p_random, p_lattice, p_nodes))
phi_exact = lambda p: dV * p[:, 1] / (2.0 * L)
v_all = mf.evaluate_at_points(conduction.phi, p_all, comm, tolerance=TOL_POINT)
n_nan = int(np.count_nonzero(np.isnan(v_all)))
err_points = float(np.nanmax(np.abs(v_all - phi_exact(p_all))))
# without the tolerance a point on a face is lost if the rounded mesh coordinate is smaller
n_nan_no_tolerance = int(np.count_nonzero(np.isnan(mf.evaluate_at_points(conduction.phi, p_all, comm))))
# the six face centres, moved out of the bar by half the tolerance and by 0.1
centre = np.array([0.5 * W, 0.0, 0.5 * T])
outward = np.array([[-1.0, 0, 0], [1.0, 0, 0], [0, -1.0, 0], [0, 1.0, 0], [0, 0, -1.0], [0, 0, 1.0]])
p_faces = centre + outward * np.array([0.5 * W, L, 0.5 * T])
p_near = p_faces + 0.5 * TOL_POINT * outward
v_near = mf.evaluate_at_points(conduction.phi, p_near, comm, tolerance=TOL_POINT)
n_near_found = int(np.count_nonzero(~np.isnan(v_near)))
err_near = float(np.nanmax(np.abs(v_near - phi_exact(p_near)))) if n_near_found > 0 else float("inf")
n_near_found_no_tolerance = int(np.count_nonzero(~np.isnan(mf.evaluate_at_points(conduction.phi, p_near, comm))))
v_outside = mf.evaluate_at_points(conduction.phi, p_faces + 0.1 * outward, comm, tolerance=TOL_POINT)
uncracked["points"] = {"number": int(p_all.shape[0]), "tolerance": TOL_POINT, "nan": n_nan,
                       "nan_without_tolerance": n_nan_no_tolerance, "max_abs_error": err_points,
                       "near_points": int(p_near.shape[0]), "near_found": n_near_found,
                       "near_found_without_tolerance": n_near_found_no_tolerance, "near_max_abs_error": err_near,
                       "outside_gives_nan": bool(np.all(np.isnan(v_outside)))}
checks.add(f"no crack: evaluate_at_points, {p_all.shape[0]} points, points not found", n_nan, 0.0, 0.0, absolute=True)
checks.add("no crack: evaluate_at_points, max error against exact potential", err_points, 0.0, 1.0e-10, absolute=True)
checks.add("no crack: evaluate_at_points, 6 points half a tolerance outside, found", n_near_found, 6.0, 0.0, absolute=True)
checks.add("no crack: evaluate_at_points, the same 6 points, max error", err_near, 0.0, 1.0e-10, absolute=True)
checks.add("no crack: evaluate_at_points, the same 6 points without tolerance, found", n_near_found_no_tolerance, 0.0, 0.0, absolute=True)
checks.add("no crack: evaluate_at_points, 6 points 0.1 outside the bar give nan (1 = yes)", float(np.all(np.isnan(v_outside))), 1.0, 0.0, absolute=True)

# ---- bar with crack ------------------------------------------------------------------------------
# potential probes on the edge x = 0 at y = -y0 and y = +y0, at four heights z
Z_PROBES = [0.0, 0.37 * T, 0.5 * T, T]
p_probes = np.array([[0.0, sgn * args.y0, z] for z in Z_PROBES for sgn in (-1.0, 1.0)])
E0 = 1.0 / (gamma * W)                               # far field for unit current per unit thickness
threshold_closed = mf.minimum_threshold(h, eps) <= args.s_lo

cracked = []
a_fields = args.a[len(args.a) // 2]
for a in args.a:
    t = time.time()
    s = mf.solve_crack_profile(domain, eps, where_crack(a), comm)
    t_profile.append(time.time() - t)
    R_johnson = mf.johnson_resistance(a, W, L, gamma) / T
    PD_johnson = 2.0 * float(mf.johnson_potential(0.0, args.y0, a, W, E0))
    for model, (degradation, anisotropic) in MODELS.items():
        K = mf.conductivity_tensor(gamma, 3, s=s, degradation=degradation, eta_e=args.eta_e, anisotropic=anisotropic)
        row = {"a": a, "model": model}
        for d in "xzy":                           # y last: probes and field output use its potential
            res = solve_direction(K, d)
            row[f"R_{d}"] = res["R"]
            row[f"I_in_{d}"], row[f"I_out_{d}"] = res["I_in"], res["I_out"]
        v = mf.evaluate_at_points(conduction.phi, p_probes, comm, tolerance=TOL_POINT)
        pd_z = (v[1::2] - v[0::2]) * row["R_y"] * T / dV          # per unit current per unit thickness
        ref = ref_2d[(a, model)]
        a_el = mf.johnson_crack_length(row["R_y"] * T, W, L, gamma)
        row.update({
            "R_x_sharp": R_INTACT["x"], "R_z_sharp": R_INTACT["z"], "R_y_johnson": R_johnson,
            "R_x_2d_over_T": ref["R_x"] / T, "R_y_2d_over_T": ref["R_y"] / T,
            "R_x_over_intact": row["R_x"] / R_INTACT["x"], "R_y_over_intact": row["R_y"] / R_INTACT["y"],
            "R_z_over_intact": row["R_z"] / R_INTACT["z"],
            "a_electrical": a_el, "da_over_eps": (a_el - a) / eps,
            "probe_potentials": [float(x) for x in v],
            "PD_per_current": float(np.mean(pd_z)), "PD_spread_over_z": float(np.max(pd_z) - np.min(pd_z)),
            "PD_2d": ref["PD_per_current"], "PD_johnson": PD_johnson})
        cracked.append(row)

        name = f"a = {a:g}, {model}"
        checks.add(f"{name}: R_y T against 2D", row["R_y"] * T, ref["R_y"], 2.0e-4)
        checks.add(f"{name}: R_x T against 2D", row["R_x"] * T, ref["R_x"], 2.0e-4)
        checks.add(f"{name}: potential drop against 2D", row["PD_per_current"], ref["PD_per_current"], 1.0e-3)
        checks.add(f"{name}: potential drop, spread over z, relative", row["PD_spread_over_z"] / row["PD_per_current"], 0.0, 5.0e-3, absolute=True)
        checks.add(f"{name}: current into the bar, direction y, against dV/R", row["I_in_y"], dV / row["R_y"], 1.0e-3)
        checks.add(f"{name}: current out of the bar, direction y, against dV/R", row["I_out_y"], dV / row["R_y"], 1.0e-3)
        if threshold_closed:
            # without a leak the electrical crack is longer than the plane s = 0 by 0 to 2 epsilon
            checks.add(f"{name}: da/eps in (0, 2)", row["da_over_eps"], 1.0, 1.0, absolute=True)
        if anisotropic:
            # current along the crack: the sharp crack changes nothing
            checks.add(f"{name}: R_x against sharp crack (no change)", row["R_x"], R_INTACT["x"], 2.0e-3)
            checks.add(f"{name}: R_z against sharp crack (no change)", row["R_z"], R_INTACT["z"], 1.0e-6)

        if args.write_fields and a == a_fields and model == "threshold_aniso":
            Vq = dlfx.fem.functionspace(domain, ("DG", 0, (3,)))
            q = dlfx.fem.Function(Vq, name="current_density")
            q.interpolate(dlfx.fem.Expression(conduction.flux(K), Vq.element.interpolation_points()))
            xdmf_path = os.path.join(results_path, f"{script_name_without_extension}{args.tag}_np{size}.xdmf")
            with dolfinx.io.XDMFFile(comm, xdmf_path, "w") as xdmf:
                xdmf.write_mesh(domain)
                xdmf.write_function(s, 0.0)
                xdmf.write_function(conduction.phi, 0.0)
                xdmf.write_function(q, 0.0)
    if rank == 0:
        print(f"a = {a:g}: crack profile {t_profile[-1]:.1f} s, {time.time() - t_start:.0f} s since start", flush=True)

t_total = time.time() - t_start

# ---- report --------------------------------------------------------------------------------------
if rank == 0:
    print("\nR over R of the intact bar. y: across the crack, x: along the crack plane, z: along the crack front.")
    print("da/eps = (crack length implied by R_y - true crack length)/epsilon")
    print("{:>5s} {:<16s} {:>10s} {:>10s} {:>10s} {:>10s} {:>8s} {:>12s} {:>12s}".format(
        "a", "model", "Ry/Ry0", "Johnson", "2D", "3D/2D - 1", "da/eps", "Rx/Rx0 - 1", "Rz/Rz0 - 1"))
    for r in cracked:
        print("{:>5g} {:<16s} {:>10.5f} {:>10.5f} {:>10.5f} {:>+10.2e} {:>+8.3f} {:>+12.3e} {:>+12.3e}".format(
            r["a"], r["model"], r["R_y_over_intact"], r["R_y_johnson"] / R_INTACT["y"],
            r["R_y_2d_over_T"] / R_INTACT["y"], r["R_y"] / r["R_y_2d_over_T"] - 1.0, r["da_over_eps"],
            r["R_x_over_intact"] - 1.0, r["R_z_over_intact"] - 1.0))
    print(f"\ntimes: 2D reference {t_reference:.1f} s, mesh {t_mesh:.1f} s, crack profile {np.mean(t_profile):.2f} s each, "
          f"conduction solve {np.mean(t_conduction):.2f} s each (max {np.max(t_conduction):.2f} s, {len(t_conduction)} solves), "
          f"total {t_total:.0f} s")
checks.report()

mfc.write_json(os.path.join(results_path, f"{script_name_without_extension}{args.tag}_np{size}.json"),
               {"parameters": vars(args), "mpi_size": size,
                "environment": {"host": platform.node(), "machine": platform.machine(),
                                "dolfinx": dlfx.__version__, "petsc": ".".join(str(i) for i in PETSc.Sys.getVersion()),
                                "OPENBLAS_CORETYPE": os.environ.get("OPENBLAS_CORETYPE", "")},
                "mesh": {"cells": ncells, "nodes": nnodes, "h": h, "nx": nx, "ny": 2 * NY_HALF, "nz": nz,
                         "cells_per_process_min": min(cells_local) if rank == 0 else None,
                         "cells_per_process_max": max(cells_local) if rank == 0 else None,
                         "minimum_threshold": mf.minimum_threshold(h, eps)},
                "uncracked": uncracked, "cracked": cracked,
                "reference_2d": [ref_2d[k] for k in ref_2d],
                "timing": {"reference_2d": t_reference, "mesh": t_mesh, "crack_profile_mean": float(np.mean(t_profile)),
                           "conduction_solve_mean": float(np.mean(t_conduction)),
                           "conduction_solve_max": float(np.max(t_conduction)),
                           "conduction_solves": len(t_conduction), "total": t_total},
                "checks": checks.rows, "all_passed": checks.all_passed()}, rank)
if not checks.all_passed():
    raise SystemExit(1)
