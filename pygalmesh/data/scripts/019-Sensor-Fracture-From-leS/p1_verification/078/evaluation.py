"""
078 -- figures of the verification cases, from the files in results/ (run after run_all_local.sh).

    PYTHONPATH=<shared>/utils python3 evaluation.py        (needs numpy and matplotlib only)

Writes results/figures/fig_02_diffuse_crack, fig_05_bar_residual_stress, fig_06_surfing_sensor and
fig_07_graded_bar as .pdf and .png, and prints the numbers quoted in README.md.
"""
import json
import math
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
FIG = os.path.join(RES, "figures")
os.makedirs(FIG, exist_ok=True)

# colours: three categorical slots (validated for colour-vision deficiency), one sequential ramp
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
C1, C2, C3 = "#2a78d6", "#eb6834", "#1baf7a"
RAMP = ["#b7d0f1", "#86b1e8", "#5592de", "#2a78d6", "#174a8a"]

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9, "legend.fontsize": 8.5,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "grid.linestyle": "-",
    "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2.0, "lines.markersize": 6.5, "lines.markeredgecolor": SURFACE, "lines.markeredgewidth": 1.5,
    "legend.frameon": False,
})


def load(name):
    with open(os.path.join(RES, name)) as f:
        return json.load(f)


def graphs(name):
    return np.loadtxt(os.path.join(RES, name), comments="#")


def save(fig, name):
    fig.savefig(os.path.join(FIG, name + ".pdf"))
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=200)
    plt.close(fig)
    print("written", os.path.join("results", "figures", name + ".pdf"))


def johnson_resistance(a, W, L):
    return (2.0 * L + 4.0 * W / math.pi * np.log(1.0 / np.cos(math.pi * a / (2.0 * W)))) / W


# ---- case 02 ------------------------------------------------------------------------------------
d = load("02_potential_drop_static_crack.json")
A, B = d["configuration_A"], d["configuration_B"]
eps_list = sorted(d["parameters"]["eps"], reverse=True)
models = [("power2_iso", "power law $s^2$, isotropic", C2, "o"),
          ("threshold_iso", "threshold, isotropic", C1, "s"),
          ("threshold_aniso", "threshold, anisotropic", C3, "D")]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1), constrained_layout=True)
ax = axes[0]
for key, label, col, mk in models:
    y = [100.0 * next(r for r in A if r["eps"] == e and r["h_ratio"] == 2.0 and r["a"] == 0.5 and r["model"] == key)["da_over_eps"] * e
         for e in eps_list]
    ax.plot(eps_list, y, color=col, marker=mk, label=label)
ax.set_xscale("log")
ax.set_xticks(eps_list, [f"{e:g}" for e in eps_list])
ax.minorticks_off()
ax.set_xlabel(r"phase-field length $\epsilon/W$")
ax.set_ylabel(r"error of the electrical crack length, % of $W$")
ax.set_title("(a) crack across the current, $a/W = 0.5$, $\\epsilon/h = 2$", loc="left")
ax.axhline(0.0, color=INK2, lw=0.8)
ax.legend(loc="lower right")
ax = axes[1]
for key, label, col, mk in models:
    y = [100.0 * next(r for r in B if r["eps"] == e and r["h_ratio"] == 2.0 and r["model"] == key)["dR_spurious_rel"] for e in eps_list]
    ax.plot(eps_list, y, color=col, marker=mk, label=label)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xticks(eps_list, [f"{e:g}" for e in eps_list])
ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
ax.set_ylim(1.0e-3, 1.0e2)
ax.set_xlabel(r"phase-field length $\epsilon/W$")
ax.set_ylabel("spurious change of the resistance, %")
ax.set_title("(b) crack along the current (sharp crack: 0)", loc="left")
ax.legend(loc="upper left")
save(fig, "fig_02_diffuse_crack")

print("\ncase 02, a/W = 0.5: (a_el - a)/eps and R error against Johnson, eps/h = 2 and 4")
for e in eps_list:
    row = []
    for key, _, _, _ in models:
        for hr in (2.0, 4.0):
            r = next(r for r in A if r["eps"] == e and r["h_ratio"] == hr and r["a"] == 0.5 and r["model"] == key)
            row.append(f"{r['da_over_eps']:+7.2f} ({100 * (r['R'] / r['R_johnson'] - 1):+6.2f} %)")
    print(f"  eps = {e:<8g}", " | ".join(row))
print("case 02, crack along the current: spurious dR/R0 in %, eps/h = 2")
for e in eps_list:
    print(f"  eps = {e:<8g}", " | ".join(
        f"{100 * next(r for r in B if r['eps'] == e and r['h_ratio'] == 2.0 and r['model'] == key)['dR_spurious_rel']:8.4f}" for key, _, _, _ in models))

# ---- case 05 ------------------------------------------------------------------------------------
d = load("05_bar_fracture_residual_stress.json")
e0 = d["parameters"]["e0"]
g0 = graphs("05_bar_fracture_residual_stress_e0_0_graphs.txt")
g1 = graphs(f"05_bar_fracture_residual_stress_e0_{e0:g}_graphs.txt")
fig, axes = plt.subplots(2, 1, figsize=(4.6, 4.6), sharex=True, constrained_layout=True)
for g, col, label in ((g0, C1, "no eigenstrain"), (g1, C2, f"eigenstrain {e0:g}")):
    axes[0].plot(g[:, 0], g[:, 1], color=col, label=label)
    axes[1].plot(g[:, 0], g[:, 2] / g[0, 2], color=col, label=label)
