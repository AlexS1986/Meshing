#!/usr/bin/env python3
"""Netzpruefung fuer die Rechnungen mit elektrischer Auslesung (liest nur, braucht numpy und h5py).

Prueft fuer ein Tetraedernetz im DOLFINx-Format (dlfx_mesh.h5):

  1. Netzweite gegen die Regularisierungslaenge: h = laengste Kante je Zelle (so definiert
     DOLFINx h). Die Schwellenfunktion der Leitfaehigkeit mit s_lo = 0,3 verlangt
     minimum_threshold(h, eps) = 1 - exp(-h/(2 eps)) < s_lo; h <= eps/2 gibt 0,22.
  2. Entartete Zellen: q = 6*sqrt(2)*V/h^3 (1 fuer das regelmaessige Tetraeder) und wo die
     schlechtesten Zellen liegen (Abstand ihres Schwerpunkts zur naechsten Flaeche des Quaders).
  3. Dasselbe im Band |y - y_mid| < eps, in dem der Riss laeuft.

Aufruf (im Container):
  python3 check_mesh_h.py <dlfx_mesh.h5> --eps 1.03206 [--s_lo 0.3] [--out bericht.json]

Exit 0: Schwelle eingehalten. Exit 1: minimum_threshold(h_max, eps) >= s_lo.
"""
import argparse
import itertools
import json
import math
import sys

import h5py
import numpy as np

PERCENTILES = [0, 1, 5, 50, 95, 99, 99.9, 100]
FACES = ["x_min", "x_max", "y_min", "y_max", "z_min", "z_max"]


def minimum_threshold(h, eps):
    """Wie alex.multiphysics.minimum_threshold."""
    return 1.0 - math.exp(-h / (2.0 * eps))


def percentiles(a):
    return [float(v) for v in np.percentile(a, PERCENTILES)] if a.size else []


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mesh_h5")
    parser.add_argument("--eps", type=float, required=True, help="Regularisierungslaenge in der Laengeneinheit des Netzes")
    parser.add_argument("--s_lo", type=float, default=0.3, help="untere Schwelle der Leitfaehigkeitsfunktion")
    parser.add_argument("--geometry", default="/Mesh/mesh/geometry")
    parser.add_argument("--topology", default="/Mesh/mesh/topology")
    parser.add_argument("--out", default=None, help="Bericht als JSON in diese Datei")
    args = parser.parse_args()

    with h5py.File(args.mesh_h5, "r") as f:
        x = f[args.geometry][:]
        t = f[args.topology][:]
    if t.shape[1] != 4:
        sys.exit(f"erwartet Tetraeder, gefunden {t.shape[1]} Knoten je Zelle")
    eps = args.eps
    p = x[t]
    edges = np.stack([np.linalg.norm(p[:, i] - p[:, j], axis=1)
                      for i, j in itertools.combinations(range(4), 2)], axis=1)
    h = edges.max(axis=1)
    h_short = edges.min(axis=1)
    vol = np.abs(np.einsum("ij,ij->i", p[:, 1] - p[:, 0],
                           np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]))) / 6.0
    q = 6.0 * math.sqrt(2.0) * vol / h ** 3
    lo, hi = x.min(axis=0), x.max(axis=0)
    centroid = p.mean(axis=1)
    # Abstand des Schwerpunkts zu den sechs Flaechen des umschliessenden Quaders
    dist = np.stack([centroid[:, 0] - lo[0], hi[0] - centroid[:, 0],
                     centroid[:, 1] - lo[1], hi[1] - centroid[:, 1],
                     centroid[:, 2] - lo[2], hi[2] - centroid[:, 2]], axis=1)
    dist_min = dist.min(axis=1)
    nearest = dist.argmin(axis=1)
    h_med = float(np.median(h))

    report = {
        "mesh": args.mesh_h5,
        "points": int(x.shape[0]), "cells": int(t.shape[0]),
        "points_not_in_any_cell": int(x.shape[0] - np.unique(t).size),
        "bounds_min": lo.tolist(), "bounds_max": hi.tolist(),
        "volume_total": float(vol.sum()), "volume_of_bounding_box": float(np.prod(hi - lo)),
        "epsilon": eps, "s_lo": args.s_lo,
        "percentiles": PERCENTILES,
        "h_longest_edge": percentiles(h),
        "shortest_edge": percentiles(h_short),
        "cells_h_gt_eps_half": int((h > eps / 2).sum()),
        "fraction_h_gt_eps_half": float((h > eps / 2).mean()),
        "minimum_threshold_at_h_median": minimum_threshold(h_med, eps),
        "minimum_threshold_at_h_99": minimum_threshold(float(np.percentile(h, 99)), eps),
        "minimum_threshold_at_h_max": minimum_threshold(float(h.max()), eps),
        "h_max_allowed_for_s_lo": -2.0 * eps * math.log(1.0 - args.s_lo),
        "quality_q": percentiles(q),
        "cells_q_lt_1e-1": int((q < 1e-1).sum()), "cells_q_lt_1e-2": int((q < 1e-2).sum()),
        "cells_q_lt_1e-3": int((q < 1e-3).sum()), "cells_q_lt_1e-4": int((q < 1e-4).sum()),
        "volume_min": float(vol.min()), "volume_median": float(np.median(vol)),
    }
    for name, limit in [("q_lt_1e-2", 1e-2), ("q_lt_1e-3", 1e-3)]:
        bad = q < limit
        if bad.any():
            near = dist_min[bad] < h_med
            report[f"where_{name}"] = {
                "cells": int(bad.sum()),
                "within_one_median_h_of_a_box_face": int(near.sum()),
                "distance_to_nearest_box_face": percentiles(dist_min[bad]),
                "nearest_face_counts": {FACES[k]: int((nearest[bad] == k).sum()) for k in range(6)},
                "centroid_min": centroid[bad].min(axis=0).tolist(),
                "centroid_max": centroid[bad].max(axis=0).tolist(),
            }
    y_mid = 0.5 * (lo[1] + hi[1])
    band = np.abs(centroid[:, 1] - y_mid) < eps
    report["band_y_mid_pm_eps"] = {
        "y_mid": float(y_mid), "cells": int(band.sum()),
        "h_longest_edge": percentiles(h[band]),
        "cells_h_gt_eps_half": int((h[band] > eps / 2).sum()),
        "minimum_threshold_at_h_max": minimum_threshold(float(h[band].max()), eps) if band.any() else None,
        "cells_q_lt_1e-2": int((q[band] < 1e-2).sum()), "cells_q_lt_1e-3": int((q[band] < 1e-3).sum()),
    }
    ok = report["minimum_threshold_at_h_max"] < args.s_lo
    report["h_le_eps_half_everywhere"] = bool(report["cells_h_gt_eps_half"] == 0)
    report["threshold_ok"] = bool(ok)

    text = json.dumps(report, indent=1)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text + "\n")
    print(text)
    print(f"h: Median {h_med:.4g}, Maximum {h.max():.4g}, eps/2 = {eps / 2:.4g}; "
          f"{report['cells_h_gt_eps_half']} von {report['cells']} Zellen ueber eps/2; "
          f"minimum_threshold(h_max) = {report['minimum_threshold_at_h_max']:.4f} "
          f"{'<' if ok else '>='} s_lo = {args.s_lo}: {'eingehalten' if ok else 'NICHT eingehalten'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
