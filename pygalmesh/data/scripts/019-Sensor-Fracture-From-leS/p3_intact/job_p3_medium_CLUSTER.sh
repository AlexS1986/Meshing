#!/bin/bash

#SBATCH -J p3-intact-medium
#SBATCH -A p0023647
#SBATCH -t 40
#SBATCH -n 32
#SBATCH --mem-per-cpu=4000
#SBATCH -C i02
#SBATCH -N 1
# Ein Knoten i02 (i01 nimmt SLURM seit Dezember 2026 nicht mehr an), 32 Prozesse: mehr helfen dem
# direkten Loeser nicht (Job 60097500: 18,3 s mit 32, 18,7 s mit 96 Prozessen).
#SBATCH -e /work/scratch/as12vapa/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p3_intact/%x.err.%j
#SBATCH -o /work/scratch/as12vapa/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p3_intact/%x.out.%j
#SBATCH --mail-type=END

# P3 auf dem 016-Netz medium: Widerstand ohne Riss (Bezugswert R0 fuer P4 und P5). Die vier
# 017-Netze sind lokal gerechnet (local_results_20270102), sie liegen nicht auf dem Cluster.
#
#   0. Vorpruefung wie in P1: Pruefsummen (Skripte, Netz), Uebersetzungs-Cache, Startprobe von MPI.
#   1. Netz bereinigen und pruefen. Das Netz aus Job 60023993 hat 2 frei schwebende Teile und 511
#      Nebenteile, die nur ueber Knoten oder Kanten haengen (Befund 02.01.2027). ../clean_mesh.py
#      entfernt sie nach der Regel von 017 (1440 Zellen, 0,02 % des Volumens) und schreibt ein neues
#      Netz nach mesh_medium_clean_<JobID>. Danach: ein zusammenhaengender Teil, Schale wie
#      angenommen, relative Dichte.
#   2. R0 in x, y, z auf dem bereinigten Netz mit cg_hypre und MUMPS, mit 32 und 16 Prozessen. Loeser
#      und Prozesszahl muessen auf 1e-8 dasselbe geben. Dazu der Vollblock gleicher Masse und, nur
#      zur Information, das urspruengliche Netz (singulaer, deshalb nur mit cg_hypre).
#   3. Offener Punkt aus P2: sperrt der diffuse Riss auf diesem Netz bei epsilon = 1,03206 mm den
#      Strom? Riss ueber die halbe und die ganze Breite, Strom in y, isotrope und anisotrope Form,
#      mit beiden Loesern. Geprueft wird die isotrope Form (R/R0 > 1e4 bei ganzem Riss) und dass die
#      Loeser uebereinstimmen; die Werte der anisotropen Form stehen nur im Bericht.
#
# Die Bausteine fuer Container, Cache und MPI-Start sind aus dem bestandenen Job 60097500
# uebernommen (p1_verification/job_p1_verification_CLUSTER.sh, Begruendungen dort im Kopf).
# Alle Textergebnisse liegen in cluster_results_<JobID>. Das urspruengliche Netz wird nur gelesen.
#
# Exit 0: alle Pruefungen bestanden. 1: eine nicht bestanden. 2: Ordner oder Netz fehlt.
# 3: keine Startart von MPI verbindet die Prozesse. 4: der Container benutzt den Cache des Jobs
# nicht. Bei jedem Code ausser 0: Log sichern, nichts neu einreichen.

set -uo pipefail      # bewusst ohne -e: jeder Schritt wird protokolliert, der Code gesammelt

study_directory="$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS"
working_directory="$study_directory/p3_intact"
# Immer aus dem Projektordner unter /work/scratch arbeiten (Apptainer haengt das cwd ein).
cd "$working_directory" || exit 2
# OpenBLAS-Fix fuer i02 (Sapphire Rapids). Nie entfernen.
export OPENBLAS_CORETYPE="${OPENBLAS_CORETYPE:-SkylakeX}"
export APPTAINERENV_OPENBLAS_CORETYPE="${APPTAINERENV_OPENBLAS_CORETYPE:-$OPENBLAS_CORETYPE}"
export SINGULARITYENV_OPENBLAS_CORETYPE="${SINGULARITYENV_OPENBLAS_CORETYPE:-$OPENBLAS_CORETYPE}"

