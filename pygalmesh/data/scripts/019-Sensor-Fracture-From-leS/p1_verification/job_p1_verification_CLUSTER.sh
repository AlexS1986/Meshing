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
# i02 rechnet nur mit OPENBLAS_CORETYPE=SkylakeX richtig; Schritt 2 prueft das mit.
#SBATCH -e /work/scratch/as12vapa/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/%x.err.%j
#SBATCH -o /work/scratch/as12vapa/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/%x.out.%j
#SBATCH --mail-type=END

# P1 (Schritt A des Vortragsplans): Leitungsproblem in 3D und mit MPI im Cluster-Container.
#
#   0. Vorpruefung: Kopien, Paketpfade und die Startart von MPI (Startprobe mit 4 Prozessen).
#   1. Fall 08 von 078 (3D-Stab mit vorgegebenem Riss) mit 32 und 96 Prozessen auf dem
#      Netz der lokalen Laeufe (177 600 Tetraeder). Vergleich der beiden Laeufe (1e-8) und
#      mit den lokalen Laeufen mit 1, 4 und 8 Prozessen aus 078/local_results_20261229 (1e-6).
#   2. Die Faelle 01-07 von 078 seriell in einer Kopie (suite_run_<JobID>), Vergleich
#      der Zahlen mit den gespeicherten Ergebnissen vom 11.11.2026.
#   3. Fall 08 auf einem Netz in der Groesse des Produktionsnetzes (--eps 0.0125:
#      3 686 400 Tetraeder) mit 32 und 96 Prozessen, Vergleich der beiden. Steht am Ende,
#      weil seine Laufzeit nicht bekannt ist.
#
# Startart von MPI. Job 60025498 (29.12.2026) hat gezeigt: "srun -n N ... apptainer exec ...
# python3" (so startet auch das Simulationsskript von 016) verbindet die Prozesse hier nicht.
# SLURM gibt PMIx vor, das MPICH im Container ist ohne PMIx gebaut; es entstehen N serielle
# Laeufe, von denen jeder alle Pruefungen besteht. Deshalb:
#   * Startprobe in Schritt 0 fuer drei Startarten; gerechnet wird mit der ersten, die einen
#     Lauf mit 4 verbundenen Prozessen liefert: "mpirun" im Container (wie die lokalen Laeufe),
#     sonst "srun --mpi=pmi2". Liefert keine einen solchen Lauf, endet der Job mit Exit 3.
#   * Fall 08 laeuft mit --expect_processes und bricht ab, wenn MPI eine andere Zahl meldet.
#
# $HOME/dolfinx_alex wird nicht veraendert. alex ist ein Namespace-Paket (kein
# __init__.py); in_container.sh legt die Ordner alex_overlay_* vor den PYTHONPATH des Images:
#   alex_overlay_multiphysics  multiphysics.py                 (alle Schritte)
#   alex_overlay_078suite      solution.py, postprocessing.py  (nur Schritt 2: Fall 05 mit
#                              Split braucht NEWTON_TYPE=snes aus dem Mac-Stand)
#
# Exit 0: alle Pruefungen bestanden. 1: eine Pruefung nicht bestanden. 2: Arbeitsordner fehlt.
# 3: keine Startart von MPI verbindet die Prozesse. Bei jedem Code ausser 0: Log sichern,
# nichts neu einreichen.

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
ntasks_job="${SLURM_NTASKS:-96}"
status=0
TMO=0                 # Zeitgrenze je Aufruf in Sekunden (0 = keine); je Schritt gesetzt
MPI_LAUNCH=""         # mpirun oder pmi2, in Schritt 0 gewaehlt

# Befehl im Container, gestartet in der Shell von bash -lc (PATH wie in den Jobs von 016).
IN_SHELL='
  overlay="$1"; bind_paths="$2"; container="$3"; in_container="$4"; shift 4
  export OPENBLAS_CORETYPE="${OPENBLAS_CORETYPE:-SkylakeX}"
  export APPTAINERENV_OPENBLAS_CORETYPE="$OPENBLAS_CORETYPE"
  export APPTAINERENV_ALEX_OVERLAY="$overlay"
  apptainer exec --bind "$bind_paths" "$container" bash "$in_container" "$@"
'

srun_container() { # "<weitere srun-Optionen>" ntasks overlay-ordner workdir command...
  local extra="$1" ntasks="$2" overlay="$3" chdir="$4"
  shift 4
  # shellcheck disable=SC2086
  timeout -k 20 "$TMO" srun $extra -n "$ntasks" --chdir="$chdir" \
    bash -lc "$IN_SHELL" bash "$overlay" "$SIM_BIND" "$SIM_CONTAINER" "$IN_CONTAINER" "$@"
}

