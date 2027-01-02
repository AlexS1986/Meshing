# P2: elektrische Auslesung im CT-Bruchlauf

Kopie der Vorlage `016-Fracture-From-leS/00_template` mit einer Leitungsrechnung nach jedem
erfolgreichen Zeitschritt. Lokal geprüft auf dem 068-Beispielnetz (JM-25-74), kein Cluster.
Ergebnisse und Befunde: `../CLAUDE_PROJECT_NOTES.md`, Session 02.01.2027, und `local_results_20270102/`.

| Datei | Zweck |
|---|---|
| `00_template/sensor_readout.py` | Auslesung: Elektroden, Schale, Schwelle, Lösung in x, y, z, Prüfwerte |
| `00_template/pfmfrac_function.py` | Bruchlauf aus 016, Änderungen mit „019" markiert; die Physik ist unverändert |
| `00_template/script.py` | Startskript aus 016 mit den neuen Schaltern `--readout`, `--readout_every`, `--eta`, `--max_steps`, `--expect_processes` |
| `run_068_local_MAC.sh` | kurzer Bruchlauf auf dem 068-Netz im lokalen Container |
| `readout_from_fields.py` | Auslesung nachträglich aus gespeicherten Phasenfeldern, mehrere Varianten in einem Aufruf |
| `check_crack_tightness.py` | sperrt der Riss auf einem unregelmäßigen Netz? Vollblock (Johnson) und Schaum |
| `check_no_feedback.py` | Felder des Bruchlaufs nach der Auslesung Byte für Byte gleich; Knotenreihenfolge für x_tip |
| `compare_with_reference.py` | Lauf mit Auslesung gegen früheren Lauf ohne, und gegen `readout_from_fields.py` |

## Aufruf

Eine Variante der Auslesung heißt `NAME:OPTION=WERT,…`; die Optionen stehen in
`sensor_readout.DEFAULTS`. `anisotropic` muss immer angegeben werden.

```bash
NP=8 STEPS=45 RUN_NAME=test ./run_068_local_MAC.sh --readout iso:s_lo=0.5,s_hi=0.7,anisotropic=0
```

## Ausgabe

* `pfmfrac_function_graphs.txt`: die 15 Spalten der Vorlage, dahinter `R_x_NAME R_y_NAME R_z_NAME` je
  Variante. Zwei Kommentarzeilen nennen die Spalten und die Werte R0 ohne Riss (s = 1).
* `pfmfrac_function_readout.txt`: Einstellungen und R0 als JSON, dann je Schritt Widerstände,
  Strombilanz, Zeiten, Zahl der Ersatzlösungen und Dateien im Übersetzungs-Cache.
* Leitfähigkeit des Werkstoffs = 1, R also in 1/mm. R/R0 hängt nicht davon ab.
* Ist die Strombilanz schlechter als 1e-5, steht `nan` statt eines falschen Werts. Iterative Löser
  werden vorher einmal durch den direkten ersetzt.
