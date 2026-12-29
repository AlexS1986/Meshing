"""
alex.multiphysics -- multifunctional extension of the fracture phase-field model
(TRR 375 "HyPo", project A02, first funding period, WP 4 "Multifunctional extension").

Created 2026-11-11 (study 078-multifunctional-extension). The module adds two couplings to
the existing fracture phase-field framework (alex.phasefield, s = 1 intact, s = 0 broken):

1. Thermo-mechanical coupling by an eigenstrain (thermal strain alpha_T * (theta - theta_ref) or
   any prescribed inherent strain). It gives the manufacturing-induced residual stresses that
   enter the crack driving force.                      -> StaticPhaseFieldProblem_eigenstrain

2. Steady conduction of charge (electric potential) or heat (temperature) with a conductivity
   that is degraded across the diffuse crack ("material as a sensor"). The same class solves
   both problems, a transient term is available for the temperature.   -> ConductionProblem

The electrical problem is coupled one way: the measuring current is small, so it reads the
mechanical state (crack, strain, plastic strain) but does not change it. It is therefore solved
as a linear problem after each converged load step, in after_timestep_success_hook. The
reverse coupling (Joule heat -> temperature -> thermal strain) is possible through the
functions joule_heat() and thermal_eigenstrain().

Conventions
-----------
* s          crack phase field, 1 = intact, 0 = broken (as in alex.phasefield)
* epsilon    length parameter of alex.phasefield.psisurf, the crack profile is
             s = 1 - exp(-|y| / (2*epsilon)), i.e. the AT2 length is l = 2*epsilon
* gamma      electrical conductivity (S/m, or 1 in normalised problems), rho = 1/gamma
* 2D         plane strain, all quantities per unit thickness

Everything is written dimension independent (2D and 3D) unless stated otherwise.
"""

import math
from typing import Callable, Optional, Sequence

import numpy as np
import ufl
import dolfinx as dlfx
import dolfinx.fem.petsc  # noqa: F401  (registers dolfinx.fem.petsc)
from dolfinx.fem.petsc import LinearProblem
from mpi4py import MPI

import alex.linearelastic as le
import alex.tensor as tensor


# ---------------------------------------------------------------------------------------------
# 1. Degradation of the conductivity across the diffuse crack
# ---------------------------------------------------------------------------------------------
#
# A crack in a metal is an insulating surface: no current crosses it (j.n = 0 on both faces).
# In the phase-field setting this condition is replaced by a conductivity that vanishes where the
# material is broken, gamma = g_e(s) * gamma_0. g_e must NOT be the degradation function of the
# stiffness (study 078, case 02, comparison with Johnson's formula for the sharp crack):
#
# * Power law g_e = s^p (p = 2 is the usual choice). A linear element next to the crack line
#   carries s between 0 and s_h = 1 - exp(-h/(2*epsilon)) (0.22 for h = epsilon/2). The finite
#   elements average the conductivity over the element, so the band next to the crack conducts
#   with about gamma_0 * s_h^2 / 3 over the thickness h. The leak conductance per unit crack length,
#   about gamma_0 * h / (24 * epsilon^2), is not small against the conductance of the specimen and
#   GROWS when epsilon is reduced at fixed epsilon/h: the crack becomes transparent.
# * Threshold function: g_e = eta_e wherever s <= s_lo. With s_lo >= s_h all elements that touch
#   the crack line are insulating and the leak is closed (see minimum_threshold()). The crack is
#   then electrically longer than the line s = 0 by 0.4 to 1.0 epsilon (anisotropic form) or 1.0
#   to 1.9 epsilon (isotropic form) for s_lo = 0.3, s_hi = 0.5, and the error of the resistance
#   falls by a factor of 0.51 to 0.58 per halving of epsilon.
# * Isotropic degradation (g_e * I) also removes the conduction ALONG the crack inside the band.
#   For a crack parallel to the current a sharp crack changes nothing, the isotropic band adds a
#   spurious resistance proportional to epsilon/W. The anisotropic form I - (1 - g_e) n (x) n
#   blocks only the normal component and reduces this error by a factor of 30 to 150 (case 02).
#
# All functions return a callable g_e(s, eta_e) with the attribute .name, in the style of
# alex.phasefield.quadratic_degradation().