MESH_DIR="$HPC_SCRATCH/pygalmesh/data/resources/generated_meshes/JM-25-77/leS-reduce-4/JM-25-77_les_fracture_medium_segmented/subvolume_x0_y0"
MESH_SHA=69bf94f91c43b3addb0560b6d1543c778e8cbabea4f47219b8031205e5d38e99   # dlfx_mesh.h5, Job 60023993
CLEAN_SHA=3906d05e80b10308f993f2584349f613a1a61ea233c25a694dd56763d19de000  # bereinigt, Probe vom 02.01.2027
EPSILON=1.03206
SHELL_XYZ="4.008 0.4008 0.4008"
[[ -f "$MESH_DIR/dlfx_mesh.h5" && -f "$MESH_DIR/dlfx_mesh.xdmf" ]] || { echo "FEHLER: Netz fehlt: $MESH_DIR"; exit 2; }

SIM_CONTAINER="$HOME/dolfinx_alex/alex-dolfinx.sif"
SIM_BIND_BASE="$HOME/dolfinx_alex/shared:/home,$study_directory:$study_directory,$MESH_DIR:$MESH_DIR:ro"
SIM_BIND="$SIM_BIND_BASE"
IN_CONTAINER="$study_directory/p1_verification/in_container.sh"
PY_MF="$study_directory/p1_verification/alex_overlay_multiphysics"
job_id="${SLURM_JOB_ID:-manual}"
ntasks_job="${SLURM_NTASKS:-32}"
RES="$working_directory/cluster_results_${job_id}"
CLEAN="$working_directory/mesh_medium_clean_${job_id}"
mkdir -p "$RES" || exit 2
status=0
TMO=0                 # Zeitgrenze je Aufruf in Sekunden (0 = keine); je Schritt gesetzt
MPI_LAUNCH=""         # mpirun oder pmi2, in Schritt 0 gewaehlt

# Leerer Uebersetzungs-Cache fuer diesen Job (Begruendung im Kopf). Zuerst auf der lokalen Platte
# des Knotens (/tmp); ist er dort nicht benutzbar (Schritt 0 prueft Anlegen, Uebersetzen und Laden),
# im Arbeitsordner auf dem Scratch.
JIT_CACHE=""
use_cache() { # Ordner
  JIT_CACHE="$1"
  export APPTAINERENV_XDG_CACHE_HOME="$JIT_CACHE"
  export SINGULARITYENV_XDG_CACHE_HOME="$JIT_CACHE"
  SIM_BIND="$SIM_BIND_BASE,$JIT_CACHE:$JIT_CACHE"
}
JIT_CACHE_TMP="$(mktemp -d "/tmp/fenics_jit_${job_id}_XXXXXX" 2>/dev/null)" || JIT_CACHE_TMP=""
JIT_CACHE_SCRATCH="$working_directory/jit_cache_${job_id}"
if [[ -n "$JIT_CACHE_TMP" ]]; then
  use_cache "$JIT_CACHE_TMP"
else
  mkdir -p "$JIT_CACHE_SCRATCH" || exit 2
  use_cache "$JIT_CACHE_SCRATCH"
fi
cleanup() { case "$JIT_CACHE_TMP" in /tmp/fenics_jit_*) rm -rf -- "$JIT_CACHE_TMP" ;; esac; }
trap cleanup EXIT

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
    mpirun) batch_container "$PY_MF" "$working_directory" mpirun -launcher fork -rmk user -n 4 python3 -c "$PROBE" ;;
    pmi2)   srun_container "--mpi=pmi2" 4 "$PY_MF" "$working_directory" python3 -c "$PROBE" ;;
    srun)   srun_container "" 4 "$PY_MF" "$working_directory" python3 -c "$PROBE" ;;
  esac 2>&1 | grep "^MPISIZE" | sort | uniq -c | sed 's/^ *//' | tr '\n' ';'
}

# Prueft im Container: DOLFINx benutzt den Cache des Jobs, und ein Formular laesst sich dort
# uebersetzen und laden (scheitert z. B., wenn /tmp ohne Ausfuehrungsrecht eingehaengt ist).
CHECK_CACHE='import os, pathlib, sys, time
from mpi4py import MPI
import ufl, dolfinx.jit
from dolfinx import fem, mesh
want = pathlib.Path(sys.argv[1]) / "fenics"
have = pathlib.Path(dolfinx.jit.get_options()["cache_dir"])
assert have == want, f"DOLFINx benutzt {have}, erwartet {want}"
before = len(os.listdir(have)) if have.exists() else 0
t0 = time.time()
msh = mesh.create_unit_interval(MPI.COMM_SELF, 4)
V = fem.FunctionSpace(msh, ("Lagrange", 1))
u, v = ufl.TrialFunction(V), ufl.TestFunction(V)
fem.form(ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx)
t1 = time.time()
fem.form(ufl.inner(ufl.grad(u), ufl.grad(v)) * ufl.dx)
print(f"JIT-Cache ({sys.argv[2]}): {have}, Eintraege vorher {before}, nachher {len(os.listdir(have))}, "
      f"erstes Formular {t1 - t0:.2f} s, Wiederholung {time.time() - t1:.3f} s")'

