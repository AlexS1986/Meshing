#!/usr/bin/env bash
# Startet einen Befehl im lokalen Container alex-dolfinx. Nur fuer den Mac.
#   NP=8 ./in_docker_MAC.sh python3 readout_from_fields.py ...      (NP gesetzt: mpirun -np NP)
# Im Container: /home = dolfinx_alex/shared (nur lesen), /study = dieser Ordner, Arbeitsordner /study.
# Der Cache fuer uebersetzte Formulare liegt in JIT_DIR (Voreinstellung results/jit_cache).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="${SHARED:-$(cd "$HERE/../../../../../../dolfinx_alex/shared" && pwd)}"
IMG="${IMG:-dolfinx_alex-alex-dolfinx}"
JIT_DIR="${JIT_DIR:-$HERE/results/jit_cache}"
mkdir -p "$JIT_DIR"
launch=()
[[ -n "${NP:-}" ]] && launch=(mpirun -np "$NP")
exec docker run --rm --name "${NAME:-p2-019-$$}" -v "$SHARED":/home:ro -v "$HERE":/study -v "$JIT_DIR":/jit \
  -e XDG_CACHE_HOME=/jit -e OMP_NUM_THREADS=1 -e MPLBACKEND=Agg -e MPLCONFIGDIR=/tmp/mpl -w "${WORKDIR:-/study}" "$IMG" \
  ${launch[@]+"${launch[@]}"} "$@"
