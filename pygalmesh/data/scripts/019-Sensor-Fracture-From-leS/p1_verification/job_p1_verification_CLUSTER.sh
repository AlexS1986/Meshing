#!/bin/bash

#SBATCH -J p1-078-verif
#SBATCH -A p0023647
#SBATCH -t 90
#SBATCH -n 96
#SBATCH --mem-per-cpu=4000
#SBATCH -C i02
#SBATCH -N 1
# 96 x 4000 MB wie der Bruchlauf von 016. Den Knotentyp i01 nimmt SLURM seit Dezember 2026
# nicht mehr an ("Constraint i01 is not longer allowed", Probelauf vom 29.12.2026). Deshalb
# i02 (104 Kerne je Knoten), auf einem Knoten: ohne -N 1 verteilt SLURM die 96 Tasks auf
# viele teilbelegte Knoten, dann sagen die Zeiten nichts ueber den Produktionslauf.
# i02 rechnet nur mit OPENBLAS_CORETYPE=SkylakeX richtig; Schritt 3 prueft das mit.
#SBATCH -e /work/scratch/as12vapa/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/%x.err.%j
#SBATCH -o /work/scratch/as12vapa/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/%x.out.%j
#SBATCH --mail-type=END

# P1 (Schritt A des Vortragsplans): Leitungsproblem in 3D und mit MPI im Cluster-Container.
#
#   1. Fall 08 von 078 (3D-Stab mit vorgegebenem Riss) mit 32 und 96 Prozessen auf dem
#      Netz der lokalen Laeufe (177 600 Tetraeder). Vergleich der beiden Laeufe (1e-8) und
#      mit den lokalen Laeufen mit 1, 4 und 8 Prozessen aus 078/local_results_20261229 (1e-6).
#   2. Fall 08 auf einem Netz in der Groesse des Produktionsnetzes (--eps 0.0125:
#      3,7 Mio. Tetraeder) mit 32 und 96 Prozessen, Vergleich der beiden.
#   3. Die Faelle 01-07 von 078 seriell in einer Kopie (suite_run_<JobID>), Vergleich
#      der Zahlen mit den gespeicherten Ergebnissen vom 11.11.2026.
#
# $HOME/dolfinx_alex wird nicht veraendert. alex ist ein Namespace-Paket (kein
# __init__.py); in_container.sh legt die Ordner alex_overlay_* vor den PYTHONPATH des Images:
#   alex_overlay_multiphysics  multiphysics.py                 (Schritte 1-3)
#   alex_overlay_078suite      solution.py, postprocessing.py  (nur Schritt 3: Fall 05 mit
#                              Split braucht NEWTON_TYPE=snes aus dem Mac-Stand)
#
# Exit 0: alle Pruefungen bestanden. Jeder andere Code: Log sichern, nichts neu einreichen.

set -uo pipefail      # bewusst ohne -e: jeder Schritt wird protokolliert, der Code gesammelt

working_directory="$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification"
# Immer aus dem Projektordner unter /work/scratch arbeiten (Apptainer haengt das cwd ein).
cd "$working_directory" || exit 2
# OpenBLAS-Fix fuer i02 (Sapphire Rapids). Nie entfernen.
export OPENBLAS_CORETYPE="${OPENBLAS_CORETYPE:-SkylakeX}"
export APPTAINERENV_OPENBLAS_CORETYPE="${APPTAINERENV_OPENBLAS_CORETYPE:-$OPENBLAS_CORETYPE}"
export SINGULARITYENV_OPENBLAS_CORETYPE="${SINGULARITYENV_OPENBLAS_CORETYPE:-$OPENBLAS_CORETYPE}"

SIM_CONTAINER="$HOME/dolfinx_alex/alex-dolfinx.sif"
SIM_BIND="$HOME/dolfinx_alex/shared:/home,$working_directory:$working_directory"
CASE_DIR="$working_directory/078"
IN_CONTAINER="$working_directory/in_container.sh"
PY_MF="$working_directory/alex_overlay_multiphysics"
PY_SUITE="$working_directory/alex_overlay_078suite:$working_directory/alex_overlay_multiphysics"
CASE=08_conduction_bar_3d_mpi
job_id="${SLURM_JOB_ID:-manual}"
status=0

run_container() { # ntasks overlay-ordner workdir command...
  local ntasks="$1" overlay="$2" chdir="$3"
  shift 3
  srun -n "$ntasks" --chdir="$chdir" bash -lc '
    overlay="$1"
    bind_paths="$2"
    container="$3"
    in_container="$4"
    shift 4
    export OPENBLAS_CORETYPE="${OPENBLAS_CORETYPE:-SkylakeX}"
    export APPTAINERENV_OPENBLAS_CORETYPE="$OPENBLAS_CORETYPE"
    export APPTAINERENV_ALEX_OVERLAY="$overlay"
    apptainer exec --bind "$bind_paths" "$container" bash "$in_container" "$@"
  ' bash "$overlay" "$SIM_BIND" "$SIM_CONTAINER" "$IN_CONTAINER" "$@"
}

step() { echo; echo "=== $(date '+%F %T')  $*"; }

