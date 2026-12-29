"""
078 / case 01 -- conduction in a bar: verification of alex.multiphysics.ConductionProblem and of
the sensor read-out against closed-form results.

(a) homogeneous bar                    R = L / (gamma H)
(b) graded bar (316L | transition | 17-4 PH, series connection): total resistance and the
    apparent resistivity of 1 mm segments (the measurement of C04, eight segments along the gauge)
(c) geometric part of the piezoresistive effect, uniaxial stress in plane strain:
    dR/R = eps_xx / (1 - nu)
(d) resistivity as a function of the accumulated plastic strain, rho = rho_0 (1 + c_p alpha)

2D, plane strain, per unit thickness. Units of (b): mm and Ohm mm^2/m for the resistivity.
"""
import argparse
import os

import numpy as np
import ufl
import dolfinx as dlfx

import alex.os
import alex.multiphysics as mf
import alex.linearelastic as le
import alex.boundaryconditions as bc
import alex.postprocessing as pp

import mf_common as mfc

parser = argparse.ArgumentParser(description="078 case 01: conduction in a bar")
parser.add_argument("--L", type=float, default=10.0, help="bar length (mm)")
parser.add_argument("--H", type=float, default=2.0, help="bar height (mm)")
parser.add_argument("--h", type=float, default=0.1, help="element size (mm)")
parser.add_argument("--rho_316L", type=float, default=0.73, help="Ohm mm^2/m, read from Fig. 1b of the C04 description")
parser.add_argument("--rho_174PH", type=float, default=0.97, help="Ohm mm^2/m, read from Fig. 1b of the C04 description")
parser.add_argument("--transition", type=float, default=4.0, help="width of the transition zone (mm), 3 to 5 mm in [Hoff25]")
parser.add_argument("--nu", type=float, default=0.3)
parser.add_argument("--strain", type=float, default=1.0e-3, help="axial strain of case (c)")
parser.add_argument("--c_p", type=float, default=0.5, help="rho = rho_0 (1 + c_p alpha), case (d)")
parser.add_argument("--alpha", type=float, default=0.02, help="accumulated plastic strain of case (d)")
args = parser.parse_args()

script_path = os.path.dirname(os.path.abspath(__file__))
script_name_without_extension = os.path.splitext(os.path.basename(__file__))[0]
outputfile_xdmf_path = alex.os.outputfile_xdmf_full_path(mfc.results_dir(script_path), script_name_without_extension)

comm, rank, size = alex.os.set_mpi()
alex.os.print_mpi_status(rank, size)

L, H = args.L, args.H
domain = dlfx.mesh.create_rectangle(comm, [np.array([0.0, 0.0]), np.array([L, H])],
                                    [int(round(L / args.h)), int(round(H / args.h))],
                                    cell_type=dlfx.mesh.CellType.triangle)
x = ufl.SpatialCoordinate(domain)
atol = 1.0e-8 * L
left = bc.get_left_boundary_of_box_as_function(domain, comm, atol=atol)
right = bc.get_right_boundary_of_box_as_function(domain, comm, atol=atol)

conduction = mf.ConductionProblem(domain, comm, name="phi")
V0 = 1.0
bcs = [conduction.dirichlet(0.0, left), conduction.dirichlet(V0, right)]
checks = mfc.Checks(rank)
results = {"parameters": vars(args)}

# (a) homogeneous bar ---------------------------------------------------------------------
gamma = 2.5
conduction.solve(gamma, bcs)
R = conduction.resistance_between_electrodes(gamma, V0)
checks.add("(a) homogeneous bar, R = L/(gamma H)", R, L / (gamma * H), 1.0e-10)
n = ufl.FacetNormal(domain)
right_tag = 9
right_tags = pp.tag_part_of_boundary(domain, right, right_tag)
ds_right = ufl.Measure("ds", domain=domain, subdomain_data=right_tags)
I_boundary = -conduction.flux_through(gamma, n, ds_right(right_tag))       # current enters at the right electrode
checks.add("(a) current from the boundary flux = V/R", I_boundary, V0 / R, 1.0e-10)
results["a"] = {"R": R, "R_exact": L / (gamma * H)}

# (b) graded bar ----------------------------------------------------------------------------
# resistivity in Ohm mm^2/m; with lengths in mm the resistance per unit thickness comes out in
# 1e-3 Ohm mm (rho [Ohm mm^2/m] = 1e-3 Ohm mm), the factor cancels in the apparent resistivity.
x_c, w_t = 0.5 * L, args.transition
xi = ufl.max_value(ufl.min_value((x[0] - (x_c - 0.5 * w_t)) / w_t, 1.0), 0.0)
rho = args.rho_316L + (args.rho_174PH - args.rho_316L) * xi
conduction.solve(1.0 / rho, bcs)
R = conduction.resistance_between_electrodes(1.0 / rho, V0)