axes[0].set_ylabel("stress (normalised as in 077)")
axes[0].set_title("(a) stress: the eigenstrain (residual tension) shifts the peak", loc="left")
axes[1].legend(loc="center left")
axes[1].set_yscale("log")
axes[1].set_ylabel(r"resistance $R/R_0$")
axes[1].set_xlabel("end displacement (applied strain)")
axes[1].set_title("(b) resistance of the bar", loc="left")
save(fig, "fig_05_bar_residual_stress")
print("\ncase 05:", {k: round(v, 4) for k, v in d["run_1"].items() if k in ("sigma_peak", "strain_at_peak", "strain_at_collapse", "strain_R_doubled")},
      "| with eigenstrain:", {k: round(v, 4) for k, v in d["run_2"].items() if k in ("sigma_peak", "strain_at_peak", "strain_at_collapse", "strain_R_doubled")})

# ---- case 06 ------------------------------------------------------------------------------------
d = load("06_surfing_crack_resistance.json")
p = d["parameters"]
g = graphs("06_surfing_crack_resistance_graphs.txt")
t, x_K, x_tip, a_gamma, a_el, R_el = g[:, 0], g[:, 1], g[:, 2], g[:, 3], g[:, 4], g[:, 5]
R_0 = 2.0 * p["L"] / p["W"]
sel = x_tip > p["a0"] + 3.0 * p["eps"]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1), constrained_layout=True)
ax = axes[0]
ax.plot(x_K[sel], x_tip[sel], color=C1, label=r"tip of the phase field ($s < 0.05$)")
ax.plot(x_K[sel], a_el[sel], color=C2, label="from the resistance (Johnson)")
ax.plot(x_K[sel], a_gamma[sel], color=C3, label="from the crack surface functional")
ax.set_xlabel("position of the K-field tip")
ax.set_ylabel("crack length")
ax.set_title("(a) three measures of the crack length", loc="left")
ax.legend(loc="lower right")
ax = axes[1]
aa = np.linspace(p["a0"], x_tip[sel].max() + 0.3, 200)
off = d["a_el_minus_x_tip_over_eps"]["mean"] * p["eps"]
ax.plot(aa, johnson_resistance(aa, p["W"], p["L"]) / R_0, color=INK2, lw=1.2, label="Johnson, sharp crack of length $a$")
ax.plot(aa, johnson_resistance(aa + off, p["W"], p["L"]) / R_0, color=C3, lw=1.2,
        label=f"Johnson, $a$ + {d['a_el_minus_x_tip_over_eps']['mean']:.1f}$\\,\\epsilon$")
ax.plot(x_tip[sel], R_el[sel] / R_0, color=C1, ls="none", marker="o", ms=3.5, mew=0, label="simulation")
ax.set_xlabel("crack tip of the phase field, $a$")
ax.set_ylabel(r"resistance $R/R_0$")
ax.set_title("(b) resistance during crack growth", loc="left")
ax.legend(loc="upper left")
save(fig, "fig_06_surfing_sensor")
print("\ncase 06:", {k: d[k] for k in ("steps", "crack_growth", "slope_a_el_vs_x_tip", "a_el_minus_x_tip_over_eps",
                                       "a_el_minus_a_gamma_over_eps", "x_tip_minus_x_K_over_eps", "J_over_Gc_num", "R_over_R0_start_end")})

# ---- case 07 ------------------------------------------------------------------------------------
d = load("07_graded_bar_plasticity_resistivity.json")
xc = np.array(d["segment_centres_mm"])
rec = d["records"]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1), constrained_layout=True)
ax = axes[0]
for r, col in zip(rec, RAMP):
    ax.plot(xc, r["rho_app_both"], color=col, marker="o", label=f"{100 * r['strain_total']:.1f} %")
ax.set_xlabel("position along the gauge length, mm (316L left, 17-4 PH right)")
ax.set_ylabel(r"apparent resistivity, $\Omega\,$mm$^2$/m")
ax.set_title("(a) read-out of the 1 mm segments at total strain", loc="left")
ax.legend(loc="upper left", ncol=2)
ax = axes[1]
first, last = rec[0], rec[-1]
for key, label, col, mk in (("rho_app_both", "material and geometry", C1, "o"), ("rho_app_geometry", "geometry (permanent strain)", C2, "s"),
                            ("rho_app_material", r"material ($c_p\,\alpha$)", C3, "D")):
    ax.plot(xc, 100.0 * (np.array(last[key]) / np.array(first["rho_app_both"]) - 1.0), color=col, marker=mk, label=label)
ax.set_xlabel("position along the gauge length, mm")
ax.set_ylabel("change against the initial state, %")
ax.set_title(f"(b) change at {100 * last['strain_total']:.1f} % total strain", loc="left")
ax.legend(loc="upper right")
save(fig, "fig_07_graded_bar")
print("\ncase 07, last interruption: alpha per segment (%)", [round(100 * v, 3) for v in last["alpha_segment"]])
print("  change both (%)    ", [round(100 * (a / b - 1), 2) for a, b in zip(last["rho_app_both"], first["rho_app_both"])])
print("  change geometry (%)", [round(100 * (a / b - 1), 2) for a, b in zip(last["rho_app_geometry"], first["rho_app_both"])])
print("  change material (%)", [round(100 * (a / b - 1), 2) for a, b in zip(last["rho_app_material"], first["rho_app_both"])])
print("  stress at the interruptions (MPa)", [round(r["stress"], 1) for r in rec])
