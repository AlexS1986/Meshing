# Textausgaben von Job 60097500 (`p1-078-verif`, zweiter Versuch, 31.12.2026)

Zustand laut `sacct`: COMPLETED, Exit 0:0, 00:21:33 (13:25:43 bis 13:47:16), 96 Kerne auf `mpsd0224`
(i02), Konto `p0023647`, 34,5 Kernstunden (CPUTimeRAW 124 128 s). `MaxRSS` des Batch-Schritts:
47 705 656 K. Die Fehlerausgabe ist leer (0 Bytes).

Der Job hat gerechnet, was er sollte: Startprobe, Fall 08 mit 32 und 96 verbundenen Prozessen auf zwei
Netzen, Fälle 01–07 im Cluster-Container. Alle Prüfungen bestanden (siehe
`../../CLAUDE_PROJECT_NOTES.md`, Session 2026-12-31).

Kopiert am 31.12.2026 um 13:50 mit `rsync` von
`$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/`.
Nur Text (47 Dateien, 0,9 MB); H5-, XDMF- und PNG-Dateien sind auf dem Scratch geblieben. Umbenannt,
weil das Repo Ordner `results` und Dateien `*.log` ignoriert:

| hier | auf dem Cluster |
|---|---|
| `p1-078-verif.out.60097500.txt`, `p1-078-verif.err.60097500.txt` | `p1-078-verif.out.60097500`, `p1-078-verif.err.60097500` |
| `case08/*.log.txt`, `case08/*.json` | `078/results/*.log`, `078/results/*.json` |
| `suite_01-07/*.log.txt`, `*.json`, `*_graphs.txt`, `*_log.txt` | `suite_run_60097500/results/…` |

`case08/…_np1.json`, `…_np4.json` und `…_np8.json` sind die Mac-Ergebnisse vom 29.12., die der Job zum
Vergleich kopiert hat (`environment.machine` = `aarch64`). `…_np32.json`, `…_np96.json` und die beiden
`…_eps00125_…`-Dateien hat dieser Job geschrieben.

Auf dem Mac nachträglich erzeugt:

* `suite_compare_auf_dem_mac_erzeugt.txt`:
  `compare_suite_results.py cluster_results_60097500/suite_01-07 078/reference_results_20261111`
  (dieselbe Tabelle steht in der Jobausgabe).
* `case08_vergleich_auf_dem_mac_erzeugt.txt`: Vergleich der Ergebnisdateien von Fall 08 mit den
  seriellen Läufen (Mac und Cluster, die seriellen Cluster-Dateien stammen aus
  `../cluster_results_60025498/case08/`), dazu Prüfungen und Zeiten je Lauf.
