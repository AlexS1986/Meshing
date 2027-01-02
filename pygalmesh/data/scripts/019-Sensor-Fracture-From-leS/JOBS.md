# Jobbuch — Rechnungen für den GAMM-Vortrag 2027

Jeder Cluster-Job dieser Studie steht hier, auch abgebrochene. Neueste unten.
Konto immer `p0023647`, explizit mit `-A`. Statuscodes: Exit 0 fertig; jeder andere Code:
Log sichern, nichts neu einreichen, Alex fragen.

Status abfragen: `status_CLUSTER.sh <JobID ...>` (auf dem Cluster, liest nur).

## Eingereichte Jobs

| ID | Name | Was / Config | Commit Meshing | Commit dolfinx_alex (Cluster) | eingereicht | Konto | Ressourcen | abhängig von | Status | Laufzeit | Exit | Ergebnispfad | geprüft |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 60023993 | `mesh-les-frac` | Netz `medium` der ganzen Probe JM-25-77 neu erzeugen. Skript von 016, unverändert: `ONLY_MESH=1 016-Fracture-From-leS/submit_fracture_pipeline_CLUSTER.sh config-fracture-JM-25-77-medium.json` | `83c21bd` | `b6b103a` (für diesen Job ohne Belang) | 29.12.2026 19:11:27, Freigabe von Alex am 29.12. | `p0023647` (in `squeue` geprüft) | Partition `mem`, 1 Knoten, 32 Kerne × 45 000 MB, `-C "m01&mem1536g"`, 24 h; höchstens 768 Kernstunden | keine | **COMPLETED** (Start 29.12. 22:11:51 auf `mpqc0001`, Ende 22:25:30; `.err` 0 Bytes) | 00:13:39 (7,3 Kernstunden) | 0:0 | Netz: `$HPC_SCRATCH/pygalmesh/data/resources/generated_meshes/JM-25-77/leS-reduce-4/JM-25-77_les_fracture_medium_segmented/subvolume_x0_y0/dlfx_mesh.h5` (99 520 000 Bytes, SHA-256 `69bf94f9…`), 628 521 Knoten, 2 638 437 Tetraeder. Textausgaben im Repo: `mesh_job_60023993/` | vor der Einreichung: `.leS` SHA-256 `5aec0eb4…`, 70 Dateien von 016 mit `cmp` gleich, Config `9646a94d…`, `DRY_RUN=1` sauber, Netzarchiv leer. Danach: Prüfliste von 016 (Spiegelung, Schale, keine Warnung in Schritt 04) erfüllt; `check_mesh_h.py`: Schwelle eingehalten (0,285 < 0,3), 1,5 % der Zellen mit h > ε/2; Qualitätsbericht der Pipeline „bad" (entartete Zellen an der Außenfläche), siehe Protokoll |
| 60025498 | `p1-078-verif` | P1: Fall 08 von 078 mit 32 und 96 Prozessen auf zwei Netzen (177 600 und 3 686 400 Tetraeder), Fälle 01–07 seriell mit Vergleich gegen den 11.11.2026. `p1_verification/submit_p1_CLUSTER.sh` → `job_p1_verification_CLUSTER.sh`, keine Config | `54b774f` (Skripte seit `d876713` unverändert) | `b6b103a`, unverändert; `multiphysics.py`, `solution.py`, `postprocessing.py` aus dem Studienordner (`SHA256SUMS`) | 29.12.2026 19:53:28, Freigabe von Alex am 29.12. | `p0023647` (in `squeue` geprüft) | 96 Kerne × 4000 MB, `-C i02 -N 1`, 90 min; höchstens 144 Kernstunden | keine | **TIMEOUT** am 29.12. 21:23:38 auf `mpsd0004`. Hat nicht gerechnet, was er sollte: die Prozesse waren nicht verbunden (32 bzw. 96 serielle Einzelläufe); Step .6 OUT_OF_MEMORY, Step .9 (Fälle 01–07) vom Zeitlimit abgebrochen, siehe Protokoll. Nichts neu eingereicht | 01:30:09 (144,2 Kernstunden) | `sacct`: 0:0, Zustand TIMEOUT; Batch-Schritt 0:15 | Textausgaben im Repo: `p1_verification/cluster_results_60025498/` (2,0 MB). Auf dem Scratch: `$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/` (`078/results/`, `suite_run_60025498/` mit H5/XDMF, 7,2 MB) | vor der Einreichung: Pull, Sync, `cmp` (019: 41, 016: 70 Dateien, keine Abweichung), `SHA256SUMS`, `DRY_RUN=1` sauber |
| 60097500 | `p1-078-verif` | P1, zweiter Versuch: wie 60025498, mit drei Korrekturen: Start über `mpirun` im Container nach einer Startprobe, Prüfung der Prozesszahl (`--expect_processes`), eigener leerer Übersetzungs-Cache je Job. Reihenfolge: Fall 08 kleines Netz (32, 96), Fälle 01–07, Fall 08 großes Netz (32, 96). `p1_verification/submit_p1_CLUSTER.sh` → `job_p1_verification_CLUSTER.sh`, keine Config | `3c6259d` (Jobskripte seit `9ef498b` unverändert) | `b6b103a`, unverändert; `multiphysics.py`, `solution.py`, `postprocessing.py` aus dem Studienordner (`SHA256SUMS`) | 31.12.2026 10:51:43, Freigabe von Alex am 31.12. | `p0023647` (in `squeue` und `scontrol` geprüft) | 96 Kerne × 4000 MB, `-C i02 -N 1`, 90 min; höchstens 144 Kernstunden | keine | **COMPLETED** am 31.12. 13:47:16 auf `mpsd0224` (Start 13:25:43). Startprobe: `mpirun` im Container verbindet die Prozesse; Cache des Jobs benutzt. Fall 08 mit 32 und 96 Prozessen auf beiden Netzen bestanden (je 64 von 64 Prüfungen), Fälle 01–07 bestanden (113 Prüfungen). `.err` leer | 00:21:33 (34,5 Kernstunden) | 0:0 | Textausgaben im Repo: `p1_verification/cluster_results_60097500/` (47 Dateien, 0,9 MB). Auf dem Scratch: `…/p1_verification/078/results/`, `suite_run_60097500/` (mit H5/XDMF, 9,3 MB), `078/results_before_60097500/` (Ergebnisse von 60025498) | nach dem Ende: `sacct`, Ausgabe gelesen, Vergleiche auf dem Mac nachgerechnet (`case08_vergleich_auf_dem_mac_erzeugt.txt`, `suite_compare_auf_dem_mac_erzeugt.txt`). Vor der Einreichung: Pull auf `3c6259d`, Sync (`~/sync_019_20261231a.log`), `cmp` (019: 86, 016: 69 getrackte Dateien, keine Abweichung), `SHA256SUMS` 18 von 18, Queue leer, `DRY_RUN=1` sauber |

Kernstunden dieser Studie auf `p0023647` bis 31.12.2026 (aus `sacct`): 7,3 + 144,2 + 34,5 = 186,0.

## Vorbereitet, noch nicht freigegeben

Stand 02.01.2027:

| Name | Was / Config | Konto | Ressourcen | abhängig von | Stand |
|---|---|---|---|---|---|
| `p3-intact-medium` | P3: Netz `medium` bereinigen; R0 in x, y, z mit zwei Lösern, 32 und 16 Prozesse; Vollblock; Dichtheit des diffusen Risses bei ε = 1,03206 mm (offener Punkt aus P2). `p3_intact/submit_p3_CLUSTER.sh` → `job_p3_medium_CLUSTER.sh`, keine Config | `p0023647` | 32 Kerne × 4000 MB, `-C i02 -N 1`, 40 min; höchstens 21,3 Kernstunden | keine; braucht `dlfx_mesh.h5` aus Job 60023993 auf dem Scratch (Prüfsumme wird geprüft) | `DRY_RUN=1` sauber, wartet auf Freigabe |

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