def _clamp01(s):
    """s clamped to [0, 1] (s may leave the interval by round-off or overshoot)."""
    return ufl.max_value(ufl.min_value(s, 1.0), 0.0)


def power_transport_degradation(p: float = 2.0):
    """g_e(s) = (1 - eta_e) * s^p + eta_e. p = 2 is the usual choice in the literature
    (same form as the stiffness degradation). It leaks on practical meshes, see above."""

    def degrad(s, eta_e):
        return (1.0 - eta_e) * _clamp01(s) ** p + eta_e

    degrad.name = f"power_p{p:g}"
    return degrad


def threshold_transport_degradation(s_lo: float = 0.3, s_hi: float = 0.5):
    """Smooth threshold: g_e = eta_e for s <= s_lo, 1 for s >= s_hi, cubic (smoothstep) in between.

    s_lo is the phase-field value below which the material counts as electrically broken.
    The insulating band has the half width y_lo = -2*epsilon*ln(1 - s_lo) (0.71*epsilon for
    s_lo = 0.3). It must contain the elements next to the crack line: s_lo >= minimum_threshold(h,
    epsilon) = 1 - exp(-h/(2*epsilon)). The default (0.3, 0.5) needs h <= epsilon/2.
    """
    if not (0.0 <= s_lo < s_hi <= 1.0):
        raise ValueError("threshold_transport_degradation: need 0 <= s_lo < s_hi <= 1")

    def degrad(s, eta_e):
        x = _clamp01((s - s_lo) / (s_hi - s_lo))
        return (1.0 - eta_e) * (3.0 * x ** 2 - 2.0 * x ** 3) + eta_e

    degrad.name = f"threshold_{s_lo:g}_{s_hi:g}"
    return degrad


def minimum_threshold(h: float, epsilon: float) -> float:
    """Phase-field value at the first row of nodes next to a crack line, s_h = 1 - exp(-h/(2*epsilon)).
    A threshold s_lo below this value leaves the elements next to the crack partly conducting."""
    return 1.0 - math.exp(-h / (2.0 * epsilon))


def insulating_band_half_width(s_lo: float, epsilon: float) -> float:
    """Half width of the band s <= s_lo around a fully developed crack, y = -2*epsilon*ln(1-s_lo)."""
    return -2.0 * epsilon * math.log(1.0 - s_lo)


# ---------------------------------------------------------------------------------------------
# 2. Constitutive functions for the electrical resistivity of the intact material
# ---------------------------------------------------------------------------------------------

def crack_normal(s, delta: float = 1.0e-8):
    """Unit normal of the diffuse crack, n = grad(s)/|grad(s)|, regularised so that n -> 0 where
    the phase field is uniform (intact material)."""
    g = ufl.grad(s)
    return g / ufl.sqrt(ufl.dot(g, g) + delta ** 2)


def geometric_factor(u, weight=1.0):
    """Change of the conductivity tensor seen in the undeformed configuration, small strains:

        gamma_ref = J F^-1 gamma F^-T  ~  gamma * [(1 + tr(eps)) I - 2 eps]      (isotropic gamma)

    This is the purely geometric part of the piezoresistive effect (longer and thinner conductor).
    For a bar it gives dR/R = (1 + 2 nu) * eps in 3D and dR/R = eps/(1 - nu) in plane strain.
    weight (e.g. g_e(s)) switches the term off in the broken band, where the smeared crack opening
    is not a strain of the material.
    """
    dim = u.ufl_shape[0]
    eps = ufl.sym(ufl.grad(u))
    return ufl.Identity(dim) + weight * (ufl.tr(eps) * ufl.Identity(dim) - 2.0 * eps)


