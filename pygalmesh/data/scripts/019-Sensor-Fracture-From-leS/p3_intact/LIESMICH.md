# P3: Widerstand ohne Riss

R0 in x, y und z für das 016-Netz `medium` und die vier 017-Netze, dazu der Vollblock gleicher Maße.
Gerechnet wird mit derselben Klasse wie im Bruchlauf (`../p2_readout/00_template/sensor_readout.py`).
Leitfähigkeit des Aluminiums = 1, Längen in mm, R also in 1/mm.

Die Leitfähigkeit des intakten Schaums ist hier nur Bezugswert und Plausibilitätsprüfung
(Vereinbarung vom 02.10.2026: ungeschädigte effektive Eigenschaften gehören A01).

| Datei | Zweck |
|---|---|
| `check_foam_mesh.py` | ein zusammenhängender Teil? Schale wie angenommen? relative Dichte |
| `intact_resistance.py` | R0 (Bezugswert der Auslesung) und R_core (Schaum ohne Elektrodenschale), Schranken |
| `summarize_p3.py` | Tabelle; Vergleich zweier Läufe; Auswertung der Dichtheitsprüfung |
| `run_local_MAC.sh` | die vier 017-Netze lokal (die Netze liegen nur auf dem Mac) |
| `in_docker_MAC.sh` | Befehl im lokalen Container |
| `job_p3_medium_CLUSTER.sh`, `submit_p3_CLUSTER.sh` | `medium` auf dem Cluster (das Netz liegt nur dort) |
| `../clean_mesh.py` | entfernt lose Teile und Scharniere aus dem Netz (Regel von 017), schreibt ein neues Netz |
| `SHA256SUMS` | Prüfsummen der Dateien, die der Job benutzt (Pfade ab Ordner 019) |
| `local_results_20270102/` | Textergebnisse der lokalen Läufe |

**Schalen.** `medium`: Endblöcke 4,008 mm in x, 0,4008 mm in y und z, Außenflächen exakt eben.
017: 0,4008 mm in x und z, 0,6012 mm in y (6, 9, 6 Voxel), keine Endblöcke. Die Außenflächen der
017-Netze sind leicht wellig: nur etwa 1 % der Fläche liegt genau auf dem Quader, 98,7 % innerhalb von
0,05 mm. Deshalb dort `--electrode_tol 0.05`.

**Lose Teile in `medium`.** Das Netz aus Job 60023993 hat 2 frei schwebende Teile (10 Zellen) und 511
Nebenteile, die nur über Knoten oder Kanten am Hauptteil hängen. 017 filtert solche Teile, 016 nicht. Der Job
bereinigt das Netz zuerst (1440 von 2 638 437 Zellen, 0,02 % des Volumens) und rechnet auf dem neuen
Netz. Die 017-Netze sind schon gefiltert, der Filter ändert dort nichts.

`local_results_20270102/` ist nicht im Repo: die Tabelle enthält effektive Leitfähigkeiten der vier
Proben, und das Repo ist öffentlich. Ob sie hinein darf, entscheidet Alex.
