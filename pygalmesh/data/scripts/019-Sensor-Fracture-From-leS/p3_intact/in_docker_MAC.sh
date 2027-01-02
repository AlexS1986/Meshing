#!/usr/bin/env bash
# Befehl im lokalen Container alex-dolfinx, nur fuer den Mac. NP=8 ./in_docker_MAC.sh python3 ...
# /study = Ordner 019, /home = dolfinx_alex/shared (nur lesen), /netze = Ordner MESHES (nur lesen).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="${SHARED:-$(cd "$HERE/../../../../../../dolfinx_alex/shared" && pwd)}"
mkdir -p "$HERE/results/jit_cache"
launch=(); [[ -n "${NP:-}" ]] && launch=(mpirun -np "$NP")
exec docker run --rm --name "${NAME:-p3-019-$$}" -v "$SHARED":/home:ro -v "$HERE/..":/study \
  ${MESHES:+-v "$MESHES":/netze:ro} -v "$HERE/results/jit_cache":/jit -e XDG_CACHE_HOME=/jit -e OMP_NUM_THREADS=1 \
  -e PYTHONDONTWRITEBYTECODE=1 -w /study/p3_intact "${IMG:-dolfinx_alex-alex-dolfinx}" ${launch[@]+"${launch[@]}"} "$@"