check_cache() { # prueft beide Wege in den Container: ueber srun und aus der Batch-Shell
  run_container 1 "$PY_MF" "$working_directory" python3 -c "$CHECK_CACHE" "$JIT_CACHE" "ueber srun" \
    && batch_container "$PY_MF" "$working_directory" python3 -c "$CHECK_CACHE" "$JIT_CACHE" "aus der Batch-Shell"
}

step() { echo; echo "=== $(date '+%F %T')  $*"; }

run_logged() { # np log command...   (MPI-Lauf, Ausgabe ins Log, Kurzfassung ins Jobprotokoll)
  local np="$1" log="$RES/$2" t0=$SECONDS rc
  shift 2
  run_mpi "$np" "$PY_MF" "$working_directory" "$@" > "$log" 2>&1
  rc=$?
  echo "$([[ $rc -eq 0 ]] && echo PASS || echo FAIL)  $(basename "$log"), $np Prozesse, Exit $rc (124 = Zeitgrenze $TMO s), $((SECONDS - t0)) s"
  [[ $rc -eq 0 ]] || { status=1; tail -n 15 "$log"; }
  grep "^MPI:\|^mesh:\|^cg_hypre\|^mumps\|^foam\|^rho\|R0 =\|FAIL\|ALL PASSED" "$log"
}

serial() { # command...   (seriell im Container)
  run_mpi 1 "$PY_MF" "$working_directory" "$@"
}

step "0. Vorpruefung: Pruefsummen, Paketpfade, Uebersetzungs-Cache, Startart von MPI"
echo "Job $job_id auf $(hostname), Konto ${SLURM_JOB_ACCOUNT:-?}, Knoten ${SLURM_JOB_NODELIST:-?}, Tasks $ntasks_job"
echo "CPU: $(lscpu | sed -n 's/^Model name: *//p' | head -n 1), OPENBLAS_CORETYPE=$OPENBLAS_CORETYPE, Kerne der Batch-Shell: $(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
( cd "$study_directory" && sha256sum -c p3_intact/SHA256SUMS --quiet ) || { echo "FEHLER: SHA256SUMS stimmt nicht"; exit 2; }
echo "$MESH_SHA  $MESH_DIR/dlfx_mesh.h5" | sha256sum -c --quiet || { echo "FEHLER: das Netz ist nicht das aus Job 60023993"; exit 2; }
TMO=300
if ! check_cache && [[ "$JIT_CACHE" != "$JIT_CACHE_SCRATCH" ]]; then
  echo "Der Cache unter /tmp ist nicht benutzbar; Ausweichen auf $JIT_CACHE_SCRATCH"
  mkdir -p "$JIT_CACHE_SCRATCH" && use_cache "$JIT_CACHE_SCRATCH"
  check_cache || JIT_CACHE=""
elif [[ "$JIT_CACHE" == "$JIT_CACHE_SCRATCH" ]]; then
  check_cache || JIT_CACHE=""
fi
if [[ -z "$JIT_CACHE" ]]; then
  echo "FEHLER: der Container benutzt keinen eigenen Uebersetzungs-Cache. Mit dem alten Cache"
  echo "        (502 719 Dateien) reichen die Zeitgrenzen nicht. Der Job endet, ohne zu rechnen."
  step "Ende, Exit-Code 4"
  exit 4
fi
echo "Uebersetzungs-Cache des Jobs: $JIT_CACHE"

TMO=180
res_mpirun="$(probe mpirun)"
res_pmi2="$(probe pmi2)"
echo "Startprobe mit 4 Prozessen (verbunden = '1 MPISIZE 4 ...'):"
echo "  mpirun im Container : ${res_mpirun:-keine Ausgabe}"
echo "  srun --mpi=pmi2     : ${res_pmi2:-keine Ausgabe}"
re_connected='^1 MPISIZE 4 CPUs ([0-9]+);$'
if [[ "$res_mpirun" =~ $re_connected ]] && (( BASH_REMATCH[1] >= ntasks_job )); then
  MPI_LAUNCH=mpirun
