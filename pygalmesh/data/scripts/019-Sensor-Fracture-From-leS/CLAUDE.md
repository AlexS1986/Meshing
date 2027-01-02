# CLAUDE.md — 019 Rissfortschritt mit elektrischer Auslesung (GAMM 2027)

Erste Datei für eine neue Session in diesem Ordner. Danach `CLAUDE_PROJECT_NOTES.md` (Protokoll,
neueste Session oben) und `JOBS.md` (Jobbuch) lesen.

## 1. Wozu

Cluster-Rechnungen für den Vortrag auf der GAMM-Jahrestagung in Ulm, 8.–12. März 2027 (Beitrag 326,
„Material as a sensor: phase-field fracture and electrical conduction in hybrid porous materials").
Gebraucht wird: Rissfortschritt durch die gemessene Mikrostruktur der Probe JM-25-77 mit dem Verlauf
des elektrischen Widerstands (R/R0 über Rissfläche und Rissspitzenposition) und die Trennung des
Anteils aus dem Riss vom Anteil aus der Porosität.

Vortragsordner: `~/Work/Hypo/Hypo/Publications/10_GAMM2027_Material_as_Sensor/`
(`03_Talk_Plan.md` Schritte A–G, `decisions_log.md` Entscheidungen, englisch, nur anhängen).
Modell und Prüffälle: `dolfinx_alex/shared/scripts/078-multifunctional-extension/`,
Bibliothek `dolfinx_alex/shared/utils/alex/multiphysics.py`.

## 2. Arbeitspakete (jedes erst, wenn das vorige geprüft ist)

| Paket | Inhalt | Stand 02.01.2027 |
|---|---|---|
| P0 | Bestandsaufnahme | fertig, siehe Protokoll |
| P1 | Fall 08 von 078: 3D und MPI. Lokal 1, 4, 8 Prozesse; Cluster 32 und 96; 078-Suite im Cluster-Container | lokal fertig. Cluster: erster Versuch 60025498 ohne Ergebnis (Prozesse nicht verbunden, TIMEOUT); korrigierter Job 60097500 am 31.12. bestanden (Exit 0, 34,5 Kernstunden; R mit 32 und 96 Prozessen wie seriell, Fälle 01–07 wie am 11.11.; `p1_verification/cluster_results_60097500/`). **P1 fertig.** Netz `medium` am 29.12. neu erzeugt (Job 60023993, 2 638 437 Tetraeder, `mesh_job_60023993/`) |
| P2 | Auslesung im CT-Bruchlauf (`after_timestep_success`), R nach jedem Schritt ins Graphs-File, Netzprüfung h ≤ ε/2 | lokal fertig am 02.01.2027 (068-Netz, 45 Schritte, wie Juli-Lauf; `p2_readout/`). Offen: Form der Leitfähigkeit im Riss (Entscheidung Alex). h ≤ ε/2 auf 068 nicht eingehalten, 016 `medium` geprüft, 017 offen |
| P3 | Leitung ohne Riss: R0 in x, y, z auf dem 016-Netz und den vier 017-Netzen, dazu der Vollblock | vorbereitet am 02.01.2027 (`p3_intact/`): 017 und Vollblöcke lokal gerechnet, alle Prüfungen bestanden. `medium`: Job `p3-intact-medium` fertig, Probelauf sauber, **nicht eingereicht** |
| P4 | Vorgegebener Riss im Schaum (`solve_crack_profile`), 5–8 Risslängen, R(a) | offen |
| P5 | Rissfortschritt mit Auslesung: lokal auf dem 068-Netz, dann Produktionslauf JM-25-77 `medium` | offen, Einreichung bis Anfang Februar geplant |
| P6 | Auswertung, Abbildungen nach `Publications/10_…/figures/` | offen |
| P7 | WAAM-Stahl, 2D, nur nach Freigabe | offen |

## 3. Regeln (von Alex, 29.12.2026)

* Nur Konto `p0023647`, immer explizit mit `-A`. Nie `l0003507`, nie ein anderes Lehrstuhlkonto.
  Ohne `-A` landet ein Job auf dem Standardkonto. Die Projektnummer bleibt nach der Verlängerung
  dieselbe (JARDS: Antrag 30078, Laufzeit 01.12.2026–30.11.2027, geprüft am 29.12.2026).
* Ohne Freigabe von Alex nichts einreichen und nichts abbrechen. Jede Einreichung einzeln nach
  Freigabe. Die Anfrage nennt: Jobs, Config, Konto, Kerne × Zeitlimit = maximale Kernstunden,
  Abhängigkeiten. Vorher immer `DRY_RUN=1`.
* Code nur über Git: Mac commit + push → Cluster pull → Sync nach Scratch, mit `cmp` prüfen.
  Nichts direkt auf dem Scratch ändern. Keine H5/XDMF ins Repo.
* Netze und `.leS` sind Daten: Quelle, Ziel und Größe nennen, erst nach Freigabe kopieren (rsync,
  danach SHA-256 vergleichen).
* 016, 017, 018, 068, die Fälle 01–07 von 078 und fremde Jobs nicht anfassen.
* Bestehende `alex`-Module nicht ändern, Neues nur in `multiphysics.py`. In `$HOME/dolfinx_alex` auf
  dem Cluster keinen Branch wechseln. Diese Studie verändert den Baum dort gar nicht: `multiphysics.py`
  liegt als Kopie mit SHA-256 im Studienordner und wird über `PYTHONPATH` vor `alex` gelegt
  (`alex` hat kein `__init__.py`, ist also ein Namespace-Paket). `PYTHONPATH` im Container nur
  ergänzen, nie ersetzen (`p1_verification/in_container.sh`).
* `OPENBLAS_CORETYPE=SkylakeX` und `cd "$working_directory"` in allen Jobskripten erhalten.
* Knotentyp: `-C i01` nimmt SLURM seit Dezember 2026 nicht mehr an („Constraint i01 is not longer
  allowed", 29.12.2026). Neue Jobskripte dieser Studie nutzen `-C i02 -N 1` (104 Kerne je Knoten).
  Das Simulationsskript von 016 trägt noch `-C i01` und lässt sich so nicht mehr einreichen.
* Nur behaupten, was eine Ergebnisdatei zeigt. Materialdaten ohne Quelle sind Platzhalter. Kein
  „erstmals". Mails und ConfTool macht Alex.
* Ungeschädigte effektive elektrische Eigenschaften gehören A01 (Vereinbarung vom 02.10.2026). R0 und
  die Leitfähigkeit des intakten Schaums werden hier nur als Bezugswert gerechnet.
* Felddateien bleiben auf dem Cluster. Vor einer Kopie auf den Mac Größe nennen und fragen.
* Nie einen Hostnamen raten. Cluster: `lcluster13.hrz.tu-darmstadt.de`, Ausweich
  `lcluster14.hrz.tu-darmstadt.de` (steht in `~/.ssh/config`). `lcluster20` aus dem Auftrag steht
  nicht mehr in der Liste des HRZ (Stand Dezember 2026) und antwortet nicht.
* Beide GitHub-Repos (`Meshing`, `dolfinx_alex`) sind ohne Anmeldung lesbar (geprüft 29.12.2026).
  Ein Push veröffentlicht den Code.

## 4. Was beim Rechnen zu beachten ist

* **Scratch wird geleert.** Am 29.12.2026 lag unter `$HPC_SCRATCH/pygalmesh` keine Datei mehr (Netz,
  `.leS`, Skripte, Ergebnisse). Eingaben kurz vor jeder Einreichung neu synchronisieren, Textergebnisse
  nach jedem Job sofort ins Repo sichern. Das Cluster-HOME ist fast voll (45,9 von 50 GiB).
* **Stromrichtung.** Der Riss liegt in der Ebene y = y_mid und wächst nach +x. Strom in x (Endblöcke
  als Elektroden) läuft parallel zum Riss. Deshalb werden nach jedem Schritt alle drei Richtungen
  gerechnet (Abweichung vom Vortragsplan, in `decisions_log.md` festgehalten).
* **Form der Leitfähigkeit: anisotrop sperrt auf unregelmäßigen Netzen nicht ab** (Befund P2,
  02.01.2027). Ganz durchgerissener Schaum muss R_y/R_y0 → ∞ geben; die anisotrope Form gibt auf dem
  068-Netz nur 4,8 (Schwelle 0,3/0,5) bis 170 (0,7/0,85), bei h = 0,33 ε noch 47. Die isotrope Form
  sperrt (Faktor 1e7), macht den Riss aber elektrisch um etwa 1 ε länger und erhöht R_x und R_z
  stärker. Die Fälle 02 und 08 von 078 liefen auf regelmäßigen Netzen entlang der Rissebene, dort
  fällt das Leck nicht auf. Welche Form der Vortrag benutzt, entscheidet Alex. Bis dahin muss jede
  Variante `anisotropic` angeben (`p2_readout/00_template/sensor_readout.py`).
* **Leitfähigkeit im Riss.** Schwellenfunktion, nie s². Schwelle mit
  `mf.minimum_threshold(h, epsilon)` prüfen (Voreinstellung 0,3/0,5 braucht h ≤ ε/2). Für jedes
  Netz `check_mesh_h.py` laufen lassen. Netz `medium` vom 29.12.2026: h bis 0,692 mm bei
  ε = 1,032 mm, Schwellenwert 0,285 < 0,3, also zulässig mit wenig Abstand; ε nicht verkleinern
  und s_lo nicht senken, ohne neu zu prüfen.
* **Schale.** Die Aluminiumschale der 016-Netze ist nicht markiert, sie wird über Koordinaten erkannt.
  Je Stromrichtung leitet nur das Elektrodenpaar, alle anderen Schalenteile bekommen Leitfähigkeit null.
* **Lose Teile in `medium`** (Befund 02.01.2027). Das Netz aus Job 60023993 hat 2 frei schwebende Teile
  (10 Zellen) und 511 Nebenteile, die nur über Knoten oder Kanten am Hauptteil hängen, 72 davon über
  höchstens zwei Knoten. Im Bruchlauf können sie sich frei bewegen, die Steifigkeit ist singulär. 017 filtert
  solche Teile, 016 nicht. P3 bis P5 rechnen deshalb auf dem mit `clean_mesh.py` bereinigten Netz
  (1440 Zellen und 0,02 % des Volumens weniger, SHA-256 `3906d05e…`). Das Original bleibt unverändert.
* **Schalen der 017-Netze.** 0,4008 mm in x und z, 0,6012 mm in y, keine Endblöcke. Ihre Außenflächen sind
  wellig (98,7 % der Fläche innerhalb von 0,05 mm), dort `electrode_tol = 0.05`. `medium` ist exakt eben.
* **Werte des intakten Schaums nicht veröffentlichen, bevor Alex entscheidet.** Die Tabelle mit den
  effektiven Leitfähigkeiten der vier Proben liegt nur lokal (`p3_intact/local_results_20270102/`), weil
  das Repo öffentlich ist und diese Größen A01 gehören. Nicht mit `git add` auf den Ordner aufnehmen.
* **Punktauswertung.** `mf.evaluate_at_points(..., tolerance=...)` für Punkte auf einer Oberfläche
  (Befund aus Fall 08: ohne Toleranz gehen Punkte durch Rundung der Netzkoordinaten verloren).
* **Start von MPI.** `srun -n N … apptainer exec … python3` (so startet das Skript von 016) verbindet
  die Prozesse nicht: SLURM gibt PMIx vor, das MPICH im Container kennt es nicht, es entstehen N
  serielle Läufe (Job 60025498, 29.12.2026). Jedes Jobskript dieser Studie prüft deshalb zuerst mit
  einer Startprobe, ob MPI die verlangte Prozesszahl meldet, und jedes Laufskript bricht ab, wenn
  nicht (`--expect_processes` in Fall 08). Gestartet wird mit `mpirun` im Container auf einem Knoten.
* **Übersetzungs-Cache.** DOLFINx legt übersetzte Formulare in `~/.cache/fenics` ab; im Container ist
  das `$HOME/dolfinx_alex/shared/as12vapa/.cache/fenics` auf dem Host. Dort lagen am 29.12.2026
  502 719 Dateien (16 GB), und jeder Aufruf von `fem.form` kostet damit 0,44 s statt 0,001 s. Jedes
  Jobskript dieser Studie setzt deshalb `APPTAINERENV_XDG_CACHE_HOME` auf einen leeren Ordner je Job
  (unter `/tmp` des Knotens, sonst auf dem Scratch) und prüft am Anfang, dass der Container ihn
  benutzt. In P2 messen, ob der Bruchlauf in jedem Zeitschritt neu übersetzt.
* **Abschaltung im Januar.** Der Cluster ist vom 18.01.2027, 15:00, bis etwa 20.01.2027 abends aus
  (Meldung des HRZ vom 14.12.2026). Jobs starten nur, wenn sie vorher sicher fertig sind: ein Lauf
  mit 7 Tagen Zeitlimit also spätestens am 11.01., 15 Uhr, sonst erst nach dem 20.01.
* **Löser der Leitung.** `cg_hypre` (CG mit BoomerAMG) gibt auf dem 068-Netz dieselben Widerstände wie
  MUMPS (rel. 5e-12) in weniger als der halben Zeit; `cg_gamg` versagt ohne Meldung. `ConductionProblem`
  meldet einen abgebrochenen Löser nicht, deshalb prüft die Auslesung die Strombilanz der Elektroden.
* **Netz 068 verletzt h ≤ ε/2** (Median h 0,638 mm, ε/2 = 0,355 mm, `minimum_threshold` 0,466). Dort
  Schwelle 0,5/0,7 statt 0,3/0,5. Nur zum Testen der Kette, nicht für Aussagen im Vortrag.
* **Mehr Prozesse helfen dem direkten Löser nicht.** Fall 08 auf 640 297 Knoten: Leitungslösung mit
  MUMPS 18,3 s bei 32 und 18,7 s bei 96 Prozessen (Job 60097500). Für `medium` (628 521 Knoten)
  heißt das grob 1 min je Zeitschritt für drei Stromrichtungen; iterative Löser sind ungeprüft.
* **Kein Neustart im 016-Skript.** Vor dem Produktionslauf Vorschlag an Alex: Checkpoint oder so
  auslegen, dass ein Job reicht. Zur Schrittzeit auf `medium` gibt es noch keine Messung.
* Grenzen nennen: Spiegelebene bei x ≈ 23,7 mm ist künstlich; ε ≈ 1,03 mm ist größer als die Stegdicke.

## 5. Ordner

```text
CLAUDE.md, CLAUDE_PROJECT_NOTES.md, JOBS.md
status_CLUSTER.sh   Status auf dem Cluster (Queue, sacct, Logs), liest nur
monitor_MAC.sh      Überwachung eines Jobs vom Mac aus, schreibt monitor_logs/monitor_<JobID>.txt
clean_mesh.py       entfernt lose Teile und Scharniere, schreibt ein neues Netz (Regel von 017)
check_mesh_h.py     Netzprüfung: längste Kante gegen ε/2, Schwelle minimum_threshold, entartete Zellen
mesh_job_<JobID>/   Textausgaben und Berichte eines Netzjobs, Prüfsumme des Netzes
p1_verification/    P1 auf dem Cluster: Kopie der 078-Skripte, Zusatzordner für alex, Jobskript
p1_verification/cluster_results_<JobID>/   Textausgaben eines Jobs (vom Scratch gesichert)
p2_readout/         P2: Bruchlauf mit Auslesung (Kopie der 016-Vorlage), Prüfskripte, `LIESMICH.md`
p3_intact/          P3: Widerstand ohne Riss, lokal (017) und Clusterjob (`medium`), `LIESMICH.md`
monitor_logs/       Protokolle von monitor_MAC.sh
```

Das Netz erzeugt der unveränderte Netzjob von 016; das Archiv unter
`$HPC_SCRATCH/pygalmesh/data/resources/generated_meshes/` gehört zu keiner Studie.