step "0. Vorpruefung: Kopien und Paketpfade"
echo "Job $job_id auf $(hostname), Konto ${SLURM_JOB_ACCOUNT:-?}, Knoten ${SLURM_JOB_NODELIST:-?}, Tasks ${SLURM_NTASKS:-?}"
echo "CPU: $(lscpu | sed -n 's/^Model name: *//p' | head -n 1), OPENBLAS_CORETYPE=$OPENBLAS_CORETYPE"
sha256sum -c SHA256SUMS --quiet || { echo "FEHLER: SHA256SUMS stimmt nicht"; status=1; }
run_container 1 "$PY_MF" "$CASE_DIR" python3 -c '
import inspect, alex.multiphysics as mf, alex.solution as sol, alex.linearelastic as le, dolfinx
print("dolfinx", dolfinx.__version__)
print("multiphysics:", mf.__file__)
print("solution    :", sol.__file__)
print("linearelastic:", le.__file__)
assert "tolerance" in inspect.signature(mf.evaluate_at_points).parameters
assert sol.__file__.startswith("/home/utils/"), "Fall 08 soll mit solution.py des Cluster-Baums laufen"
' || { echo "FEHLER: Paketpfade"; status=1; }

step "1. Fall 08, Netz der lokalen Laeufe, 32 und 96 Prozesse"
# Die Ergebnisse der lokalen Laeufe liegen in local_results_20261229 (ein Ordner "results" ist
# im Repo ignoriert). Fall 08 schreibt nach results; dort werden sie fuer den Vergleich gebraucht.
mkdir -p "$CASE_DIR/results"
cp "$CASE_DIR"/local_results_20261229/${CASE}_np[148].json "$CASE_DIR/results/" || status=1
for np in 32 96; do
  log="$CASE_DIR/results/${CASE}_np${np}.log"
  if run_container "$np" "$PY_MF" "$CASE_DIR" python3 "$CASE.py" > "$log" 2>&1; then
    echo "PASS  $CASE, $np Prozesse"
  else
    echo "FAIL  $CASE, $np Prozesse (siehe $log)"; status=1
  fi
  grep -n "^mesh:\|^times:\|ALL PASSED\|SOME CHECKS FAILED" "$log"
done
# Streng (1e-8): nur die beiden Cluster-Laeufe gegeneinander.
run_container 1 "$PY_MF" "$CASE_DIR" python3 "$CASE.py" --compare --min_processes 32 \
  | tee "$CASE_DIR/results/${CASE}_compare_from32.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1
# Alle fuenf Prozesszahlen, also auch Mac (aarch64) gegen Cluster (x86): Toleranz 1e-6, weil
# sich zwei Architekturen in den Faellen 01-07 um bis zu 4e-8 unterschieden haben.
run_container 1 "$PY_MF" "$CASE_DIR" python3 "$CASE.py" --compare --tol_partition 1.0e-6 \
  | tee "$CASE_DIR/results/${CASE}_compare_all.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1

step "2. Fall 08, Netz in Produktionsgroesse (--eps 0.0125), 32 und 96 Prozesse"
for np in 32 96; do
  log="$CASE_DIR/results/${CASE}_eps00125_np${np}.log"
  if run_container "$np" "$PY_MF" "$CASE_DIR" python3 "$CASE.py" --eps 0.0125 --tag _eps00125 > "$log" 2>&1; then
    echo "PASS  $CASE --eps 0.0125, $np Prozesse"
  else
    echo "FAIL  $CASE --eps 0.0125, $np Prozesse (siehe $log)"; status=1
  fi
  grep -n "^mesh:\|^times:\|ALL PASSED\|SOME CHECKS FAILED" "$log"
done
run_container 1 "$PY_MF" "$CASE_DIR" python3 "$CASE.py" --compare --tag _eps00125 \
  | tee "$CASE_DIR/results/${CASE}_eps00125_compare.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1

step "3. Faelle 01-07 seriell in einer Kopie, Vergleich mit den Ergebnissen vom 11.11.2026"
suite_dir="$working_directory/suite_run_${job_id}"
mkdir -p "$suite_dir"
cp "$CASE_DIR"/0[1-7]*.py "$CASE_DIR/mf_common.py" "$CASE_DIR/run_all_local.sh" "$suite_dir/"
# Fall 08 gehoert nicht in diesen Schritt (lief oben parallel): Zeile aus der Kopie nehmen.
sed -i '/08_conduction_bar_3d_mpi/d' "$suite_dir/run_all_local.sh"
run_container 1 "$PY_SUITE" "$suite_dir" python3 -c '
import alex.solution as sol, alex.postprocessing as pp
print("solution      :", sol.__file__)
print("postprocessing:", pp.__file__)
assert hasattr(sol, "SNESNewtonSolver"), "solution.py ohne SNES: Fall 05 mit Split liefe mit dem falschen Loeser"
' || { echo "FEHLER: Paketpfade der Suite"; status=1; }
run_container 1 "$PY_SUITE" "$suite_dir" env NO_DOCKER=1 bash run_all_local.sh || status=1
run_container 1 "$PY_SUITE" "$working_directory" python3 compare_suite_results.py \
  "$suite_dir/results" "$CASE_DIR/reference_results_20261111" \
  | tee "$working_directory/suite_compare_${job_id}.txt"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1

step "Ende, Exit-Code $status"
exit $status