def rho_profile(xx):
    return args.rho_316L + (args.rho_174PH - args.rho_316L) * np.clip((xx - (x_c - 0.5 * w_t)) / w_t, 0.0, 1.0)


xs = np.linspace(0.0, L, 200001)
R_exact = np.trapz(rho_profile(xs), xs) / H
checks.add("(b) graded bar, total resistance", R, R_exact, 1.0e-6)
I = V0 / R
probes_x = np.arange(1.0, 9.0 + 1e-9, 1.0)                                   # nine probes, eight 1 mm segments
probes = np.column_stack((probes_x, np.full_like(probes_x, H)))            # on the upper surface
R_seg = mf.segment_resistances(conduction.phi, probes, I, comm)
rho_app = mf.apparent_resistivity(R_seg, np.diff(probes_x), H)
rho_seg_exact = np.array([np.trapz(rho_profile(np.linspace(a, b, 2001)), np.linspace(a, b, 2001)) / (b - a)
                          for a, b in zip(probes_x[:-1], probes_x[1:])])
for i in range(len(rho_app)):
    checks.add(f"(b) apparent resistivity, segment {i + 1} (x = {probes_x[i]:g}..{probes_x[i + 1]:g} mm)",
               rho_app[i], rho_seg_exact[i], 1.0e-4)
results["b"] = {"R": R, "R_exact": R_exact, "segment_centres_mm": (0.5 * (probes_x[:-1] + probes_x[1:])).tolist(),
                "rho_apparent": rho_app.tolist(), "rho_exact": rho_seg_exact.tolist()}
phi_b = conduction.phi.copy()
phi_b.name = "phi_graded"

# (c) geometric part of the piezoresistive effect ------------------------------------------------
e, nu = args.strain, args.nu
Vu = dlfx.fem.functionspace(domain, ("Lagrange", 1, (2,)))
u = dlfx.fem.Function(Vu, name="u")
u.interpolate(lambda xx: np.vstack((e * xx[0], -nu / (1.0 - nu) * e * xx[1])))   # uniaxial stress, plane strain
gamma_c = mf.conductivity_tensor(gamma, 2, u=u, geometric=True)
conduction.solve(gamma_c, bcs)
R_c = conduction.resistance_between_electrodes(gamma_c, V0)
R0 = L / (gamma * H)
# exact for the linearised geometric factor: gamma_xx = gamma (1 + eps_yy - eps_xx)
checks.add("(c) dR/R, model (linearised pull-back)", R_c / R0 - 1.0, 1.0 / (1.0 - e / (1.0 - nu)) - 1.0, 1.0e-8)
# first-order statement: gauge factor 1/(1 - nu) in plane strain
checks.add("(c) gauge factor dR/(R eps) = 1/(1 - nu)", (R_c / R0 - 1.0) / e, 1.0 / (1.0 - nu), 5.0 * e)
results["c"] = {"dR_over_R": R_c / R0 - 1.0, "gauge_factor": (R_c / R0 - 1.0) / e, "gauge_factor_exact": 1.0 / (1.0 - nu)}

# (d) resistivity as a function of the accumulated plastic strain ----------------------------------
alpha = dlfx.fem.Constant(domain, dlfx.default_scalar_type(args.alpha))
f_rho = mf.resistivity_factor_plastic(alpha, args.c_p)
gamma_d = mf.conductivity_tensor(gamma, 2, resistivity_factor=f_rho)
conduction.solve(gamma_d, bcs)
R_d = conduction.resistance_between_electrodes(gamma_d, V0)
checks.add("(d) R/R0 = 1 + c_p alpha", R_d / R0, 1.0 + args.c_p * args.alpha, 1.0e-10)
results["d"] = {"R_over_R0": R_d / R0, "exact": 1.0 + args.c_p * args.alpha}

# output ---------------------------------------------------------------------------------------
pp.write_meshoutputfile(domain, outputfile_xdmf_path, comm)
pp.write_field(domain, outputfile_xdmf_path, phi_b, 0.0, comm)
checks.report()
results["checks"] = checks.rows
results["all_passed"] = checks.all_passed()
mfc.write_json(os.path.join(mfc.results_dir(script_path), script_name_without_extension + ".json"), results, rank)
if not checks.all_passed():
    raise SystemExit(1)
