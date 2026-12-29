#!/usr/bin/env bash
# 078 case 08 with several numbers of processes, then the comparison of the result files
# (R and the probe potentials must not depend on the partition).
#
# In the alex-dolfinx container (run from anywhere on the Mac):
#     ./run_08_mpi_local.sh                                   default mesh, 1, 4 and 8 processes
#     NP_LIST="1 4 8" ./run_08_mpi_local.sh --eps 0.025 --tag _eps0025
# Inside the container or in any environment with dolfinx 0.7.3 and alex on the PYTHONPATH:
#     NO_DOCKER=1 ./run_08_mpi_local.sh
# All arguments go to 08_conduction_bar_3d_mpi.py. Runs that belong together need the same --tag.
# Runtime on the Mac: default mesh (177 600 tetrahedra) about 20 s per run.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED="$(cd "$HERE/../.." && pwd)"
IMG="${IMG:-dolfinx_alex-alex-dolfinx}"
NP_LIST="${NP_LIST:-1 4 8}"
CASE=08_conduction_bar_3d_mpi
TAG=""
prev=""
for arg in "$@"; do
  [[ "$prev" == "--tag" ]] && TAG="$arg"
  prev="$arg"
done
mkdir -p "$HERE/results"
status=0
in_env() { # command...
  if [[ -n "${NO_DOCKER:-}" ]]; then
    (cd "$HERE" && env OMP_NUM_THREADS=1 "$@")
  else
    docker run --rm -e OMP_NUM_THREADS=1 -v "$SHARED":/home -w /home/scripts/078-multifunctional-extension "$IMG" "$@"
  fi
}
for np in $NP_LIST; do
  log="$HERE/results/${CASE}${TAG}_np${np}.log"
  in_env mpirun -np "$np" python3 "$CASE.py" --expect_processes "$np" "$@" > "$log" 2>&1
  rc=$?
  if [[ $rc -eq 0 ]]; then echo "PASS  $CASE$TAG, $np process(es)"; else echo "FAIL  $CASE$TAG, $np process(es) (exit $rc, see $log)"; status=1; fi
done
in_env python3 "$CASE.py" --compare "$@" | tee "$HERE/results/${CASE}${TAG}_compare.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1
exit $status
