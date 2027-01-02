#!/bin/bash
#
# Reicht den P3-Job ein (R0 ohne Riss auf dem Netz medium, Dichtheit des Risses).
#
#   DRY_RUN=1 "$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p3_intact/submit_p3_CLUSTER.sh"
#   "$HPC_SCRATCH/.../p3_intact/submit_p3_CLUSTER.sh"        # erst nach Freigabe
#
# DRY_RUN=1 zeigt den Befehl und laesst SLURM ihn pruefen (sbatch --test-only reicht nichts ein).
# Konto immer explizit: p0023647. Hoechstens 32 Kerne x 40 min = 21,3 Kernstunden.

set -euo pipefail

STUDY_DIR="$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS"
ACCOUNT="p0023647"
args=(-A "$ACCOUNT" -t 40 -n 32 -N 1 --mem-per-cpu=4000 -C i02 "$STUDY_DIR/p3_intact/job_p3_medium_CLUSTER.sh")

cd "$STUDY_DIR"
sha256sum -c p3_intact/SHA256SUMS --quiet
cd p3_intact
if [[ -n "${DRY_RUN:-}" ]]; then
  echo "[dry-run] sbatch --parsable ${args[*]}"
  sbatch --test-only "${args[@]}"
  exit 0
fi
job_id="$(sbatch --parsable "${args[@]}")"
echo "P3-Job eingereicht: $job_id (Konto $ACCOUNT)"