def resistivity_factor_plastic(alpha, c_p, m: float = 1.0):
    """rho/rho_0 = 1 + c_p * alpha^m with the accumulated plastic strain alpha.
    Phenomenological (dislocation density, to be calibrated on the interrupted tensile tests of C04)."""
    return 1.0 + c_p * ufl.max_value(alpha, 0.0) ** m


def olson_cohen_martensite(alpha, a_oc, b_oc, n_oc: float = 4.5):
    """Volume fraction of strain-induced alpha'-martensite after Olson and Cohen (1975),
    f = 1 - exp(-b * (1 - exp(-a * alpha))^n), alpha = accumulated plastic strain."""
    return 1.0 - ufl.exp(-b_oc * (1.0 - ufl.exp(-a_oc * ufl.max_value(alpha, 0.0))) ** n_oc)


def resistivity_factor_martensite(f_martensite, rho_ratio):
    """rho/rho_austenite for a phase mixture, linear rule of mixtures in the resistivity:
    rho = (1 - f) * rho_A + f * rho_M, rho_ratio = rho_M/rho_A."""
    return 1.0 + f_martensite * (rho_ratio - 1.0)


def resistivity_factor_temperature(dtheta, beta_T):
    """rho/rho_0 = 1 + beta_T * (theta - theta_ref), linear temperature coefficient."""
    return 1.0 + beta_T * dtheta


def conductivity_tensor(gamma0, dim: int,
                        s=None, degradation: Optional[Callable] = None, eta_e: float = 1.0e-8,
                        anisotropic: bool = False,
                        u=None, geometric: bool = False,
                        closure_kappa=None,
                        resistivity_factor=None):
    """Conductivity tensor (UFL expression, dim x dim) of the multifunctional model.

        gamma = gamma_0 / f_rho * D(s, n, eps) * G(u)

    gamma0              conductivity of the intact, undeformed material (float, Constant or Function)
    s, degradation      crack phase field and g_e from this module. Without s the crack factor is I.
    anisotropic         False: D = g_e I. The whole band stops conducting, also along the crack.
                        True:  D = I - (1 - g_e) n (x) n. Only the current across the crack is blocked,
                               as for a sharp insulating crack of zero thickness.
    closure_kappa       None: the crack insulates always. Value in [0, 1]: a closed crack (negative
                        normal strain in the band, tr(eps) < 0 in the isotropic variant) conducts with
                        the fraction kappa of the intact conductivity (electrical contact of the faces).
                        Needs u.
    u, geometric        geometric = True adds the geometric part of the piezoresistive effect.
    resistivity_factor  f_rho = rho/rho_0 of the intact material (plastic strain, martensite,
                        temperature), product of the resistivity_factor_* functions.
    """
    I = ufl.Identity(dim)
    gamma_m = gamma0 if resistivity_factor is None else gamma0 / resistivity_factor

    if s is None or degradation is None:
        g_e = None
        D = I
    else:
        g_e = degradation(s, eta_e)
        n = crack_normal(s)
        if closure_kappa is not None:
            if u is None:
                raise ValueError("conductivity_tensor: closure_kappa needs the displacement u")
            eps = ufl.sym(ufl.grad(u))
            opening = ufl.dot(n, ufl.dot(eps, n)) if anisotropic else ufl.tr(eps)
            closed = ufl.conditional(ufl.lt(opening, 0.0), 1.0, 0.0)
            g_e = g_e + (1.0 - g_e) * closure_kappa * closed
        if anisotropic:
            D = I - (1.0 - g_e) * ufl.outer(n, n)
        else:
            D = g_e * I

    if geometric:
        if u is None:
            raise ValueError("conductivity_tensor: geometric = True needs the displacement u")
        eps = ufl.sym(ufl.grad(u))
        w = 1.0 if g_e is None else g_e
        # symmetric form of J F^-1 (gamma D) F^-T for small strains
        G = (1.0 + w * ufl.tr(eps)) * D - w * (ufl.dot(eps, D) + ufl.dot(D, eps))
        return gamma_m * G
    return gamma_m * D