run_container() { # ntasks overlay-ordner workdir command...   (ein Prozess je Task, kein MPI-Verbund)
  srun_container "" "$@"
}

batch_container() { # overlay-ordner workdir command...   (ein Container in der Batch-Shell)
  local overlay="$1" chdir="$2"
  shift 2
  ( cd "$chdir" && timeout -k 20 "$TMO" \
      bash -lc "$IN_SHELL" bash "$overlay" "$SIM_BIND" "$SIM_CONTAINER" "$IN_CONTAINER" "$@" < /dev/null )
}

run_mpi() { # np overlay-ordner workdir command...   (ein MPI-Lauf mit np verbundenen Prozessen)
  local np="$1" overlay="$2" chdir="$3"
  shift 3
  case "$MPI_LAUNCH" in
    mpirun) batch_container "$overlay" "$chdir" mpirun -launcher fork -rmk user -n "$np" "$@" ;;
    pmi2)   srun_container "--mpi=pmi2" "$np" "$overlay" "$chdir" "$@" ;;
    *)      echo "FEHLER: keine Startart gewaehlt"; return 3 ;;
  esac
}

PROBE='from mpi4py import MPI
import os
c = MPI.COMM_WORLD
if c.rank == 0:
    print("MPISIZE", c.size, "CPUs", len(os.sched_getaffinity(0)), flush=True)'

probe() { # Startart -> "<Anzahl gleicher Zeilen> MPISIZE <Groesse> CPUs <Kerne>;" je Sorte Zeile
  case "$1" in
    mpirun) batch_container "$PY_MF" "$CASE_DIR" mpirun -launcher fork -rmk user -n 4 python3 -c "$PROBE" ;;
    pmi2)   srun_container "--mpi=pmi2" 4 "$PY_MF" "$CASE_DIR" python3 -c "$PROBE" ;;
    srun)   srun_container "" 4 "$PY_MF" "$CASE_DIR" python3 -c "$PROBE" ;;
  esac 2>&1 | grep "^MPISIZE" | sort | uniq -c | sed 's/^ *//' | tr '\n' ';'
}

run_case08() { # np tag weitere Argumente von Fall 08...
  local np="$1" tag="$2"
  shift 2
  local log="$CASE_DIR/results/${CASE}${tag}_np${np}.log"
  local json="$CASE_DIR/results/${CASE}${tag}_np${np}.json"
  local t0=$SECONDS rc
  rm -f "$json"
  run_mpi "$np" "$PY_MF" "$CASE_DIR" python3 "$CASE.py" --expect_processes "$np" ${tag:+--tag "$tag"} "$@" > "$log" 2>&1
  rc=$?
  if [[ $rc -eq 0 && -f "$json" ]] && grep -q "^MPI: $np process(es)$" "$log"; then
    echo "PASS  $CASE${tag}, $np Prozesse, $((SECONDS - t0)) s"
  else
    echo "FAIL  $CASE${tag}, $np Prozesse, Exit $rc (124 = Zeitgrenze $TMO s), $((SECONDS - t0)) s, siehe $log"
    tail -n 5 "$log"
    status=1
  fi
  grep -n "^MPI:\|^mesh:\|^times:\|ALL PASSED\|SOME CHECKS FAILED" "$log" | head -n 12
}

step() { echo; echo "=== $(date '+%F %T')  $*"; }

step "0. Vorpruefung: Kopien, Paketpfade, Startart von MPI"
echo "Job $job_id auf $(hostname), Konto ${SLURM_JOB_ACCOUNT:-?}, Knoten ${SLURM_JOB_NODELIST:-?}, Tasks $ntasks_job"
echo "CPU: $(lscpu | sed -n 's/^Model name: *//p' | head -n 1), OPENBLAS_CORETYPE=$OPENBLAS_CORETYPE, Kerne der Batch-Shell: $(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
sha256sum -c SHA256SUMS --quiet || { echo "FEHLER: SHA256SUMS stimmt nicht"; status=1; }
TMO=300
run_container 1 "$PY_MF" "$CASE_DIR" python3 -c '
import inspect, alex.multiphysics as mf, alex.solution as sol, alex.linearelastic as le, dolfinx
print("dolfinx", dolfinx.__version__)
print("multiphysics:", mf.__file__)
print("solution    :", sol.__file__)
print("linearelastic:", le.__file__)
assert "tolerance" in inspect.signature(mf.evaluate_at_points).parameters
assert sol.__file__.startswith("/home/utils/"), "Fall 08 soll mit solution.py des Cluster-Baums laufen"
' || { echo "FEHLER: Paketpfade"; status=1; }

