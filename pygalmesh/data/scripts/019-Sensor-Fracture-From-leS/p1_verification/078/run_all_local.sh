#!/usr/bin/env bash
# 078: all verification cases of the multifunctional extension, serial, one after the other.
#
# In the alex-dolfinx container (run from anywhere on the Mac):
#     ./run_all_local.sh
# Inside the container or in any environment with dolfinx 0.7.3 and alex on the PYTHONPATH:
#     NO_DOCKER=1 ./run_all_local.sh
# Runtime: about 3 minutes in the container on the Mac (case 02: 0.5 min, case 06: 1 min).
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="$(cd "$HERE/../.." && pwd)"
IMG="${IMG:-dolfinx_alex-alex-dolfinx}"
mkdir -p "$HERE/results"
status=0
run() { # tag script args...
  local tag=$1; shift
  local env_args=()
  while [[ "$1" == *=* ]]; do env_args+=("$1"); shift; done
  if [[ -n "${NO_DOCKER:-}" ]]; then
    (cd "$HERE" && env "${env_args[@]}" python3 "$@" > "results/$tag.log" 2>&1)
  else
    local docker_env=()
    for e in "${env_args[@]}"; do docker_env+=(-e "$e"); done
    docker run --rm "${docker_env[@]}" -v "$SHARED":/home -w /home/scripts/078-multifunctional-extension "$IMG" \
      python3 "$@" > "$HERE/results/$tag.log" 2>&1
  fi
  local rc=$?
  if [[ $rc -eq 0 ]]; then echo "PASS  $tag"; else echo "FAIL  $tag (exit $rc, see results/$tag.log)"; status=1; fi
}
run 01_conduction_bar                      MPLBACKEND=Agg 01_conduction_bar.py
run 02_potential_drop_static_crack         MPLBACKEND=Agg 02_potential_drop_static_crack.py
run 03_crack_closure_contact               MPLBACKEND=Agg 03_crack_closure_contact.py
run 04_thermal_residual_stress             MPLBACKEND=Agg 04_thermal_residual_stress.py
run 05_bar_fracture_residual_stress        MPLBACKEND=Agg 05_bar_fracture_residual_stress.py
run 05_bar_fracture_residual_stress_split  MPLBACKEND=Agg NEWTON_TYPE=snes 05_bar_fracture_residual_stress.py --split volumetric --tag _split
run 06_surfing_crack_resistance            MPLBACKEND=Agg 06_surfing_crack_resistance.py
run 07_graded_bar_plasticity_resistivity   MPLBACKEND=Agg 07_graded_bar_plasticity_resistivity.py
run 08_conduction_bar_3d_mpi_np1           MPLBACKEND=Agg 08_conduction_bar_3d_mpi.py   # serial; with MPI: run_08_mpi_local.sh
exit $status
