#!/bin/bash
#
# Reicht den Pruefjob von P1 ein (Fall 08 mit 32 und 96 Prozessen, Faelle 01-07 seriell).
#
#   DRY_RUN=1 "$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/submit_p1_CLUSTER.sh"
#   "$HPC_SCRATCH/.../p1_verification/submit_p1_CLUSTER.sh"        # erst nach Freigabe
#
# DRY_RUN=1 zeigt den Befehl und laesst SLURM ihn pruefen (sbatch --test-only reicht nichts ein).
# Konto immer explizit: p0023647. Hoechstens 96 Kerne x 90 min = 144 Kernstunden.
# Knotentyp i02, ein Knoten (i01 nimmt SLURM seit Dezember 2026 nicht mehr an).

set -euo pipefail

SCRIPT_DIR="$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification"
ACCOUNT="p0023647"
args=(-A "$ACCOUNT" -t 90 -n 96 -N 1 --mem-per-cpu=4000 -C i02 "$SCRIPT_DIR/job_p1_verification_CLUSTER.sh")

cd "$SCRIPT_DIR"
sha256sum -c SHA256SUMS --quiet
if [[ -n "${DRY_RUN:-}" ]]; then
  echo "[dry-run] sbatch --parsable ${args[*]}"
  sbatch --test-only "${args[@]}"
  exit 0
fi
job_id="$(sbatch --parsable "${args[@]}")"
echo "Pruefjob P1 eingereicht: $job_id (Konto $ACCOUNT)"
