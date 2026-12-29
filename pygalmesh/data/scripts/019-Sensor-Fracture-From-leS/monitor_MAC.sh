#!/bin/bash
#
# Ueberwacht einen Cluster-Job vom Mac aus. Liest nur (squeue, sacct), aendert nichts.
#
#   monitor_MAC.sh <JobID> [Sekunden solange der Job wartet = 600] [Sekunden solange er laeuft = 120]
#
# Schreibt bei jeder Zustandsaenderung eine Zeile nach monitor_logs/monitor_<JobID>.txt und endet,
# sobald der Job die Queue verlassen hat (dann mit der sacct-Zeile). Exit 0: Job COMPLETED mit
# Exit 0:0. Exit 1: Job anders beendet. Exit 2: Cluster zwoelfmal nacheinander nicht erreichbar.

set -u
JOB="${1:?JobID fehlt}"
T_PENDING="${2:-600}"
T_RUNNING="${3:-120}"
HOST="${CLUSTER_HOST:-lcluster13.hrz.tu-darmstadt.de}"
DIR="$(cd "$(dirname "$0")" && pwd)"
LOG="$DIR/monitor_logs/monitor_${JOB}.txt"      # .txt: *.log ist im Repo ignoriert
mkdir -p "$DIR/monitor_logs"

remote() { ssh -4 -o BatchMode=yes -o ConnectTimeout=20 "$HOST" "$1" 2>/dev/null; }
note() { echo "$(date '+%F %T')  $*" | tee -a "$LOG"; }

last=""
fails=0
note "Ueberwachung von Job $JOB gestartet (wartend alle ${T_PENDING} s, laufend alle ${T_RUNNING} s)"
while true; do
  out="$(remote "echo MONITOR_OK; squeue -h -j $JOB -o 'Q|%T|%M|%a|%S|%R' 2>/dev/null")"
  if ! grep -q '^MONITOR_OK$' <<<"$out"; then
    fails=$((fails + 1))
    [[ $fails -eq 1 ]] && note "Cluster nicht erreichbar"
    if [[ $fails -ge 12 ]]; then note "Cluster zwoelfmal nicht erreichbar, Ueberwachung endet"; exit 2; fi
    sleep "$T_PENDING"
    continue
  fi
  [[ $fails -gt 0 ]] && note "Cluster wieder erreichbar"
  fails=0
  line="$(grep '^Q|' <<<"$out" | tail -n 1)"
  if [[ -z "$line" ]]; then
    for _ in 1 2 3 4 5 6; do
      acct="$(remote "sacct -X -n -P -j $JOB -o JobID,JobName,Account,State,Elapsed,ExitCode,NodeList")"
      state="$(cut -d'|' -f4 <<<"$acct")"
      [[ -n "$state" && "$state" != RUNNING && "$state" != PENDING && "$state" != COMPLETING ]] && break
      sleep 30
    done
    note "Job $JOB hat die Queue verlassen: ${acct:-keine sacct-Zeile}"
    [[ "$(cut -d'|' -f4 <<<"$acct")" == COMPLETED && "$(cut -d'|' -f6 <<<"$acct")" == "0:0" ]] && exit 0
    exit 1
  fi
  state="$(cut -d'|' -f2 <<<"$line")"
  if [[ "$state" != "$last" ]]; then
    note "Zustand $state (Laufzeit $(cut -d'|' -f3 <<<"$line"), Konto $(cut -d'|' -f4 <<<"$line"), Start $(cut -d'|' -f5 <<<"$line"), $(cut -d'|' -f6 <<<"$line"))"
    last="$state"
  fi
  if [[ "$state" == PENDING ]]; then sleep "$T_PENDING"; else sleep "$T_RUNNING"; fi
done