elif [[ "$res_pmi2" =~ $re_connected ]]; then
  MPI_LAUNCH=pmi2
fi
if [[ -z "$MPI_LAUNCH" ]]; then
  echo "FEHLER: keine Startart liefert einen MPI-Lauf mit 4 verbundenen Prozessen."
  step "Ende, Exit-Code 3"
  exit 3
fi
echo "Gewaehlte Startart: $MPI_LAUNCH"
serial python3 -c 'import alex.multiphysics as mf; print("multiphysics:", mf.__file__); assert "alex_overlay_multiphysics" in mf.__file__' || status=1

step "1. Netz medium bereinigen; Zusammenhang, Schale, relative Dichte"
TMO=300
serial python3 ../clean_mesh.py "$MESH_DIR/dlfx_mesh.h5" "$CLEAN" || { echo "FEHLER: Bereinigen des Netzes"; exit 1; }
cp "$CLEAN/clean_report.json" "$RES/"
echo "$CLEAN_SHA  $CLEAN/dlfx_mesh.h5" | sha256sum -c --quiet || { echo "FEHLER: das bereinigte Netz weicht von der Probe ab"; status=1; }
# shellcheck disable=SC2086
serial python3 check_foam_mesh.py "$CLEAN/dlfx_mesh.h5" --thickness $SHELL_XYZ --out "$RES/mesh_medium.json" || status=1

step "2. R0 ohne Riss, zwei Loeser, 32 und 16 Prozesse, dazu der Vollblock"
TMO=600
for np in 32 16; do
  # shellcheck disable=SC2086
  run_logged "$np" "016_medium_np$np.log.txt" python3 intact_resistance.py --mesh "$CLEAN/dlfx_mesh.xdmf" --thickness $SHELL_XYZ \
    --epsilon "$EPSILON" --solver cg_hypre mumps --expect_processes "$np" --name 016_JM-25-77_medium --out "$RES/016_medium_np$np.json"
done
serial python3 summarize_p3.py --compare "$RES/016_medium_np32.json" "$RES/016_medium_np16.json" 1e-8 || status=1
box="$(serial python3 -c 'import json,sys; print(*json.load(open(sys.argv[1]))["box_mm"])' "$RES/mesh_medium.json" | tail -n 1)"
# shellcheck disable=SC2086
run_logged 32 block_medium.log.txt python3 intact_resistance.py --block $box --thickness $SHELL_XYZ --cells 48 \
  --epsilon "$EPSILON" --expect_processes 32 --name Vollblock_medium --out "$RES/block_medium.json"
serial python3 summarize_p3.py "$RES/tabelle_medium.md" "$RES/016_medium_np32.json:$RES/block_medium.json" || status=1

echo "Zur Information, zaehlt nicht fuer den Exit-Code: urspruengliches Netz mit losen Teilen"
before=$status
# shellcheck disable=SC2086
run_logged 32 info_medium_ohne_filter.log.txt python3 intact_resistance.py --mesh "$MESH_DIR/dlfx_mesh.xdmf" --thickness $SHELL_XYZ \
  --epsilon "$EPSILON" --expect_processes 32 --name 016_medium_ohne_Filter --out "$RES/info_medium_ohne_filter.json"
status=$before

step "3. Sperrt der diffuse Riss auf medium? epsilon = $EPSILON mm, Strom in y"
TMO=900
for solver in mumps cg_hypre; do
  run_logged 32 "tight_medium_$solver.log.txt" python3 ../p2_readout/check_crack_tightness.py --case foam --mesh "$CLEAN/dlfx_mesh.xdmf" \
    --eps "$EPSILON" --a 0.5 1.0 --solver "$solver" --expect_processes 32 --out "$RES/tight_medium_$solver.json"
done
serial python3 summarize_p3.py --tight "$RES/tight_medium_mumps.json" "$RES/tight_medium_cg_hypre.json" || status=1

echo "Uebersetzungs-Cache am Ende: $(find "$JIT_CACHE" -type f | wc -l) Dateien, $(du -sh "$JIT_CACHE" | cut -f1)"
step "Ende, Exit-Code $status"
exit $status
