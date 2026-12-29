# Textausgaben von Job 60025498 (`p1-078-verif`, 29.12.2026)

Zustand laut `sacct`: TIMEOUT nach 01:30:09 (Zeitlimit 90 min), 96 Kerne auf `mpsd0004`, Konto
`p0023647`, 144,2 Kernstunden. Der Job hat nicht gerechnet, was er sollte: `srun` hat die Prozesse
nicht verbunden, es liefen 32 bzw. 96 serielle Einzelläufe (siehe `../../CLAUDE_PROJECT_NOTES.md`).

Kopiert am 29.12.2026 um 21:26 mit `rsync` von
`$HPC_SCRATCH/pygalmesh/data/scripts/019-Sensor-Fracture-From-leS/p1_verification/`.
Nur Text (2,0 MB); H5- und XDMF-Dateien sind auf dem Scratch geblieben. Umbenannt, weil das Repo
Ordner `results` und Dateien `*.log` ignoriert:

| hier | auf dem Cluster |
|---|---|
| `p1-078-verif.out.60025498.txt`, `p1-078-verif.err.60025498.txt` | `p1-078-verif.out.60025498`, `p1-078-verif.err.60025498` |
| `case08/*.log.txt`, `case08/*.json` | `078/results/*.log`, `078/results/*.json` |
| `suite_01-07/*.log.txt`, `*.json`, `*_graphs.txt`, `*_log.txt` | `suite_run_60025498/results/…` |

`case08/…_np4.json` und `…_np8.json` sind die Mac-Ergebnisse, die der Job zum Vergleich kopiert hatte.
`case08/…_np1.json` und `…_eps00125_np1.json` haben die seriellen Einzelläufe auf dem Cluster geschrieben.
`suite_compare_auf_dem_mac_erzeugt.txt` ist nachträglich auf dem Mac entstanden
(`compare_suite_results.py suite_01-07 ../078/reference_results_20261111`).