# ---------------------------------------------------------------------------------------------
# 3. Conduction problem (electric potential or temperature)
# ---------------------------------------------------------------------------------------------

def _apply(K, g):
    """K . g for a scalar or tensor valued conductivity K."""
    return K * g if K.ufl_shape == () else ufl.dot(K, g)


def _as_ufl(K, domain):
    return K if hasattr(K, "ufl_shape") else dlfx.fem.Constant(domain, dlfx.default_scalar_type(K))


def assemble_scalar_global(expr_times_measure, comm: MPI.Intracomm) -> float:
    """Assemble a scalar form and sum over all processes."""
    val = dlfx.fem.assemble_scalar(dlfx.fem.form(expr_times_measure))
    return comm.allreduce(val, MPI.SUM)


class ConductionProblem:
    """Scalar conduction  div(q) = r  with  q = -K grad(phi).

    Electrical: phi electric potential, K conductivity tensor, q current density, r = 0.
    Thermal:    phi temperature, K thermal conductivity, q heat flux, r heat source
                (e.g. joule_heat()), optional transient term c*(phi - phi_old)/dt (backward Euler).

    The problem is linear in phi. solve() assembles and factorises once per call (LU, MUMPS),
    which is cheap compared with the mechanical problem.
    """

    def __init__(self, domain: dlfx.mesh.Mesh, comm: MPI.Intracomm = MPI.COMM_WORLD, degree: int = 1,
                 dx: ufl.Measure = None, name: str = "phi", petsc_options: dict = None):
        self.domain = domain
        self.comm = comm
        self.dx = ufl.dx(domain=domain) if dx is None else dx
        self.V = dlfx.fem.functionspace(domain, ("Lagrange", degree))
        self.phi = dlfx.fem.Function(self.V, name=name)
        self.petsc_options = petsc_options if petsc_options is not None else {
            "ksp_type": "preonly", "pc_type": "lu", "pc_factor_mat_solver_type": "mumps",
            "mat_mumps_icntl_14": 100}

    # --- boundary conditions ---------------------------------------------------------------
    def dirichlet(self, value: float, where: Callable) -> dlfx.fem.DirichletBC:
        """phi = value on the part of the boundary selected by where(x) (electrode, isothermal face)."""
        fdim = self.domain.topology.dim - 1
        facets = dlfx.mesh.locate_entities_boundary(self.domain, fdim, where)
        dofs = dlfx.fem.locate_dofs_topological(self.V, fdim, facets)
        return dlfx.fem.dirichletbc(dlfx.default_scalar_type(value), dofs, self.V)

    # --- solution --------------------------------------------------------------------------
    def solve(self, K, bcs: Sequence, source=None, inward_flux: Sequence = (),
              capacity=None, phi_old: dlfx.fem.Function = None, dt: float = None) -> dlfx.fem.Function:
        """Solve for phi.

        K            conductivity (scalar or tensor UFL expression, e.g. conductivity_tensor())
        bcs          Dirichlet conditions (list from dirichlet())
        source       r, source per volume
        inward_flux  list of (q_in, ds): prescribed flux INTO the body on ds (current injection)
        capacity, phi_old, dt   transient term for the temperature (all three or none)
        """
        K = _as_ufl(K, self.domain)
        p, v = ufl.TrialFunction(self.V), ufl.TestFunction(self.V)
        a = ufl.inner(_apply(K, ufl.grad(p)), ufl.grad(v)) * self.dx
        zero = dlfx.fem.Constant(self.domain, dlfx.default_scalar_type(0.0))
        L = zero * v * self.dx
        if source is not None:
            L += source * v * self.dx
        for q_in, ds in inward_flux:
            L += q_in * v * ds
        if capacity is not None:
            if phi_old is None or dt is None:
                raise ValueError("ConductionProblem.solve: capacity needs phi_old and dt")
            a += capacity / dt * p * v * self.dx
            L += capacity / dt * phi_old * v * self.dx
        problem = LinearProblem(a, L, bcs=list(bcs), u=self.phi, petsc_options=self.petsc_options)
        problem.solve()
        self.phi.x.scatter_forward()
        return self.phi

    # --- derived quantities ------------------------------------------------------------------
    def flux(self, K, phi=None):
        """q = -K grad(phi) (current density or heat flux), UFL expression."""
        phi = self.phi if phi is None else phi
        return -_apply(_as_ufl(K, self.domain), ufl.grad(phi))

    def dissipated_power(self, K, phi=None, dx: ufl.Measure = None) -> float:
        """P = int grad(phi) . K grad(phi) dx. Electrical: Joule power (per unit thickness in 2D)."""
        phi = self.phi if phi is None else phi
        dx = self.dx if dx is None else dx
        K = _as_ufl(K, self.domain)
        return assemble_scalar_global(ufl.inner(_apply(K, ufl.grad(phi)), ufl.grad(phi)) * dx, self.comm)

    def flux_through(self, K, n: ufl.FacetNormal, ds: ufl.Measure, phi=None) -> float:
        """Total flux leaving the body through ds, int q.n ds. For the current through an
        electrode prefer resistance_between_electrodes(), which is more accurate (energy based)."""
        return assemble_scalar_global(ufl.dot(self.flux(K, phi), n) * ds, self.comm)

    def resistance_between_electrodes(self, K, delta_V: float, phi=None) -> float:
        """Two-point resistance between two electrodes held at a potential difference delta_V
        (all other boundaries insulated, no sources): P = delta_V * I, hence R = delta_V^2 / P.
        Per unit thickness in 2D (unit Ohm*m if gamma is in S/m)."""
        return delta_V ** 2 / self.dissipated_power(K, phi)

    def current_between_electrodes(self, K, delta_V: float, phi=None) -> float:
        """Total current between two electrodes held at a potential difference delta_V, I = P/delta_V."""
        return self.dissipated_power(K, phi) / delta_V


