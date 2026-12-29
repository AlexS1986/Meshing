# Jobbuch — Rechnungen für den GAMM-Vortrag 2027

Jeder Cluster-Job dieser Studie steht hier, auch abgebrochene. Neueste unten.
Konto immer `p0023647`, explizit mit `-A`. Statuscodes: Exit 0 fertig; jeder andere Code:
Log sichern, nichts neu einreichen, Alex fragen.

Status abfragen: `status_CLUSTER.sh <JobID ...>` (auf dem Cluster, liest nur).

## Eingereichte Jobs

| ID | Name | Was / Config | Commit Meshing | Commit dolfinx_alex (Cluster) | eingereicht | Konto | Ressourcen | abhängig von | Status | Laufzeit | Exit | Ergebnispfad | geprüft |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 60023993 | `mesh-les-frac` | Netz `medium` der ganzen Probe JM-25-77 neu erzeugen. Skript von 016, unverändert: `ONLY_MESH=1 016-Fracture-From-leS/submit_fracture_pipeline_CLUSTER.sh config-fracture-JM-25-77-medium.json` | `83c21bd` | `b6b103a` (für diesen Job ohne Belang) | 29.12.2026 19:11:27, Freigabe von Alex am 29.12. | `p0023647` (in `squeue` geprüft) | Partition `mem`, 1 Knoten, 32 Kerne × 45 000 MB, `-C "m01&mem1536g"`, 24 h; höchstens 768 Kernstunden | keine | PENDING (29.12. 19:17; SLURM schätzt den Start auf 30.12. 16:33, Grund `Resources`) | | | `$HPC_SCRATCH/pygalmesh/data/resources/generated_meshes/JM-25-77/leS-reduce-4/JM-25-77_les_fracture_medium_segmented/` | vor der Einreichung: `.leS` SHA-256 `5aec0eb4…`, 70 Dateien von 016 mit `cmp` gleich, Config `9646a94d…`, `DRY_RUN=1` sauber, Netzarchiv leer |

## Vorbereitet, noch nicht freigegeben

| Name | Was / Config | Ressourcen | höchstens | abhängig von | Probelauf |
|---|---|---|---|---|---|
| `p1-078-verif` | P1: Fall 08 von 078 mit 32 und 96 Prozessen auf zwei Netzen, Fälle 01–07 seriell. `p1_verification/job_p1_verification_CLUSTER.sh` | 96 Kerne × 4000 MB, `-C i02`, ein Knoten, 90 min | 144 Kernstunden | keine | 1. Probelauf 29.12. 19:13 mit `-C i01`: von SLURM abgelehnt („Constraint i01 is not longer allowed"). Umgestellt auf `-C i02 -N 1` (Commit `d876713`). 2. Probelauf 29.12. 19:17: sauber, `sbatch --test-only`: 96 Kerne auf einem Knoten (`mpsd0008`), Start sofort |

## Jobs von 016 vor dieser Studie (aus `sacct`, 29.12.2026)

Zur Einordnung, nicht Teil dieser Studie. Alle auf `p0023647`.

| ID | Name | Was | Status | Laufzeit | Kerne |
|---|---|---|---|---|---|
| 54434143 | mesh-les-frac | Netz JM-25-77, kleiner Riegel, coarse (34 657 Tetraeder), 31.08.2026 | COMPLETED | 00:00:56 | 32 |
| 54434208 | frac-les-sim | Bruchlauf auf diesem Riegel, 02.09.2026, i01 | COMPLETED, Exit 0 | 00:29:56 | 96 |
| 54459737 | mesh-les-frac | Netz `medium`, ganze Probe, 03.09.2026 | COMPLETED | 00:13:56 | 32 |
| 54484380 | frac-les-sim | Test auf `medium`, 06.09.2026 | CANCELLED vor dem Start | 0 | – |
| 54484919 | frac-les-sim | Test auf `medium`, 07.09.2026, i02 | TIMEOUT | 01:00:24 | 32 |

Auf `medium` ist nie ein Bruchlauf durchgelaufen. Die Ergebnisdateien aller dieser Jobs sind vom
Scratch gelöscht; zur Schrittzeit auf `medium` gibt es keine Zahl.