TMO=180
res_mpirun="$(probe mpirun)"
res_pmi2="$(probe pmi2)"
res_srun="$(probe srun)"
echo "Startprobe mit 4 Prozessen (Anzahl gleicher Zeilen, dann die Zeile; verbunden = '1 MPISIZE 4 ...'):"
echo "  mpirun im Container : ${res_mpirun:-keine Ausgabe}"
echo "  srun --mpi=pmi2     : ${res_pmi2:-keine Ausgabe}"
echo "  srun (wie 016)      : ${res_srun:-keine Ausgabe}"
re_connected='^1 MPISIZE 4 CPUs ([0-9]+);$'
if [[ "$res_mpirun" =~ $re_connected ]] && (( BASH_REMATCH[1] >= ntasks_job )); then
  MPI_LAUNCH=mpirun
elif [[ "$res_pmi2" =~ $re_connected ]]; then
  MPI_LAUNCH=pmi2
fi
if [[ -z "$MPI_LAUNCH" ]]; then
  echo "FEHLER: keine Startart liefert einen MPI-Lauf mit 4 verbundenen Prozessen (mpirun braucht dazu"
  echo "        mindestens $ntasks_job Kerne in der Batch-Shell). Der Job endet, ohne zu rechnen."
  step "Ende, Exit-Code 3"
  exit 3
fi
echo "Gewaehlte Startart: $MPI_LAUNCH"

# Ergebnisse eines frueheren Jobs nicht mit denen dieses Jobs mischen.
if [[ -d "$CASE_DIR/results" ]]; then
  mv "$CASE_DIR/results" "$CASE_DIR/results_before_${job_id}"
  echo "Vorhandenen Ordner 078/results nach 078/results_before_${job_id} verschoben."
fi
mkdir -p "$CASE_DIR/results"

step "1. Fall 08, Netz der lokalen Laeufe, 32 und 96 Prozesse"
# Die Ergebnisse der lokalen Laeufe liegen in local_results_20261229 (ein Ordner "results" ist
# im Repo ignoriert). Fall 08 schreibt nach results; dort werden sie fuer den Vergleich gebraucht.
cp "$CASE_DIR"/local_results_20261229/${CASE}_np[148].json "$CASE_DIR/results/" || status=1
TMO=600
for np in 32 96; do
  run_case08 "$np" ""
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

step "2. Faelle 01-07 seriell in einer Kopie, Vergleich mit den Ergebnissen vom 11.11.2026"
suite_dir="$working_directory/suite_run_${job_id}"
mkdir -p "$suite_dir"
cp "$CASE_DIR"/0[1-7]*.py "$CASE_DIR/mf_common.py" "$CASE_DIR/run_all_local.sh" "$suite_dir/"
# Fall 08 gehoert nicht in diesen Schritt (laeuft parallel): Zeile aus der Kopie nehmen.
sed -i '/08_conduction_bar_3d_mpi/d' "$suite_dir/run_all_local.sh"
TMO=300
run_container 1 "$PY_SUITE" "$suite_dir" python3 -c '
import alex.solution as sol, alex.postprocessing as pp
print("solution      :", sol.__file__)
print("postprocessing:", pp.__file__)
assert hasattr(sol, "SNESNewtonSolver"), "solution.py ohne SNES: Fall 05 mit Split liefe mit dem falschen Loeser"
' || { echo "FEHLER: Paketpfade der Suite"; status=1; }
TMO=1500
t0=$SECONDS
run_container 1 "$PY_SUITE" "$suite_dir" env NO_DOCKER=1 bash run_all_local.sh || status=1
echo "Laufzeit der Faelle 01-07: $((SECONDS - t0)) s"
TMO=300
run_container 1 "$PY_SUITE" "$working_directory" python3 compare_suite_results.py \
  "$suite_dir/results" "$CASE_DIR/reference_results_20261111" \
  | tee "$working_directory/suite_compare_${job_id}.txt"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1

step "3. Fall 08, Netz in Produktionsgroesse (--eps 0.0125), 32 und 96 Prozesse"
TMO=1500
for np in 32 96; do
  run_case08 "$np" _eps00125 --eps 0.0125
done
TMO=300
run_container 1 "$PY_MF" "$CASE_DIR" python3 "$CASE.py" --compare --tag _eps00125 \
  | tee "$CASE_DIR/results/${CASE}_eps00125_compare.log"
[[ ${PIPESTATUS[0]} -eq 0 ]] || status=1

step "Ende, Exit-Code $status"
exit $status