def joule_heat(K, phi):
    """Heat source of the electrical current, r = grad(phi) . K grad(phi) (UFL expression)."""
    return ufl.inner(_apply(K, ufl.grad(phi)), ufl.grad(phi))


# ---------------------------------------------------------------------------------------------
# 4. Sensor read-out
# ---------------------------------------------------------------------------------------------

def evaluate_at_points(f: dlfx.fem.Function, points: np.ndarray, comm: MPI.Intracomm = MPI.COMM_WORLD,
                       tolerance: float = 0.0) -> np.ndarray:
    """Values of a scalar function at points (n x gdim array). Works in parallel; a point that lies
    in no cell of any process gives nan.

    tolerance (a length, default 0): a point that misses the mesh by at most this distance is
    evaluated in the nearest cell. Use it for points on the surface of the body: mesh coordinates
    are rounded, so a point "on" a face can lie 1e-15 outside and is then not found (case 08).
    A point inside a cell of any process takes precedence over a near miss on another process."""
    domain = f.function_space.mesh
    points = np.atleast_2d(np.asarray(points, dtype=np.float64))
    pts = np.zeros((points.shape[0], 3), dtype=np.float64)
    pts[:, :points.shape[1]] = points
    tdim = domain.topology.dim
    tree = dlfx.geometry.bb_tree(domain, tdim, padding=float(tolerance))
    candidates = dlfx.geometry.compute_collisions_points(tree, pts)
    colliding = dlfx.geometry.compute_colliding_cells(domain, candidates, pts)
    local = np.full(pts.shape[0], -np.inf, dtype=np.float64)
    dist = np.full(pts.shape[0], np.inf, dtype=np.float64)     # distance to the cell used, 0 = inside
    for i in range(pts.shape[0]):
        cells = colliding.links(i)
        if len(cells) > 0:
            local[i] = f.eval(pts[i], cells[:1])[0]
            dist[i] = 0.0
        elif tolerance > 0.0:
            near = candidates.links(i)
            if len(near) > 0:
                d = np.sqrt(dlfx.geometry.squared_distance(domain, tdim, near, np.tile(pts[i], (len(near), 1))))
                k = int(np.argmin(d))
                if d[k] <= tolerance:
                    local[i] = f.eval(pts[i], near[k:k + 1])[0]
                    dist[i] = d[k]
    if tolerance > 0.0:
        dist_min = np.empty_like(dist)
        comm.Allreduce(dist, dist_min, op=MPI.MIN)
        local[dist > dist_min] = -np.inf
    out = np.empty_like(local)
    comm.Allreduce(local, out, op=MPI.MAX)
    out[np.isinf(out)] = np.nan
    return out


