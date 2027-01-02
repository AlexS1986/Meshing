#!/usr/bin/env bash
# Bruchlauf mit Auslesung auf dem 068-Beispielnetz, lokal im Container. Kein Cluster.
#   NP=4 STEPS=60 RUN_NAME=mit_auslesung ./run_068_local_MAC.sh --readout iso:... --readout aniso:...
# Werkstoff wie im 068-Lauf vom 14.07.2026: E = 73000, nu = 0.36, Gc = 1, eps_factor = 20, eta = 0.001.
# Alle weiteren Argumente gehen an 00_template/script.py. Ohne --readout laeuft nur der Bruch.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="$(cd "$HERE/../../../../../../dolfinx_alex/shared" && pwd)"
NP="${NP:-4}"; STEPS="${STEPS:-5}"; RUN_NAME="${RUN_NAME:-lauf_$(date +%Y%m%d_%H%M%S)}"
RUN="$HERE/results/$RUN_NAME"
[[ -e "$RUN" ]] && { echo "gibt es schon: $RUN" >&2; exit 1; }
mkdir -p "$RUN/jit_cache"
cp "$HERE"/00_template/*.py "$RUN/"
cp "$SHARED"/scripts/068-ct-scan-fracture-local/input_mesh/dlfx_mesh.{xdmf,h5} "$RUN/"
export NP NAME="p2-$RUN_NAME" JIT_DIR="$RUN/jit_cache" WORKDIR="/study/results/$RUN_NAME"
"$HERE/in_docker_MAC.sh" python3 "/study/results/$RUN_NAME/script.py" --mesh_file dlfx_mesh --lam_param 69012.6050420168 \
  --mue_param 26838.23529411765 --Gc_param 1.0 --material am --fracture-toughness original --eps_factor_param 20.0 --element_order 1 --eta 0.001 \
  --expect_processes "$NP" --max_steps "$STEPS" "$@" > "$RUN/stdout.txt" 2> "$RUN/stderr.txt"
echo "Exit $?" >> "$RUN/stdout.txt"
