#!/bin/bash
#
# Status der Jobs dieser Studie. Liest nur, aendert nichts.
#
#   "$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/status_CLUSTER.sh" [JobID ...]
#
# Ohne JobID: nur die Queue. Mit JobIDs zusaetzlich je Job: sacct-Zeile, letzte Zeilen der
# .out-Datei, Fehlersuche in der .err-Datei und die letzte Zeile der Graphs- und Newton-Logs,
# die seit dem Jobstart geschrieben wurden.
# Die IDs stehen in JOBS.md.

set -uo pipefail

SCRATCH_SCRIPTS="$HPC_SCRATCH/pygalmesh/data/scripts"
STUDY_DIRS=("$SCRATCH_SCRIPTS/019-Sensor-Fracture-From-leS" "$SCRATCH_SCRIPTS/016-Fracture-From-leS")

echo "== $(date '+%F %T')  Queue von $USER"
squeue -u "$USER" -o "%.10i %.26j %.8T %.10M %.9a %R"

[[ $# -eq 0 ]] && exit 0

ids="$(IFS=,; echo "$*")"
echo
echo "== sacct"
sacct -X -j "$ids" -o JobID,JobName%26,Account,State,Elapsed,ExitCode

for id in "$@"; do
  echo
  echo "== Job $id"
  found=0
  while IFS= read -r -d '' out; do
    found=1
    echo "-- $out (letzte 5 Zeilen)"
    tail -n 5 "$out"
  done < <(find "${STUDY_DIRS[@]}" -maxdepth 3 -name "*.out.$id" -print0 2>/dev/null)
  while IFS= read -r -d '' err; do
    found=1
    # Die Apptainer-Warnung zum Arbeitsverzeichnis ist bekannt und harmlos.
    n="$(grep -v "Error changing the container working directory" "$err" \
         | grep -c -i "error\|traceback\|mumps\|killed\|oom\|segmentation\|cancelled\|time limit" || true)"
    echo "-- $err: $(wc -l < "$err") Zeilen, $n mit Fehlerbegriff"
    if [[ "$n" != "0" ]]; then
      grep -v "Error changing the container working directory" "$err" \
        | grep -n -i "error\|traceback\|mumps\|killed\|oom\|segmentation\|cancelled\|time limit" | head -n 10
    fi
  done < <(find "${STUDY_DIRS[@]}" -maxdepth 3 -name "*.err.$id" -print0 2>/dev/null)
  [[ "$found" == "0" ]] && echo "keine .out/.err-Datei gefunden (Job wartet noch oder Dateien geloescht)"

  # Graphs- und Newton-Logs, die nach dem Start dieses Jobs geaendert wurden
  start="$(sacct -X -n -j "$id" -o Start | head -n 1 | tr -d ' ')"
  if [[ -n "$start" && "$start" != "Unknown" && "$start" != "None" ]]; then
    while IFS= read -r -d '' f; do
      echo "-- $f ($(wc -l < "$f") Zeilen), letzte Zeile:"
      tail -n 1 "$f"
    done < <(find "${STUDY_DIRS[@]}" \( -name "*_graphs.txt" -o -name "*_log.txt" \) -newermt "${start/T/ }" -print0 2>/dev/null)
  fi
done