def segment_resistances(phi: dlfx.fem.Function, probe_points: np.ndarray, current: float,
                        comm: MPI.Intracomm = MPI.COMM_WORLD) -> np.ndarray:
    """Four-point measurement: potential probes at probe_points (ordered along the current path),
    constant current. Returns R_i = |phi_i - phi_(i+1)| / current for the n-1 segments."""
    v = evaluate_at_points(phi, probe_points, comm)
    return np.abs(np.diff(v)) / current


def apparent_resistivity(R_segments: np.ndarray, segment_lengths: np.ndarray, cross_section: float) -> np.ndarray:
    """rho_app = R * A / l, the quantity a segment-wise resistance measurement reports. It equals
    the material resistivity only if the current density is uniform over the cross-section."""
    return np.asarray(R_segments) * cross_section / np.asarray(segment_lengths)


def johnson_potential(x, y, a: float, W: float, E0: float = 1.0):
    """Potential of a strip of width W with an insulating edge crack of length a at y = 0
    (crack mouth at x = 0, tip at x = a), insulated sides, uniform field E0 far from the crack:

        phi = E0 * (2W/pi) * Re arccosh( cosh(pi (|y| + i x)/(2W)) / cos(pi a/(2W)) ) * sign(y)

    (conformal map of the centre-cracked strip of width 2W; on the edge x = 0 this is the formula
    of H. H. Johnson, Mater. Res. Stand. 5 (1965) 442, used to calibrate the potential drop method).
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    z = np.cosh(np.pi * (np.abs(y) + 1j * x) / (2.0 * W)) / np.cos(np.pi * a / (2.0 * W))
    return E0 * 2.0 * W / np.pi * np.real(np.arccosh(z)) * np.sign(y)


def johnson_resistance(a: float, W: float, L: float, gamma: float = 1.0) -> float:
    """Resistance (per unit thickness) of the strip [0,W] x [-L,L] with the edge crack of
    johnson_potential() between electrodes at y = -L and y = +L, valid for L >= about 1.5 W
    (error of the order exp(-pi L/W)):  R = [2L + (4W/pi) ln sec(pi a/(2W))] / (gamma W)."""
    return (2.0 * L + 4.0 * W / math.pi * math.log(1.0 / math.cos(math.pi * a / (2.0 * W)))) / (gamma * W)


def johnson_crack_length(R: float, W: float, L: float, gamma: float = 1.0) -> float:
    """Inverse of johnson_resistance(): crack length that a resistance measurement R implies."""
    extra = (R * gamma * W - 2.0 * L) * math.pi / (4.0 * W)
    extra = max(extra, 0.0)
    return 2.0 * W / math.pi * math.acos(math.exp(-extra))


# ---------------------------------------------------------------------------------------------
# 5. Thermo-mechanical coupling: eigenstrain and phase-field problem
# ---------------------------------------------------------------------------------------------

def thermal_eigenstrain(alpha_T, dtheta, dim: int, lam=None, mu=None):
    """Thermal strain tensor alpha_T * dtheta * I as an eigenstrain of the dim-dimensional problem.

    3D: eps0 = alpha_T * dtheta * I.
    2D (plane strain): the thermal strain in thickness direction is suppressed, which adds in-plane
    stress. The in-plane stresses of the 3D solution are reproduced exactly by the 2D eigenstrain
    eps0 = (1 + nu) * alpha_T * dtheta * I_2, nu = lam/(2 (lam + mu)), so lam and mu are needed.
    (The out-of-plane stress sigma_zz = nu (sigma_xx + sigma_yy) - E alpha_T dtheta and its energy
    are not part of the 2D model.)
    """
    if dim == 3:
        return alpha_T * dtheta * ufl.Identity(3)
    if dim == 2:
        if lam is None or mu is None:
            raise ValueError("thermal_eigenstrain: plane strain needs lam and mu")
        nu = lam / (2.0 * (lam + mu))
        return (1.0 + nu) * alpha_T * dtheta * ufl.Identity(2)
    raise NotImplementedError("thermal_eigenstrain: dim must be 2 or 3")


class StaticPhaseFieldProblem_eigenstrain:
    """Fracture phase-field problem with an eigenstrain eps0 (thermal strain, inherent strain of
    the manufacturing process) and the volumetric-deviatoric split of Amor et al. (2009):

        eps_el = sym(grad u) - eps0
        psi    = K/2 <tr eps_el>_-^2 + g(s) * ( K/2 <tr eps_el>_+^2 + mu dev(eps_el):dev(eps_el) )

    Same interface as the other problems of alex.phasefield (prep_newton, sigma_degraded,
    psiel_degraded, get_E_el_global), mixed space W = [u, s], monolithic Newton, viscous
    regularisation with the mobility. K is the bulk modulus of the dimension (2D: lam + mu as in
    StaticPhaseFieldProblem2D_split, 3D: lam + 2/3 mu).

    eps0 may contain dolfinx Constants (e.g. a temperature change that is ramped in time), the
    forms follow their values. split = False degrades the whole energy.
    """

    def __init__(self, degradationFunction: Callable, psisurf: Callable, eps0=None,
                 split="volumetric", dx: ufl.Measure = ufl.dx):
        self.degradation_function = degradationFunction
        self.degds = degradationFunction.derivative
        self.psisurf = psisurf
        self.eps0 = eps0
        self.split = split
        self.dx = dx

    # --- kinematics and energy -------------------------------------------------------------
    def eps_el(self, u):
        eps = ufl.sym(ufl.grad(u))
        return eps if self.eps0 is None else eps - self.eps0

    @staticmethod
    def bulk_modulus(u, lam, mu):
        return le.get_K_2D(lam=lam, mu=mu) if u.ufl_shape[0] == 2 else le.get_K(lam=lam, mu=mu)

    def psiel_neg_pos(self, u, lam, mu):
        """(psi_minus, psi_plus): the part that is kept and the part that is degraded."""
        eps = self.eps_el(u)
        epsD = ufl.dev(eps)
        trEps = ufl.tr(eps)
        K = self.bulk_modulus(u, lam, mu)
        if self.split == "volumetric" or self.split is True:
            psi_neg = 0.5 * K * tensor.neg(trEps) ** 2
            psi_pos = 0.5 * K * tensor.pos(trEps) ** 2 + mu * ufl.inner(epsD, epsD)
        else:
            psi_neg = 0.0 * trEps
            psi_pos = 0.5 * K * trEps ** 2 + mu * ufl.inner(epsD, epsD)
        return psi_neg, psi_pos

    def psiel_degraded(self, s, eta, u, lam, mu):
        psi_neg, psi_pos = self.psiel_neg_pos(u, lam, mu)
        return psi_neg + self.degradation_function(s, eta) * psi_pos

    def sigma_degraded(self, u, s, lam, mu, eta):
        eps = self.eps_el(u)
        dim = u.ufl_shape[0]
        epsD = ufl.dev(eps)
        trEps = ufl.tr(eps)
        K = self.bulk_modulus(u, lam, mu)
        g = self.degradation_function(s=s, eta=eta)
        if self.split == "volumetric" or self.split is True:
            return K * tensor.neg(trEps) * ufl.Identity(dim) + g * (K * tensor.pos(trEps) * ufl.Identity(dim) + 2.0 * mu * epsD)
        return g * (K * trEps * ufl.Identity(dim) + 2.0 * mu * epsD)

    def sigma_undegraded(self, u, lam, mu):
        eps = self.eps_el(u)
        dim = u.ufl_shape[0]
        K = self.bulk_modulus(u, lam, mu)
        return K * ufl.tr(eps) * ufl.Identity(dim) + 2.0 * mu * ufl.dev(eps)

    # --- weak form --------------------------------------------------------------------------
    def prep_newton(self, w: any, wm1: any, dw: ufl.TestFunction, ddw: ufl.TrialFunction, lam, mu, Gc,
                    epsilon: dlfx.fem.Constant, eta: dlfx.fem.Constant, iMob: dlfx.fem.Constant,
                    delta_t: dlfx.fem.Constant):
        u, s = ufl.split(w)
        um1, sm1 = ufl.split(wm1)
        du, ds = ufl.split(dw)
        pot = (self.psiel_degraded(s, eta, u, lam, mu) + self.psisurf(s, Gc, epsilon)) * self.dx
        equi = ufl.derivative(pot, u, du)
        sdrive = ufl.derivative(pot, s, ds)
        rate = (s - sm1) / delta_t * ds * self.dx
        Res = iMob * rate + sdrive + equi
        dResdw = ufl.derivative(Res, w, ddw)
        return [Res, dResdw]

    # --- energies ---------------------------------------------------------------------------
    def get_E_el_global(self, s, eta, u, lam, mu, dx: ufl.Measure, comm: MPI.Intracomm) -> float:
        return assemble_scalar_global(self.psiel_degraded(s, eta, u, lam, mu) * dx, comm)

    def getEshelby(self, w: any, eta: dlfx.fem.Constant, lam, mu):
        """Energy-momentum tensor psi*I - grad(u)^T sigma. With an inhomogeneous eigenstrain the
        J-integral is path dependent (the material is inhomogeneous in the configurational sense),
        use it only on contours in regions of uniform eps0."""
        u, s = ufl.split(w)
        dim = u.ufl_shape[0]
        return self.psiel_degraded(s, eta, u, lam, mu) * ufl.Identity(dim) - ufl.dot(ufl.grad(u).T, self.sigma_degraded(u, s, lam, mu, eta))


# ---------------------------------------------------------------------------------------------
# 6. Prescribed crack (verification and pre-cracks)
# ---------------------------------------------------------------------------------------------

def solve_crack_profile(domain: dlfx.mesh.Mesh, epsilon: float, where_crack: Callable,
                        comm: MPI.Intracomm = MPI.COMM_WORLD, degree: int = 1) -> dlfx.fem.Function:
    """Phase field of a prescribed crack without mechanics: minimiser of the crack surface functional
    int (1-s)^2/(4 epsilon) + epsilon |grad s|^2 dx with s = 0 on the nodes selected by where_crack(x).
    Away from the tip the result is s = 1 - exp(-|y|/(2 epsilon))."""
    S = dlfx.fem.functionspace(domain, ("Lagrange", degree))
    s, v = ufl.TrialFunction(S), ufl.TestFunction(S)
    eps_c = dlfx.fem.Constant(domain, dlfx.default_scalar_type(epsilon))
    one = dlfx.fem.Constant(domain, dlfx.default_scalar_type(1.0))
    a = (s * v / (2.0 * eps_c) + 2.0 * eps_c * ufl.inner(ufl.grad(s), ufl.grad(v))) * ufl.dx
    L = one / (2.0 * eps_c) * v * ufl.dx
    dofs = dlfx.fem.locate_dofs_geometrical(S, where_crack)
    bc = dlfx.fem.dirichletbc(dlfx.default_scalar_type(0.0), dofs, S)
    sh = dlfx.fem.Function(S, name="s")
    LinearProblem(a, L, bcs=[bc], u=sh, petsc_options={
        "ksp_type": "preonly", "pc_type": "lu", "pc_factor_mat_solver_type": "mumps"}).solve()
    sh.x.scatter_forward()
    return sh
