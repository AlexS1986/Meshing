#!/usr/bin/env bash
# P3 lokal: die vier 017-Netze, je zwei gleichzeitig mit 4 Prozessen, dazu Vollbloecke. Kein Cluster.
#   ./run_local_MAC.sh           Ergebnisse nach results/ (im Repo ignoriert)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
HYPO="$(cd ../../../../../../.. && pwd)"
export MESHES="${MESHES:-$(echo "$HYPO"/Publications/03_Folgepaper*/projects/a02/auswertung_017/daten/netze)}"
[[ -d "$MESHES" ]] || { echo "Netzordner fehlt: $MESHES" >&2; exit 2; }
TH="0.4008 0.6012 0.4008"   # 6, 9, 6 Voxel zu 0,0668 mm (config-*-r4 von 017)
T0=$SECONDS
foam() { # Probe Elektrodentoleranz Namenszusatz
  local p="/netze/JM-25-$1_les_r4_segmented/JM-25-$1_les_r4_segmented_3D/subvolume_x0_y0" out="results/017_JM-25-$1$3" rc=0
  NP=4 NAME="p3-foam-$1$3" ./in_docker_MAC.sh python3 intact_resistance.py --mesh "$p/dlfx_mesh.xdmf" --thickness $TH \
    --electrode_tol "$2" --expect_processes 4 --name "017_JM-25-$1_r4" --out "$out.json" > "$out.log" 2>&1 || rc=$?
  echo "JM-25-$1$3: Exit $rc nach $((SECONDS - T0)) s"
}
block() { # Probe LX LY LZ
  local rc=0
  NP=2 NAME="p3-block-$1" ./in_docker_MAC.sh python3 intact_resistance.py --block "$2" "$3" "$4" --thickness $TH --cells 48 \
    --expect_processes 2 --name "Vollblock_JM-25-$1" --out "results/block_JM-25-$1.json" > "results/block_JM-25-$1.log" 2>&1 || rc=$?
  echo "Vollblock JM-25-$1: Exit $rc nach $((SECONDS - T0)) s"
}
case "${1:-all}" in
  blocks) block 71 19.372 19.5056 17.5684 & block 77 19.7728 19.8396 14.7628 & wait
          block 83 19.5724 19.706 17.6352 & block 88 19.8396 19.706 14.7628 & wait ;;
  foams)  foam 77 0.05 "" & foam 88 0.05 "" & wait; foam 71 0.05 "" & foam 83 0.05 "" & wait ;;
  tol)    foam 77 0.001 _tol0001 & foam 77 0.1 _tol01 & wait ;;
  all)    "./$(basename "$0")" blocks; "./$(basename "$0")" foams; "./$(basename "$0")" tol ;;
esac
