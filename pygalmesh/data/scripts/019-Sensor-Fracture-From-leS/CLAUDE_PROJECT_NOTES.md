# Sitzungsprotokoll 019 — Rechnungen für den GAMM-Vortrag 2027

Neueste Session oben. Zahlen stehen mit ihrer Datei oder ihrem Befehl. Regeln: `CLAUDE.md`.

---

## Session 2027-01-02, zweiter Teil (P2 gepusht, P3 vorbereitet)

### Kurzfassung

* Freigabe von Alex: P2 committen und pushen (`fb63c11`), danach P3 vorbereiten, nichts einreichen.
* **Vier 017-Netze und Vollblöcke lokal gerechnet**, alle Prüfungen bestanden. Die Netze liegen nur auf dem
  Mac (646 MB); eine Kopie auf den Cluster ist damit nicht nötig.
* **Clusterjob für `medium` fertig, nicht eingereicht** (32 Kerne, 40 min, höchstens 21,3 Kernstunden).
* **Befund: `medium` hat lose Teile.** Ohne Bereinigen wäre die Steifigkeit im Bruchlauf singulär.

### Lose Teile in `medium` (gelesen auf dem Login-Knoten, nichts verändert)

* Zusammenhang über Knoten: 3 Teile. Zwei schweben frei (9 Zellen bei x = −19 mm, 1 Zelle bei x = 10,8 mm).
* Zusammenhang über Dreiecksflächen: 514 Teile. Von den 513 Nebenteilen teilen 14 mit dem Hauptteil keinen
  Knoten, 11 einen, 61 zwei, 427 drei oder mehr. Das größte hat 70 Zellen.
* Ursache: `make_mesh_dlfx_compatible_cluster.py` von 016 hat den Filter von 017 (08.09.2026) nicht.
* `clean_mesh.py` wendet die Regel von 017 an: 1440 von 2 638 437 Zellen und 0,0207 % des Volumens fallen weg,
  der Quader bleibt gleich, danach ein Teil (über Knoten und über Flächen). Die Probe lag in einem
  Ordner unter `/tmp` und ist gelöscht; SHA-256 des Ergebnisses `3906d05e…`, der Job prüft sie.
* Test lokal: 017 JM-25-77 bleibt unverändert; 068 verliert 126 Zellen, R0 steigt um 0,11 bis 0,14 %.

### Auslesung: zwei Ergänzungen, Voreinstellung unverändert

* `thicknesses` (Schale je Achse), `electrode_tol` (wellige Außenflächen), `electrode_gamma` (gut leitende
  Elektrodenschale, gibt den Widerstand des Schaums allein). Mit der Voreinstellung kommt R0 des
  Bruchlaufs auf 068 wieder heraus (rel. 2e-11).
* Außenflächen von 017: nur etwa 1 % liegt genau auf dem Quader, 98,7 % innerhalb von 0,05 mm. Die Auslesung
  brach deshalb zuerst ab, wie vorgesehen. `medium` ist an allen sechs Flächen eben.

### Ergebnisse lokal (Werte nur in `p3_intact/local_results_20270102/`, nicht im Repo)

* Vollblock: R_core = L/A auf 1e-4; R0 zwischen den Schranken; 24 gegen 48 Zellen je Achse 0,02 %.
* 017, vier Netze: Strombilanz ≤ 4,2e-7; alle Leitfähigkeiten unter der Voigt-Schranke und unter der schärferen
  Schranke aus dem Dichteprofil; Reihenfolge der Proben und Richtungen wie bei der Steifigkeit in
  `elastic_stiffness_017.json` (z ist überall die schlechteste Richtung, am stärksten bei JM-25-77).
* Elektrodentoleranz 0,001 und 0,1 statt 0,05 mm: R0 ändert sich um höchstens 0,01 % (JM-25-77).
* `cg_hypre` gegen MUMPS nur auf 068 verglichen (1e-8), auf den 017-Netzen nur über die Strombilanz geprüft.
* Alle Schritte des Jobs liefen lokal auf 068 durch. Die Dichtheitsprüfung gibt dort die Werte aus P2 wieder.

### Nicht geprüft / offen

* `medium`: R0, Löser, Dichtheit des Risses (Inhalt des Jobs). Das Jobskript selbst lief noch nie;
  seine Bausteine für Container, Cache und MPI stammen aus dem bestandenen Job 60097500.
* Ob sich im bereinigten Netz Teile drehen können, die nur über wenige Flächen hängen.
* Der Bruchlauf von 016 auf `medium` hat nie stattgefunden; die Wirkung der losen Teile dort ist daher
  eine Schlussfolgerung aus 017, keine Messung.

### Entscheidungen bei Alex

1. Job `p3-intact-medium` einreichen.
2. Bereinigtes Netz für P4 und P5 (Empfehlung: ja).
3. Form der Leitfähigkeit im Riss (aus P2); der Job liefert dazu die Werte auf `medium`.
4. Ob die Tabelle der 017-Leitfähigkeiten ins öffentliche Repo darf.

---

## Session 2027-01-02 (P2: Auslesung im Bruchlauf, lokal auf dem 068-Netz)

### Kurzfassung

* Auftrag von Alex: P2 lokal auf dem 068-Netz, ohne Cluster, danach anhalten. Auf dem Cluster wurde
  nichts gerechnet und nichts geändert.
* **Die Auslesung läuft im Bruchlauf.** R_x, R_y und R_z stehen nach jedem Schritt im Graphs-File. Der
  lokale Lauf (45 Schritte, 8 Prozesse, Riss wächst um 3,9 mm) gleicht dem Juli-Lauf ohne Auslesung in
  allen gedruckten Stellen; die Auslesung wirkt also nicht zurück.
* **Befund, der eine Entscheidung braucht:** Die anisotrope Form der Leitfähigkeit (Vorgabe im Auftrag,
  Voreinstellung aus Fall 02) sperrt auf unregelmäßigen Tetraedernetzen den Strom durch den Riss nicht
  ab, auch nicht bei h ≤ ε/2. Die isotrope Form sperrt.
* Netzprüfung 068: h ≤ ε/2 ist **nicht** eingehalten. Das Netz taugt zum Testen der Kette, nicht für
  Aussagen im Vortrag.

### Was gebaut wurde (`p2_readout/`, Übersicht in `p2_readout/LIESMICH.md`)

* Kopie von `pfmfrac_function.py` und `script.py` aus `016/00_template`. Die Physik ist unverändert; neu
  sind der Aufruf der Auslesung nach jedem erfolgreichen Schritt und die Schalter `--readout`,
  `--readout_every`, `--eta`, `--max_steps`, `--expect_processes`. 016 und 068 unterscheiden sich nur in
  `eta` (0,005 gegen 0,001), deshalb genügt eine Kopie für beide Netze.
* Ein Fehler der Vorlage ist in der Kopie behoben: die Meldung bei zu kleinem `dt` griff auf `dt.value`
  zu, obwohl `dt` dort schon eine Zahl ist, und wäre mit einem Traceback abgebrochen.
* `sensor_readout.py`: Elektroden sind die ebenen Endflächen (Flächenanteil am Quader 0,87 bis 0,95).
  Schale und Endblöcke werden über den Zellmittelpunkt erkannt, je Stromrichtung leitet nur das
  Elektrodenpaar. Dicke 0,4008 mm und 4,008 mm aus der 016-Config; auf dem 068-Netz durch Abtasten
  bestätigt (voll bis 0,40 mm an y und z und bis 4,0 mm an x).

### Netzprüfung 068 (`local_results_20270102/netzpruefung_068.txt`)

* 100 188 Knoten, 381 039 Tetraeder, ε = 0,7097 mm, ε/2 = 0,355 mm. h: Median 0,638 mm, Maximum
  0,889 mm. 379 891 Zellen liegen über ε/2. `minimum_threshold(h_max)` = 0,466 ≥ 0,3: die
  Voreinstellung 0,3/0,5 ist hier nicht zulässig. Der Testlauf benutzt 0,5/0,7.

### Dichtheit des Risses

Auslesung aus den gespeicherten Phasenfeldern des 068-Laufs vom 14.07.2026 (`fields_july_variants.json`),
R_y/R_y0, Strom quer zum Riss:

| x_tip in mm | aniso 0,3/0,5 | aniso 0,5/0,7 | aniso 0,7/0,85 | iso 0,3/0,5 | iso 0,5/0,7 | iso 0,7/0,85 |
|---|---|---|---|---|---|---|
| −20,11 | 1,31 | 1,44 | 1,52 | 1,45 | 1,50 | 1,58 |
| −8,74 | 1,62 | 1,93 | 2,04 | 1,99 | 2,04 | 2,09 |
| 8,74 | 2,53 | 4,09 | 5,07 | 4,51 | 5,09 | 5,75 |
| 26,51 (durch) | 4,77 | 27,0 | 170 | 1,3e7 | 2,0e7 | 3,1e7 |

Vorgegebener Riss, R/R0 (`check_crack_tightness.py`, `tight_block.json`, `tight_foam.json`), Schwelle 0,3/0,5:

| Netz | h(Median)/ε | aniso, halber Riss | iso, halber Riss | aniso, durch | iso, durch |
|---|---|---|---|---|---|
| Vollblock (Johnson 1,147) | 0,9 | 1,151 | 1,223 | 2,7 | 3,7e6 |
| | 0,5 | 1,190 | 1,275 | 8,1 | 7,3e6 |
| | 0,33 | 1,226 | 1,351 | 20 | 1,1e7 |
| Schaum 068 | 0,9 | 1,598 | 1,929 | 4,4 | 7,3e6 |
| | 0,5 | 1,823 | 1,951 | 16 | 1,3e7 |
| | 0,33 | 1,902 | 1,972 | 47 | 2,0e7 |

* h/ε = 0,33 entspricht dem Median auf `medium` (0,336 mm bei ε = 1,032 mm). Das Leck ist dort also
  auch zu erwarten; gerechnet ist es auf `medium` noch nicht.
* Im Vollblock wurde ε bei festem Netz vergrößert. Die Abweichung von Johnson bei halbem Riss kommt
  deshalb vor allem von ε/W = 0,09 bis 0,25. Umgerechnet ist der Riss mit der isotropen Form (0,3/0,5)
  elektrisch um 0,9 bis 1,1 ε länger, mit 0,5/0,7 um 1,7 bis 1,9 ε.
* Meine Erklärung, nicht gesondert geprüft: Die anisotrope Form sperrt nur entlang ∇s der einzelnen
  Zelle. Auf einem unregelmäßigen Netz zeigt ∇s je Zelle in eine andere Richtung, und das Potential
  findet einen Weg. Die Fälle 02 und 08 liefen auf regelmäßigen Netzen entlang der Rissebene.
* Preis der isotropen Form: R_x und R_z (Strom entlang der Rissebene) steigen stärker, bei ganzem Riss
  auf 1,15 und 1,18 statt 1,06 und 1,06 (0,3/0,5). Ein ebener scharfer Riss änderte sie nicht; was
  davon im Schaum echt ist, zeigen diese Rechnungen nicht.

### Löser, Schale, Takt, Übersetzung

* **Prozesszahl:** R mit 3 gegen 8 Prozesse, Zustand 40: relativ 4e-14.
* **Löser** (100 188 Knoten, 3 Prozesse): MUMPS 1,3 s, `cg_hypre` 0,5 s je Lösung. Widerstände über 14
  gemeinsame Zustände relativ höchstens 5,1e-12 verschieden. Bei durchgerissenem Schaum lag die
  Strombilanz von `cg_hypre` achtmal über 1e-5, dann rechnete MUMPS nach (so eingebaut). `cg_gamg` lief
  nicht: Strombilanz 0,18 bis 0,75 und falsche Widerstände, ohne Fehlermeldung des Lösers.
* **Quadratur:** Grad 2 oder 4 statt der UFL-Schätzung ändert R um höchstens 1,1e-5.
* **Schale:** Erkennungsdicke +0,067 mm (+0,15 mm) ändert R0 um 2 bis 5 % (4 bis 9 %), R_y/R_y0 bei halbem
  Riss aber nur um 0,01 % (0,3 %). Ganz ohne isolierte Schale halbiert sich R_y0 etwa (0,053 statt
  0,100), R_y/R_y0 ist im selben Zustand 2,000 statt 1,993: die Schale reißt mit. Nur ein Zustand geprüft.
* **Takt:** Aus den Juli-Feldern (jeder 5. Schritt gespeichert): Auslesung nur jeden 10. Schritt gibt bis
  3,7 % Interpolationsfehler in R_y/R_y0 (bis Faktor 50), jeden 20. bis 10 %. Empfehlung: jeder Schritt.
* **Übersetzung:** Der Bruchlauf übersetzt nicht in jedem Schritt neu. 92 Dateien im Cache nach dem
  ersten Schritt, danach 104 ab Schritt 5 (erste Feldausgabe), unverändert bis Schritt 44.
* **Keine Rückwirkung:** `check_no_feedback.py` mit 1, 2, 4, 8 Prozessen: w, wm1 und wrestart nach der
  Auslesung Byte für Byte gleich. Dabei auch geprüft: Knoten- und Freiheitsgrad-Reihenfolge stimmen auf
  diesem Netz überein, x_tip ist also richtig zugeordnet.

### Bruchlauf mit Auslesung (`local_results_20270102/bruchlauf_45_schritte/`)

* 068-Netz, 8 Prozesse, 45 Schritte bis t = 0,0227, Werkstoff wie im Juli-Lauf vom 14.07.2026
  (E = 73000, ν = 0,36, G_c = 1, ε-Faktor 20, η = 0,001), Auslesung isotrop und anisotrop mit 0,5/0,7.
  Exit 0, Fehlerausgabe leer.
* **Gegen den Juli-Lauf** (4 Prozesse, ohne Auslesung): 45 von 45 Zeilen in allen 15 Spalten gleich,
  ebenso Zeit, Schrittweite und Iterationszahl jedes Schritts.
* **Gegen die eigenen gespeicherten Felder** (`readout_from_fields.py`, 6 Prozesse): 9 Zustände, größte
  relative Abweichung von R 3,9e-11. Strombilanz im Lauf höchstens 3,3e-13.
* **Verlauf:**

  | Schritt | t | x_tip in mm | R_x/R_x0 iso | R_y/R_y0 iso | R_z/R_z0 iso | R_y/R_y0 aniso |
  |---|---|---|---|---|---|---|
  | 0 | 0 | −29,30 | 1,015 | 1,138 | 1,015 | 1,050 |
  | 10 | 0,0049 | −29,30 | 1,041 | 1,164 | 1,032 | 1,144 |
  | 27 | 0,0185 | −29,30 | 1,051 | 1,206 | 1,040 | 1,177 |
  | 32 | 0,0205 | −27,44 | 1,057 | 1,271 | 1,048 | 1,233 |
  | 44 | 0,0227 | −25,41 | 1,062 | 1,365 | 1,057 | 1,309 |

* **R0 ist der rissfreie Zustand (s = 1)**, nicht der erste Zeitschritt: In den ersten etwa 10 Schritten
  baut sich das Rissprofil des Anfangsrisses erst auf (Viskosität), R_y steigt dabei ohne
  Rissfortschritt von 1,138 auf 1,164 (iso) und von 1,050 auf 1,144 (aniso).
* **Kosten:** Median 52,0 s je Schritt, davon 6,5 s für zwei Varianten, also sechs Lösungen mit MUMPS.
  Einzelne Schritte zu Beginn dauerten länger, weil andere Prüfungen nebenher liefen.
* **Endfassung:** Nach dem Start des Laufs kam nur die Pflichtangabe `anisotropic` hinzu. Danach
  geprüft: 2 Schritte mit `cg_hypre` und `--readout_every 2` (Werte wie zuvor, dazwischen `nan`), und
  Abbruch bei zu kleiner Schwelle, fehlender Form und falscher Prozesszahl.


### Nicht geprüft / offen (Stand 02.01.2027)

* Leck der anisotropen Form und Zeiten von `cg_hypre` auf `medium`; beides lässt sich in P3/P4 messen.
* Schrittzeit und Speicher des Bruchlaufs auf `medium`.
* Der vollständige 068-Lauf mit Auslesung im Lauf (gehört zu P5). Für den ganzen Rissweg gibt es bisher
  nur die Auslesung aus den Juli-Feldern.
* Bezug für einen scharfen Riss im Schaum: es gibt keinen; die Formen sind nur untereinander verglichen.
* Die offenen Punkte vom 31.12. bestehen weiter, soweit oben nicht beantwortet.

### Entscheidungen bei Alex (Stand 02.01.2027)

1. Neu: Form der Leitfähigkeit im Riss. Vorschlag: isotrop mit 0,3/0,5 als Hauptgröße auf `medium`,
   anisotrop als zweite Spalte mitschreiben.
2. Beginn von P3 (Leitung ohne Riss auf den 016- und 017-Netzen). Die Netze liegen auf dem Cluster.
3. Unverändert offen vom 31.12.: Commit in `dolfinx_alex`, alter Übersetzungs-Cache, Netzkopie auf dem
   Mac, Netz `medium` trotz „bad".

---

## Session 2026-12-31 (zweiter Prüfjob 60097500: P1 auf dem Cluster bestanden)

### Kurzfassung

* Alex hat am 31.12. die Einreichung von `p1-078-verif` freigegeben (96 Kerne, 90 min, höchstens
  144 Kernstunden, Konto `p0023647`).
* Von 09:05 bis 10:30 wies der Cluster den Login ab; seit 10:50 geht er wieder. Grund unbekannt, das
  Nutzerkonto ist nicht abgelaufen (`account_expire`: 15.04.2027).
* **Job 60097500** (`p1-078-verif`, Konto `p0023647`): eingereicht 10:51:43, gelaufen 13:25–13:47,
  COMPLETED, Exit 0, 34,5 Kernstunden.
* **P1 ist damit auch auf dem Cluster bestanden:** R hängt nicht von der Prozesszahl ab (1, 4, 8 auf
  dem Mac; 32, 96 auf dem Cluster; zwei Netze), `evaluate_at_points` arbeitet parallel, die Fälle
  01–07 laufen im Cluster-Container wie am 11.11.2026.
* Neu für P5: 96 Prozesse sind auf dem großen Netz nicht schneller als 32 (direkter Löser).
* Aus den Meldungen des HRZ: Der Cluster ist vom 18.01.2027, 15:00, bis voraussichtlich 20.01.2027
  abends abgeschaltet. Das betrifft die Planung von P5.

### Login abgewiesen (31.12., ab 09:05)

* `ssh lcluster13.hrz.tu-darmstadt.de`: Verbindung steht, der Server nimmt den Schlüssel an (`Server
  accepts key`), danach `Connection closed by 130.83.138.220 port 22`. Dasselbe auf
  `lcluster14.hrz.tu-darmstadt.de` (steht in `~/.ssh/config` als `lichtenberg`). Es liegt also nicht an
  einem einzelnen Login-Rechner. Am 29.12. bis 22:40 ging derselbe Aufruf noch.
* `lcluster20.hrz.tu-darmstadt.de` (Ausweichrechner im Auftrag): Zeitüberschreitung beim Verbinden. In
  der Liste des HRZ „Login Nodes Currently Available (as of December 2026)" steht er nicht mehr; dort
  stehen `lcluster13`–`19` (i01), `lcluster1`–`7` (i02) und `lcluster21`–`27` (i03).
* Nachrichtenseite des HRZ (gelesen 31.12., 09:10): keine Wartung und kein Ausfall für heute gemeldet,
  jüngster Eintrag vom 16.12.2026.
* FAQ des HRZ „I cannot log in!": wenn der Login-Rechner antwortet, aber abweist, im dienstlichen
  Postfach nach einer Mail mit dem Betreff „Your account on the Lichtenberg High Performance Computer"
  sehen (Ablauf des Nutzerkontos). Das Ablaufdatum zeigt `account_expire`, aber nur nach dem Login.
  Ob das Konto abgelaufen ist, kann ich von hier nicht feststellen; die Mails liest Alex.
* Ich versuche den Login nicht in kurzer Folge weiter. Eine Schleife auf dem Mac prüft alle 20 Minuten
  (höchstens 8 Stunden), Protokoll `monitor_logs/login_wait_20261231.txt`.
* Nachtrag 10:50: Login geht wieder, siehe unten. Das Konto war nicht abgelaufen.

### Abschaltung des Clusters im Januar (Meldung des HRZ vom 14.12.2026)

* „HPC and Housing in L5|08: Power Outage of All Mains", 18.01.2027 15:00 bis 20.01.2027 20:00. Der
  Cluster samt Dateisystemen wird am Montag, 18.01., um 15 Uhr heruntergefahren; kein Zugang zu
  Login-Rechnern und Daten. Wiederanlauf frühestens Mittwochmittag.
* Der Scheduler startet wartende Jobs nur, wenn sie sicher vor der Abschaltung fertig sind, und hält
  alle anderen bis danach. Das HRZ kündigt lange Wartezeiten davor an, besonders in `long`.
* Folge für P5: Ein Lauf mit 7 Tagen Zeitlimit startet nur, wenn er spätestens am 11.01.2027 um 15 Uhr
  beginnt, sonst erst nach dem 20.01. Kürzere Zeitlimits verschieben diese Grenze entsprechend.

### Login geht wieder, Job 60097500 eingereicht (31.12., 10:50–10:52)

* Die Warteschleife meldete um 10:50:34 den ersten erfolgreichen Login auf `lcluster13` (fünf
  abgewiesene Versuche von 09:10 bis 10:30, `monitor_logs/login_wait_20261231.txt`). Einen Grund nennt
  der Server nicht. `account_expire`: „Account as12vapa expires 2027-04-15", das Konto war also nicht
  abgelaufen. Die Vermutung aus der FAQ traf nicht zu.
* Vor der Einreichung, alles auf `logc0001`: `git merge --ff-only origin/main` von `b52413d` auf
  `3c6259d` (nur Protokolle und gesicherte Ausgaben, 19 Dateien, keine Änderung an Jobskripten);
  Sync nach Scratch (`~/sync_019_20261231a.log`, Code 23 wie immer wegen Studie 009); `cmp` HOME gegen
  Scratch über alle getrackten Dateien: 019 86 Dateien, 016 69 Dateien, keine Abweichung;
  `sha256sum -c SHA256SUMS`: 18 von 18; Container `alex-dolfinx.sif` 1 694 900 224 Bytes;
  `$HOME/dolfinx_alex` auf `main` `b6b103a`; Queue leer; Netz `medium` und `.leS` liegen noch auf
  dem Scratch (99 520 000 und 2 500 206 615 Bytes).
* Probelauf `DRY_RUN=1 p1_verification/submit_p1_CLUSTER.sh`: `sbatch --parsable -A p0023647 -t 90
  -n 96 -N 1 --mem-per-cpu=4000 -C i02 …/job_p1_verification_CLUSTER.sh`; `--test-only`: 96 Kerne
  auf `mpsd0108`, geschätzter Start 01.01.2027 04:03:30 (am 29.12. hieß es noch „sofort").
* Eingereicht 10:51:43: **Job 60097500**. `scontrol show job`: `Account=p0023647`,
  `JobName=p1-078-verif`, `NumCPUs=96`, `NumNodes=1-1`, `TimeLimit=01:30:00`, `MinMemoryCPU=4000M`,
  `Features=i02`, `Partition=deflt`, `JobState=PENDING`, Grund „Nodes required for job are DOWN,
  DRAINED or reserved for jobs in higher priority partitions". Höchstens 96 × 1,5 h = 144 Kernstunden.
* Überwachung: `monitor_MAC.sh 60097500 600 120` läuft auf dem Mac im Hintergrund
  (`monitor_logs/monitor_60097500.txt`).

### Job 60097500 fertig (31.12., 13:47): P1 auf dem Cluster bestanden

Alle Zahlen aus `p1_verification/cluster_results_60097500/` (Jobausgabe, JSON-Dateien, die beiden auf
dem Mac erzeugten Vergleichsdateien) und aus `sacct`.

* `sacct`: COMPLETED, Exit 0:0, Start 13:25:43 (der Scheduler hatte 01.01., 04:03 geschätzt), Ende
  13:47:16, 00:21:33, 96 Kerne auf `mpsd0224`, Konto `p0023647`, CPUTimeRAW 124 128 s = 34,5
  Kernstunden. `MaxRSS` des Batch-Schritts 47 705 656 K (alle Prozesse zusammen, so lese ich die
  Angabe). `.err`: 0 Bytes.
* **Vorprüfung (Schritt 0).** CPU Xeon Platinum 8470Q, `OPENBLAS_CORETYPE=SkylakeX`.
  `multiphysics.py` kommt aus dem Studienordner, `solution.py` aus `/home/utils/alex`. Der Container
  benutzt den Cache des Jobs, über `srun` und aus der Batch-Shell:
  `/tmp/fenics_jit_60097500_kL6pkA/fenics`, Einträge 0 → 8, erstes Formular 1,59 s, Wiederholung
  0,001 s. Startprobe mit 4 Prozessen: `mpirun` im Container „1 MPISIZE 4", `srun --mpi=pmi2`
  „1 MPISIZE 4", `srun` wie im 016-Skript „4 MPISIZE 1" (vier Einzelläufe). Gewählt: `mpirun`.
* **Fall 08, Netz 177 600 Tetraeder.** 32 Prozesse: 64 von 64 Prüfungen, 34 s. 96 Prozesse: 64 von 64,
  31 s. R_x, R_y, R_z (ohne Riss und alle Risslängen, 21 Werte): größte relative Abweichung gegen
  den seriellen Lauf auf dem Mac 1,42e-12 (32) und 1,43e-12 (96), 96 gegen 32: 7,7e-14. Über alle
  503 Zahlen der Datei: größte relative Abweichung 5,1e-8, und zwar bei einem Fehlerwert einer
  Prüfung, nicht bei einem Ergebnis.
* **Fälle 01–07 im Cluster-Container.** Alle acht Skripte bestanden, 259 s, 113 Prüfungen. Gegen die
  Ergebnisse vom 11.11.2026: 2645 Werte, größte relative Abweichung 3,78e-8 (Fall 01). Am 29.12.
  waren die Fälle 05–07 am Zeitlimit gescheitert; mit dem leeren Cache laufen sie durch.
* **Fall 08, Netz 3 686 400 Tetraeder, 640 297 Knoten (`--eps 0.0125`).** 32 Prozesse: 64 von 64,
  447 s. 96 Prozesse: 64 von 64, 468 s. R (21 Werte): 96 gegen 32: 2,3e-12; gegen den seriellen
  Lauf auf dem Cluster (aus 60025498): 5,6e-11 (32) und 5,4e-11 (96). R_y ohne Riss:
  15,999999999993847 (32), 15,999999999998579 (96), 15,999999999803805 (1). Bei a = 0,25:
  R_y/R_y0 = 1,02647295568859 (32 und 96 unterscheiden sich um 6e-15); R_y 16,42357 gegen Johnson
  16,40323 und 2D 16,42355.
* **Zeiten auf dem großen Netz** (je Lauf 21 Leitungslösungen mit MUMPS):

  | Prozesse | gesamt | Leitungslösung im Mittel | größte | Rissprofil im Mittel |
  |---|---|---|---|---|
  | 1 (aus 60025498) | 2762 s | 116,4 s | 1164,8 s | 64,7 s |
  | 32 | 447 s | 18,26 s | 18,59 s | 18,23 s |
  | 96 | 468 s | 18,71 s | 34,53 s | 17,48 s |

  96 Prozesse bringen gegenüber 32 nichts; 32 gegenüber 1 den Faktor 6,4 bei der Leitungslösung.
  Die Lösung mit 1165 s aus dem ersten Job ist nicht wieder aufgetreten (dort liefen 96 Einzelläufe
  gleichzeitig auf dem Knoten; welche Lösung es war, habe ich nicht nachgesehen).
* Cache am Ende: 605 Dateien, 20 MB. Der alte Cache im HOME wurde nicht angefasst.
* Textausgaben gesichert (47 Dateien, 0,9 MB); H5/XDMF bleiben auf dem Scratch.

**Folgerung für P2 und P5 (Abschätzung, keine Messung am Schaum):** Das Netz `medium` hat 628 521
Knoten, etwa so viele wie das große Riegelnetz. Drei Stromrichtungen je Zeitschritt kosten mit dem
direkten Löser dann grob 3 × 18 s ≈ 1 min je Schritt, unabhängig davon, ob 32 oder 96 Prozesse
rechnen. Ob das trägt, hängt an der Schrittzahl und der Schrittzeit des Bruchlaufs, die noch
niemand gemessen hat. In P2 lokal prüfen: iterativer Löser (`cg_hypre`, `cg_gamg`) trotz
`eta_e = 1e-8`, und ob die Auslesung nur jeden n-ten Schritt nötig ist.

### Nicht geprüft / offen (Stand 31.12.)

* Mehr als ein Knoten: Der Start über `mpirun` im Container ist nur auf einem Knoten gezeigt.
* Iterative Löser für das Leitungsproblem sind weiterhin nicht gelaufen.
* Schrittzeit des Bruchlaufs auf `medium`: keine Messung. Speicher: Fall 08 auf dem großen Netz kam
  mit 47,7 Mio. K `MaxRSS` aus; für den Bruchlauf (drei Verschiebungen und s je Knoten) gibt es
  keine Zahl.
* Ob die entarteten Zellen an der Außenfläche der Schale die Löser stören (erst P3 zeigt es).
* Ob die 017-Netze dieselbe Schale haben wie 016; h ≤ ε/2 für das 068- und die 017-Netze.
* SHA-256 der `.leS`-Kopie auf der Toshiba-Platte; `docker run`-Zweig von `run_all_local.sh`;
  ob das Netz bitgleich wieder entsteht.
* Ob frühere Läufe (015–018) als ein MPI-Lauf liefen und in jedem Schritt neu übersetzt haben.
* Warum der Login am 31.12. von 09:05 bis 10:30 abgewiesen wurde.

### Entscheidungen bei Alex (Stand 31.12.)

1. Erledigt am 31.12.: Freigabe und Einreichung des korrigierten Prüfjobs (60097500), bestanden.
2. Offen: Beginn von P2 (Auslesung im Bruchlauf, zuerst lokal auf dem 068-Netz, ohne Cluster).
3. Offen: Commit von `multiphysics.py` und 078 in `dolfinx_alex` (Branch nennt Alex).
4. Offen: alter Übersetzungs-Cache im Cluster-HOME (16 GB, 502 719 Dateien): löschen oder lassen.
5. Offen: dauerhafte Kopie des Netzes `dlfx_mesh.h5` (99,5 MB) vom Scratch auf den Mac.
6. Offen: Netz `medium` trotz „bad" verwenden und in P3 prüfen (mein Vorschlag) oder neu erzeugen.

---

## Session 2026-12-29 (P0 Bestandsaufnahme, P1 lokal, Vorbereitung Cluster)

### Kurzfassung

* Eingereicht, jeweils nach Freigabe von Alex: Netzjob 60023993 (`mesh-les-frac`, `medium`, 29.12.
  19:11) und Prüfjob 60025498 (`p1-078-verif`, 29.12. 19:53). Der Prüfjob lief ins Zeitlimit (TIMEOUT
  nach 01:30:09) und hat 144,2 Kernstunden verbraucht, ohne die Frage von P1 zu beantworten: `srun`
  hat die Prozesse nicht verbunden.
* Der Netzjob ist fertig (Exit 0, 13:39 min, 7,3 Kernstunden): Netz `medium` der ganzen Probe mit
  628 521 Knoten und 2 638 437 Tetraedern. Die Schwelle der Leitfähigkeitsfunktion ist darauf
  eingehalten, aber knapp; der Qualitätsbericht der Pipeline nennt das Netz „bad" (entartete Zellen
  an der Außenfläche der Schale).
* Zwei Befunde zum Cluster, beide betreffen auch die Skripte von 016: (1) `srun … apptainer exec`
  startet N serielle Einzelläufe statt eines MPI-Laufs. (2) Der Übersetzungs-Cache von DOLFINx auf dem
  Cluster enthält 502 719 Dateien (16 GB) und macht jeden Formular-Aufruf 0,44 s langsam. Das
  Jobskript von P1 ist für beides korrigiert und lokal vollständig getestet; neu eingereicht ist nichts.
* Auf `medium` (ganze Probe JM-25-77) ist nie ein Bruchlauf durchgelaufen, und das Netz gab es
  nirgends mehr. Es wird mit dem unveränderten Netzjob von 016 neu erzeugt.
* Die Projektnummer bleibt `p0023647` (Verlängerung bis 30.11.2027).
* Fall 08 von 078 (3D-Stab mit Riss, drei Stromrichtungen, MPI) läuft lokal mit 1, 4 und 8 Prozessen:
  64 Prüfungen je Lauf bestanden, R hängt nicht von der Prozesszahl ab.
* Befund aus Fall 08: `evaluate_at_points` verlor Punkte auf Stirnflächen. Behoben mit einem neuen
  optionalen Argument `tolerance`; die Fälle 01–07 liefern damit dieselben Zahlen wie vorher.
* Commit und Push dieses Ordners nach `Meshing`: von Alex am 29.12. freigegeben (Dateiliste und Hinweis
  auf die öffentlichen Repos lagen ihm vor). Der Commit in `dolfinx_alex` ist zurückgestellt.

### P0 Bestandsaufnahme (nur gelesen)

**Cluster** (`lcluster13`, Nutzer `as12vapa`, 29.12.2026 16:17–18:40):

* `squeue`: keine Jobs.
* `$HOME/meshing/Meshing`: `main` auf `057e029`, fünf Commits hinter GitHub (`83c21bd`); die fünf
  Commits betreffen nur 015/017 (Doku, Kontoregel), 016 ist gleich.
* `$HOME/dolfinx_alex`: `main` auf `b6b103a`, sauber. `multiphysics.py` und 078 fehlen dort.
  Container `alex-dolfinx.sif` vom 02.03.2026.
* SHA-256 `alex/*.py` Mac gegen Cluster: 14 von 16 gemeinsamen Dateien identisch. `postprocessing.py`
  und `solution.py` weichen nur durch die uncommitteten Änderungen auf dem Mac ab (dort u. a.
  `NEWTON_TYPE=snes`); die committeten Stände sind gleich.
* Scratch: `find $HPC_SCRATCH/pygalmesh -type f | wc -l` = 0. Nur leere Ordner mit Zeiten zwischen
  17.10. und 16.12.2026. Damit fehlten Netzarchiv, alle `.leS`, die synchronisierten Skripte und alle
  016-Ergebnisse. Lesart: automatische Bereinigung nach einigen Wochen (nicht in der HRZ-Doku
  nachgeschlagen).
* Quota: HOME 45,88 von 50 GiB; Scratch 2,34 GiB von 20 TiB.
* `sacct` seit 31.08.2026 für 016: Tabelle in `JOBS.md`. Der einzige fertige Bruchlauf (54434208,
  29:56 min, 96 Kerne) lief auf dem kleinen Riegel mit 34 657 Tetraedern. Auf `medium`: 54484380
  vor dem Start abgebrochen, 54484919 nach 60 min auf 32 Kernen (i02) im Zeitlimit.
* Kernstunden (`sreport -t Hours cluster AccountUtilizationByUser Accounts=p0023647`): Konto
  5 368 732 CPU-Stunden seit 01.01.2026, davon `as12vapa` 3 532 029; seit 31.08.2026 Konto
  1 444 385, `as12vapa` 1 245 407. `csreport` zeigt für `p0023647` nur die Zeile Dez 2025
  (0,115 k verbraucht, 0 bewilligt); das Restkontingent ist daraus nicht ablesbar.
* Konten des Nutzers (`sacctmgr`): `p0023647` (Standardkonto, MaxSubmit 1000), `l0003507`,
  `special00008`, `project02338` und `project02668` (beide MaxSubmit 0).

**Mac:**

* `dolfinx_alex`: Branch `klaim-rev2-part16`, HEAD `ebdd47b`, ein Commit nicht gepusht.
  `multiphysics.py` und `078-…` ungetrackt; `solution.py` und `postprocessing.py` geändert.
* `Meshing`: `main` auf `83c21bd`, gleich mit GitHub.
* Nächste freie Nummern: `dolfinx_alex/shared/scripts` 080, `pygalmesh/data/scripts` 019 (dieser Ordner).

**Netzquellen** (Reihenfolge des Auftrags):

| # | Quelle | Befund |
|---|---|---|
| 1 | Cluster-Archiv des 016-Netzes `medium`, `JM-25_77_85p55.leS` | beides gelöscht |
| 2 | Mac, vier 017-Netze (JM-25-71, -77, -83, -88, r4) unter `Publications/03_Folgepaper_…/projects/a02/auswertung_017/daten/netze/` | vorhanden, zusammen 646 MB; JM-25-77: 3 157 990 Tetraeder, 892 799 Knoten. Archive `017_freeze_meshes_20260915.tar.gz` (182 MB) und `017_freeze_voxel_20260915.tar.gz` daneben. Ob sie dieselbe Schale haben wie 016: nicht geprüft |
| 3 | Mac, Beispielnetz `068-…/input_mesh/dlfx_mesh.{xdmf,h5}` | vorhanden, 381 039 Tetraeder, 14,6 MB |
| 4 | Toshiba-Platte (`/Volumes/TOSHIBAEXT`) | alle vier `.leS` unter `MacbookExtension_Backup_2026-12-17/Archiv-2026-10-26/Downloads/documents-export-2026-10-20/`. Kein 016-Netz |
| 5 | Zenodo `10.5281/zenodo.16980358` | 32 Dateien, 21,9 GB: XRM-DICOM der Proben A/B/C (15,1 µm), keine `.leS`, keine Netze. Öffentliche TIB-Suche: kein Treffer zu TRR 375. Nichts heruntergeladen |
| 6 | Neu erzeugen | nötig |

`JM-25_77_85p55.leS` liegt auch auf dem Mac:
`Meshing/pygalmesh/data/scripts/014-Yield-Surface-From-leS/A01_segmented/` (2 500 206 615 Byte).

### Projektnummer (Frage von Alex am 29.12.)

* JARDS (Antragsliste, im Browser gelesen, nichts geändert): Projekt `p0023647`, Anträge 23647
  (01.12.2024–30.11.2025), 25962 (01.12.2025–30.11.2026) und 30078 (01.12.2026–30.11.2027, Call
  2027/2). Die Verlängerung läuft unter derselben Projektnummer. Daneben steht ein offener Entwurf
  25836 (letzte Änderung 04.11.2026), den ich nicht angefasst habe.
* Cluster: `sacctmgr` zeigt keine neue Nummer. `sbatch --test-only -A p0023647 …` wird angenommen.
  Im Dezember 2026 lief auf `p0023647` noch kein Job (`sacct -S 2026-12-01`: leer).
* Vorgabe von Alex: nicht auf dem Lehrstuhlprojekt rechnen.

### Daten auf den Cluster kopiert (freigegeben am 29.12.)

* Quelle: Mac, `…/014-Yield-Surface-From-leS/A01_segmented/JM-25_77_85p55.leS`.
* Ziel: `$HPC_SCRATCH/pygalmesh/data/resources/A01_segmented/`, 2 500 206 615 Byte, rsync, 13,5 min.
* SHA-256 auf beiden Seiten: `5aec0eb4bc275c611e2dc9a350ab2c6a76bcebe5239f4fa1e405f38c9dc1f9dc`.
* Zeitstempel der Datei auf dem Cluster mit `touch` auf den 29.12. gesetzt (rsync hatte den 18.08.
  übernommen; unklar, ob die Bereinigung nach dem Dateialter geht).

### Cluster vorbereitet (nichts eingereicht)

* `git merge --ff-only origin/main` in `$HOME/meshing/Meshing`: jetzt `83c21bd`. Vorher geprüft: keine
  eingehende Datei kollidiert mit ungetrackten oder geänderten Dateien.
* `SKIP_CONFIGS=1 016-Fracture-From-leS/02_create_folders_CLUSTER.sh`: Scratch hat wieder 7728 Dateien
  (4,9 G). rsync meldete Code 23 wegen einer einzigen Zeile, `cannot delete non-empty directory:
  data/scripts/009-Binning-Variation-CT-Stiffness/results` (dort liegt im HOME ein Verweis, auf Scratch
  ein Ordner; betrifft nur Studie 009). Alle 7727 Dateien des HOME-Baums sind auf Scratch vorhanden.
  016: 70 Dateien mit `cmp` verglichen, keine Abweichung. Protokoll: `$HOME/sync_016_20261229.log`.
* Probelauf des Netzjobs: `DRY_RUN=1 ONLY_MESH=1 submit_fracture_pipeline_CLUSTER.sh
  config-fracture-JM-25-77-medium.json` → `sbatch -t 1440 -p mem …/job_generate_mesh_CLUSTER.sh
  config-fracture-JM-25-77-medium.json`. Kopf des Jobskripts: `-A p0023647`, `-n 32`,
  `--mem-per-cpu=45000`, `-C "m01&mem1536g"`, ein Knoten. `sbatch --test-only`: Start voraussichtlich
  30.12.2026 16:33 auf `mpqc0001`. Der Job löscht das Netzarchiv der Config und legt es neu an; das
  Archiv ist leer.
* SHA-256 auf Scratch und Mac gleich: Config `9646a94d…`, `job_generate_mesh_CLUSTER.sh` `58a07719…`,
  `run_generate_mesh_CLUSTER.sh` `a8924194…`.

### P1 lokal: Fall 08 von 078

Dateien (alle in `dolfinx_alex/shared/scripts/078-multifunctional-extension/`, ungetrackt):
`08_conduction_bar_3d_mpi.py`, `run_08_mpi_local.sh`, Ergebnisse `results/08_conduction_bar_3d_mpi*`.
README (Befund 6), CLAUDE.md und `run_all_local.sh` von 078 ergänzt.

**Aufbau.** Stab 1 × 4 × 0,25, Rissebene y = 0, Rissfront entlang z, Wachstum nach +x, wie im
CT-Bruchlauf. Drei Elektrodenpaare: y (quer zum Riss, Bezug Johnson), x (entlang der Rissebene), z
(entlang der Rissfront). Schwellenfunktion in anisotroper und isotroper Form. Bezug: dasselbe Problem
in 2D auf den Knoten der x-y-Ebene (immer auf einem Prozess), Johnson, scharfer Riss.

**Ergebnis** (Container-Image `dolfinx_alex-alex-dolfinx`, aarch64, `docker run`, 29.12.2026):

| Netz | Tetraeder | Prozesse | Prüfungen | größte Abweichung von R zum seriellen Lauf | Zeit je Leitungslösung |
|---|---|---|---|---|---|
| ε/W = 0,05 | 177 600 | 1, 4, 8 | je 64 bestanden | 1,5e-12 | 0,58 / 0,40 / 0,42 s |
| ε/W = 0,025 (`--tag _eps0025`) | 825 600 | 1, 4, 8 | je 64 bestanden | 9,6e-12 | 5,73 / 2,71 / 2,43 s |

Quelle: `results/08_conduction_bar_3d_mpi_compare.json`, `…_eps0025_compare.json` und die Dateien
`…_np<N>.json`. Die Sondenpotentiale stimmen auf 1,0e-13 überein.

Zahlen für a/W = 0,5 (`…_np1.json`), Änderung von R gegen den Stab ohne Riss:

| ε/W | Form | R_y | Fehler der Risslänge in ε | R_x | R_z |
|---|---|---|---|---|---|
| 0,05 | anisotrop | +12,19 % (Johnson +11,03 %) | +0,45 | +0,088 % | +4e-8 |
| 0,05 | isotrop | +14,39 % | +1,22 | +1,42 % | +1,28 % |
| 0,025 | anisotrop | +11,64 % | +0,48 | +0,023 % | +1e-8 |
| 0,025 | isotrop | +12,90 % | +1,41 | +0,68 % | +0,64 % |

* 3D gegen 2D: R_y·T und R_x·T stimmen auf 4,1e-5 (ε/W = 0,05) und 2,2e-5 (0,025) überein.
* Strom entlang des Risses (x und z): Ein scharfer Riss ändert nichts. Die anisotrope Form hält das
  auf 0,09 % (R_x) und 7e-8 (R_z) ein, die isotrope fügt 0,6 bis 2,1 % hinzu. Für den Vortrag heißt
  das: In x und z ist ein kleines Signal bei isotroper Form ein Artefakt des Bandes.

**Befund `evaluate_at_points`.** Auf dem Netz mit ε/W = 0,025 fand die Funktion 18 von 445 Testpunkten
nicht, seriell wie parallel. Es sind die 18 Punkte auf den Stirnflächen y = ±2: Die Netzkoordinate dort
ist durch Rundung 1,1e-15 kleiner als 2 (mit einem Hilfsskript nachgemessen: Abstand zur nächsten Zelle
1,1e-15, kein Kandidat im Suchbaum). Auf dem gröberen Netz trifft die Rundung zufällig genau.
Änderung in `multiphysics.py`: neues optionales Argument `tolerance` (Länge, Voreinstellung 0 = Verhalten
wie bisher). Ein Punkt, der das Netz um höchstens diese Länge verfehlt, wird in der nächsten Zelle
ausgewertet; ein Punkt in einer Zelle irgendeines Prozesses hat Vorrang. Fall 08 prüft das (Punkte auf
den Flächen, eine halbe Toleranz außerhalb, 0,1 außerhalb).
SHA-256 von `multiphysics.py`: vorher `c8d6cc8e…`, jetzt `2be80895…`.

**Gegenprobe Fälle 01–07.** Mit der geänderten `multiphysics.py` in einer Kopie des Ordners gerechnet
(die gespeicherten Ergebnisse vom 11.11.2026 blieben unberührt): 8 Läufe bestanden, 113 Prüfungen,
alle 2645 Zahlen identisch mit den gespeicherten (größte relative Abweichung 0).

### P1 Cluster: vorbereitet in `p1_verification/`

* `078/`: Kopie der 078-Skripte (Stand 29.12.), `078/local_results_20261229/` mit den lokalen
  Ergebnissen von Fall 08 (1, 4, 8 Prozesse, zwei Netze), `078/reference_results_20261111/` mit den JSON
  der Fälle 01–07. Ein Ordner namens `results` ist im Meshing-Repo ignoriert (`.gitignore`, `**/results/`);
  das Jobskript kopiert die lokalen Ergebnisse deshalb vor dem Vergleich nach `078/results/`.
* `alex_overlay_multiphysics/alex/multiphysics.py` und `alex_overlay_078suite/alex/{solution.py,
  postprocessing.py}`: Kopien vom Mac. `alex` hat kein `__init__.py`; `in_container.sh` legt die Ordner
  vor den `PYTHONPATH` des Images. Lokal im Container geprüft: `multiphysics`, `solution`,
  `postprocessing` kommen aus den Zusatzordnern, `linearelastic` aus `/home/utils`.
  Erster Versuch mit ersetztem `PYTHONPATH`: `ModuleNotFoundError: No module named 'dolfinx'`. Das Image
  trägt den dolfinx-Pfad im `PYTHONPATH`; er darf nur ergänzt werden.
* `SHA256SUMS`: Prüfsummen aller Kopien; Jobskript und Einreichskript prüfen sie.
* `job_p1_verification_CLUSTER.sh`: (1) Fall 08 mit 32 und 96 Prozessen auf dem Netz der lokalen Läufe,
  Vergleich aller fünf Prozesszahlen; (2) Fall 08 mit `--eps 0.0125` (160 × 96 × 40 × 6 = 3 686 400
  Tetraeder, 640 297 Knoten; Größenordnung des Produktionsnetzes) mit 32 und 96; (3) Fälle 01–07 seriell in einer
  Kopie, Vergleich mit dem 11.11.
* Ressourcen: 96 Kerne × 4000 MB, 90 min, höchstens 144 Kernstunden. Zuerst `-C i01`, nach dem
  gescheiterten Probelauf `-C i02 -N 1` (siehe unten).
* Vergleiche in Schritt 1: die beiden Cluster-Läufe gegeneinander mit 1e-8 (`--min_processes 32`), alle
  fünf Prozesszahlen (Mac aarch64 gegen Cluster x86) mit 1e-6. Für die Fälle 01–07 lag der Unterschied
  zweier Architekturen bisher bei 4e-8 (README von 078); für das Leitungsproblem ist er nicht gemessen.

### Nach der Freigabe vom 29.12. abends

* Netzjob eingereicht: 60023993, 19:11:27, Konto `p0023647` (in `squeue` geprüft), wartet auf den
  Knoten mit 1,5 TB; SLURM schätzt den Start auf 30.12. 16:33.
* Commit `1ee438c` (dieser Ordner) nach GitHub gepusht, Cluster vorgezogen, Sync nach Scratch. `cmp`:
  019 40 Dateien, 016 70 Dateien, keine Abweichung. `SHA256SUMS` stimmt auf dem Cluster.
  rsync meldete wieder Code 23 wegen des Ordners `009-…/results` (siehe oben).
* Importprobe im Cluster-Container auf dem Login-Knoten (keine Rechnung): `multiphysics` kommt aus
  `alex_overlay_multiphysics`, `solution` und `linearelastic` aus `/home/utils`; mit
  `alex_overlay_078suite` kommen `solution` und `postprocessing` aus dem Zusatzordner. dolfinx 0.7.3.
* **Probelauf des Prüfjobs gescheitert:** `sbatch --test-only … -C i01` →
  „Constraint i01 is not longer allowed", `allocation failure`. Geprüft mit `sbatch --test-only`
  (reicht nichts ein), 96 Kerne, 90 min: `-C i02`, `-C i03`, `-C avx512` und kein Constraint werden
  angenommen, Start jeweils sofort. Mit 7 Tagen (Größe des Produktionslaufs) ebenso, Partition `long`.
* `sinfo`: i01 92 Knoten (48 frei, der Rest gesperrt oder im Abbau), i02 576 Knoten mit 104 Kernen,
  i03 240 Knoten mit 384 Kernen. Eine Ankündigung zum Ende von i01 steht nicht in den Nachrichten am
  Login-Knoten.
* Ohne `-N 1` verteilt SLURM 96 Tasks auf viele teilbelegte Knoten (im Test rund 90 Knoten auf i02).
  Frühere Läufe (`sacct`): 54434208 (96 Kerne, i01, fertig in 29:56 min) lief auf 2 Knoten, 54484919
  (32 Kerne, i02, Zeitlimit nach 60 min) auf 9 Knoten. Ob die Verteilung auf 9 Knoten den zweiten Lauf
  gebremst hat, ist nicht untersucht.
* Umstellung des Prüfjobs: `-C i02 -N 1` (Jobskript und Einreichskript). Folge für P5: Das
  Simulationsskript von 016 (`-C i01`, ohne `-N 1`) lässt sich so nicht mehr einreichen; die Kopie in
  dieser Studie bekommt `-C i02 -N 1`, wenn der Prüfjob auf i02 dieselben Zahlen liefert.
* Nachricht des HRZ vom 11.12.2026 am Login-Knoten: vorläufige Schutzmaßnahmen gegen Sicherheitslücken
  im Kernel, Jobs können abstürzen oder hängen, besonders bei MPI „All to All". Beim Prüfjob auf
  hängende Schritte achten.
* Commit `d876713` mit der Umstellung gepusht, Cluster vorgezogen, Sync, `cmp` (019: 41 Dateien, 016:
  70 Dateien, keine Abweichung), `SHA256SUMS` stimmt. Zweiter Probelauf 19:17: sauber. `sbatch
  --test-only`: 96 Kerne auf einem Knoten (`mpsd0008`), Partition `deflt`, Start sofort.
* `monitor_MAC.sh` überwacht den Netzjob vom Mac aus (wartend alle 10 min, laufend alle 2 min),
  Protokoll `monitor_logs/monitor_60023993.txt`. Feste Kontrollen am 30.12. um 9:07 und 17:12.

### Prüfjob 60025498 (29.12., 19:53): Prozesse nicht verbunden

* Freigabe von Alex, vorher Pull (`54b774f`), Sync, `cmp` ohne Abweichung, Probelauf sauber. Eingereicht
  19:53:28, Start 19:53:29 auf `mpsd0004` (Xeon Platinum 8470Q), Konto `p0023647`, `.err` leer.
* **Befund:** `08_conduction_bar_3d_mpi_np32.log` enthält 32-mal `MPI: 1 process(es)` und 32-mal
  `ALL PASSED`; eine Datei `…_np32.json` entstand nicht (jeder Prozess schrieb `…_np1.json`). `srun -n 32
  … apptainer exec … python3` hat also 32 voneinander unabhängige serielle Läufe gestartet, mit 96 ebenso.
  Der Schritt meldete „PASS", weil jeder Einzellauf mit 0 endete; erst der Vergleich scheiterte (Step
  60025498.3 FAILED). Danach rechnete der Job 32 serielle Läufe auf dem Netz mit 3 686 400 Tetraedern.
* **Ursache** (auf dem Cluster nachgesehen): `scontrol show config`: `MpiDefault = pmix`. Das MPICH im
  Container (4.1.2, `--with-device=ch4:ofi`, sonst Voreinstellungen) ist ohne PMIx gebaut. Die Prozesse
  finden keinen Prozessmanager und starten jeder für sich.
* **Tragweite:** Das Simulationsskript von 016 startet genauso (`srun -n "$ntasks" … apptainer exec`,
  Zeilen 132–151). Ob frühere Läufe (016, 015, 017, 018) verbunden liefen, ist damit offen. Ich habe es
  nicht geprüft; ein gespeichertes Protokoll von 017 (`drucky_sigy100h2000/elastoplastic_std_y_log.txt`)
  zeigt keine doppelten Zeilen, was gegen unverbundene Läufe dort spricht. Möglich ist, dass sich die
  Voreinstellung des Clusters geändert hat. Zu klären, bevor P5 geplant wird.
* **Korrektur (vorbereitet, lokal getestet):**
  * Fall 08 hat die Option `--expect_processes N` und bricht mit Code 3 ab, wenn MPI eine andere Zahl
    meldet. Lokal im Container: 4 Prozesse bei erwarteten 8 → Exit 3; 1 Prozess bei erwarteten 4 →
    Exit 3; 4 bei 4 → `ALL PASSED`.
  * Das Jobskript macht in Schritt 0 eine Startprobe mit 4 Prozessen für drei Startarten: `mpirun` im
    Container (wie die lokalen Läufe), `srun --mpi=pmi2`, `srun` wie bisher. Gerechnet wird mit der
    ersten, die einen Lauf mit 4 verbundenen Prozessen liefert; sonst endet der Job mit Code 3, ohne zu
    rechnen. `mpirun -launcher fork -n 2` im Container auf dem Login-Knoten: `MPISIZE 2`.
  * Ein Lauf gilt nur als bestanden, wenn Exit 0, die Ergebnisdatei und die Zeile `MPI: N process(es)`
    da sind. Reihenfolge neu: kleines Netz, Fälle 01–07, großes Netz zuletzt. Zeitgrenze je Schritt.
    Ein vorhandener Ordner `078/results` wird am Anfang nach `078/results_before_<JobID>` verschoben.
  * Lokal im Container mit Ersatzbefehlen für `srun` und `apptainer` geprüft: keine Startart verbindet →
    Exit 3 ohne Rechnung; nur pmi2 verbindet → Wahl pmi2, Läufe mit 2 und 4 Prozessen bestanden.
  * Vollständiger Durchlauf des neuen Jobskripts lokal im Container (Prozesszahlen 2 und 4 statt 32 und
    96, kleines Netz, sonst unverändert): Wahl `mpirun`, alle Läufe von Fall 08 bestanden, Fälle 01–07
    bestanden und 2645 Zahlen identisch mit dem 11.11. (113 Prüfungen), Exit 0.
* Abbrechen durfte ich den Job nicht ohne Freigabe; eine Antwort auf die Frage danach kam nicht. Er
  lief bis zum Zeitlimit.

### Job 60025498 beendet (29.12., 21:23): Auswertung und zweiter Befund (Übersetzungs-Cache)

* `sacct`: TIMEOUT, Laufzeit 01:30:09, 96 Kerne auf `mpsd0004`, Konto `p0023647` → 144,2 Kernstunden.
  Schritte: 60025498.6 (96 serielle Läufe auf dem großen Netz) OUT_OF_MEMORY nach 46 min; 60025498.9
  (Fälle 01–07) vom Zeitlimit abgebrochen. `monitor_logs/monitor_60025498.txt`.
* Textausgaben gesichert nach `p1_verification/cluster_results_60025498/` (2,0 MB, 25 Dateien, nur Text;
  Zuordnung der Namen in `LIESMICH.md` dort). H5/XDMF sind auf dem Scratch geblieben.
* Was die Dateien trotzdem zeigen (alles serielle Läufe, also keine Aussage zu MPI):
  * Kleines Netz (177 600 Tetraeder), ein Prozess im Cluster-Container auf i02 gegen ein Prozess auf dem
    Mac: 520 Zahlen verglichen (ohne Zeiten), größte relative Abweichung 3,2e-8, und zwar bei einer
    Fehlergröße von 4,2e-8 (absolut 1,3e-15); R_y ohne Riss 15.999999999978712 gegen 15.999999999980407
    (`case08/…_np1.json` gegen `078/local_results_20261229/…_np1.json`).
  * Großes Netz (`--eps 0.0125`, 3 686 400 Tetraeder, 640 297 Knoten), ein Prozess: 64 von 64 Prüfungen
    bestanden (`case08/…_eps00125_np1.json`). Zeit 2762 s, davon 21 Leitungslösungen mit im Mittel
    116 s, die längste 1165 s; Speicher je Prozess knapp 10 GB (`sacct` MaxRSS 9 965 740 K). 96 solche
    Läufe gleichzeitig passen nicht in 96 × 4000 MB, daher der Speicherabbruch.
  * Fälle 01–04 auf i02 gegen den 11.11.2026: 2182 Werte, größte relative Abweichung 3,78e-8, alle 82
    Prüfungen bestanden (`suite_compare_auf_dem_mac_erzeugt.txt`). Die Fälle 05–07 fehlen.
* **Zweiter Befund: die Fälle 01–07 liefen viel zu langsam.** Fall 05 schaffte auf dem Cluster 254
  Zeitschritte in rund 8 Minuten; auf dem Mac braucht er 5 s für 305 Schritte. Mit diesem Tempo wäre
  auch der korrigierte Job an seiner Zeitgrenze gescheitert.
* **Ursache** (auf dem Login-Knoten gemessen, kein Job): DOLFINx legt übersetzte Formulare in
  `~/.cache/fenics` ab. Im Container ist `/home` der Ordner `shared`; der Cache liegt deshalb auf dem
  Host in `$HOME/dolfinx_alex/shared/as12vapa/.cache/fenics`. Dort liegen **502 719 Dateien, 16 GB**
  (älteste in einer Stichprobe vom 02.06.2025). Das sind 86 % aller Dateien und ein Drittel der Belegung
  des Cluster-HOME (45,9 von 50 GiB, 582 353 Dateien). Bei jedem Aufruf von `fem.form` wird dieses
  Verzeichnis gelesen:
  * mit diesem Cache: 0,44 s je Aufruf (erster Aufruf 3,1 s),
  * mit leerem Cache auf der lokalen Platte: 0,001 s je Aufruf (erster Aufruf mit Übersetzen 0,26 s).
* **Gegenprobe am echten Fall:** Fall 05 auf dem Login-Knoten mit leerem lokalem Cache: 22 s für beide
  Läufe einschließlich Übersetzen, `ALL PASSED`, 57 Zahlen wie am 11.11. (max. relativ 1,68e-10).
* **Tragweite:** Alle Läufe im Cluster-Container benutzen diesen Cache, also auch die von 016. Wie viel
  Zeit frühere Läufe dadurch verloren haben, habe ich nicht gemessen. Die Zahl der Dateien (je Modul
  vier, in einer Stichprobe von 20 000 Namen; das wären rund 125 000 übersetzte Module) legt nahe, dass
  Läufe in jedem Zeitschritt neu übersetzen, weil sich eine Zahl im Formular ändert. Das ist eine
  Vermutung; es gehört in P2 (Zeit je Schritt messen).
* **Korrektur im Jobskript von P1:** eigener, leerer Cache je Job über `XDG_CACHE_HOME`, zuerst unter
  `/tmp` auf dem Knoten, sonst im Arbeitsordner auf dem Scratch. Schritt 0 prüft über beide Wege in den
  Container (über `srun` und aus der Batch-Shell), dass DOLFINx diesen Cache benutzt und dort übersetzen
  und laden kann; sonst endet der Job mit Code 4, ohne zu rechnen. Der alte Cache wird nicht angefasst.
* Lokal im Container mit Ersatzbefehlen geprüft: vollständiger Durchlauf Exit 0 (Cache über beide Wege
  benutzt, Fall 08 mit 2 und 4 Prozessen bestanden, Fälle 01–07 113 Prüfungen bestanden, Cache am Ende
  605 Dateien, 26 MB, aufgeräumt); Container ohne die Cache-Variable → Exit 4 ohne Rechnung.
* Commit `9ef498b` gepusht, Cluster vorgezogen, Sync (`~/sync_019_20261229d.log`), `cmp` HOME gegen
  Scratch ohne Abweichung (019: 69 Dateien, 016: 70 Dateien), `SHA256SUMS` stimmt. Probelauf 21:41:
  sauber; `sbatch --test-only`: 96 Kerne auf einem Knoten (`mpsd0034`), Start sofort. Eingereicht ist
  nichts. In der Queue steht nur der Netzjob 60023993 (wartend, Schätzung 30.12. 16:33).

### Netzjob 60023993 fertig (29.12., 22:25): Netz `medium` geprüft

* `sacct`: COMPLETED, Exit 0:0, 00:13:39, 32 Kerne auf `mpqc0001`, Konto `p0023647` → 7,3 Kernstunden.
  Start 22:11:51, also früher als die Schätzung von SLURM (30.12. 16:33). `.err` 0 Bytes.
  `monitor_logs/monitor_60023993.txt`. Textausgaben: `mesh_job_60023993/` (108 KB, Zuordnung in
  `LIESMICH.md` dort).
* Netz (bleibt auf dem Scratch): `…/generated_meshes/JM-25-77/leS-reduce-4/JM-25-77_les_fracture_medium_segmented/subvolume_x0_y0/dlfx_mesh.h5`,
  99 520 000 Bytes, SHA-256 `69bf94f91c43b3addb0560b6d1543c778e8cbabea4f47219b8031205e5d38e99`.
  628 521 Knoten, 2 638 437 Tetraeder (vor dem Anschnappen an den Quader 2 958 580). Das sind
  2 514 084 Freiheitsgrade für u und s. Die Schätzung in 016 war rund 5 Mio Tetraeder und 3,7 Mio
  Freiheitsgrade. Quader: x −23,714…23,781, y −0,401…20,240, z −0,401…15,164 mm.
* Prüfliste aus den Notizen von 016: `mirrored_shape = (591, 297, 221)`, `material_multiplier` 1,9967;
  `shelled_shape = (711, 309, 233)`; im Protokoll keine Warnung „differs from meshed npy shape".
  Aluminiumanteil nach der Reduktion 14,545 % (Porosität 85,455 %). Netzvolumen 5229,4 mm³ gegen
  5374,5 mm³ aus den vernetzten Voxeln (18 030 487 × (66,8 µm)³): 2,7 % weniger.
* **Netzweite gegen ε** (`check_mesh_h.py`, ε = 1,03206 mm aus der Config, Ausgabe
  `mesh_job_60023993/netzpruefung_60023993.json`); h ist die längste Kante je Zelle:
  * Median 0,336 mm, 95 % unter 0,481, 99 % unter 0,528, Maximum 0,692 mm; ε/2 = 0,516 mm.
  * 39 582 Zellen (1,50 %) liegen über ε/2, im Band um die Rissebene (|y − y_mid| < ε) 2679 von 252 220.
    Die Regel „h ≤ ε/2" gilt also nicht für jede Zelle.
  * Worauf es ankommt: `minimum_threshold(h_max, ε)` = 0,285 liegt unter s_lo = 0,3. Die Schwelle
    0,3/0,5 ist damit auf diesem Netz zulässig, mit wenig Abstand (zulässig wäre h bis 0,736 mm).
* **Qualität.** Der Bericht der Pipeline (`reports/bericht_mesh_quality.txt`) lautet „bad": größtes
  Seitenverhältnis 653 020, kleinster Flächenwinkel 1,55e-4°, 8715 Tetraeder (0,055 %) mit einem
  Flächenwinkel unter 5°. Topologie (`bericht_mesh_topology.txt`) „bad": 3143 nicht-mannigfaltige
  Randkanten, keine doppelten, entarteten oder umgestülpten Tetraeder, kleinstes Volumen 7,3e-9 mm³.
  Eigene Auswertung mit q = 6√2·V/h³ (1 für das regelmäßige Tetraeder): 1488 Zellen mit q < 0,01,
  davon 1477 höchstens eine mittlere Kantenlänge von einer Außenfläche des Quaders entfernt; alle 134
  Zellen mit q < 0,001 liegen 0,06 bis 0,31 mm unter einer Außenfläche, also in der Schale. Sie
  entstehen offenbar beim Anschnappen der Knoten an den Quader (`bericht_mesh_snap_boundary.txt`:
  122 459 Knoten verschoben, 320 143 Tetraeder entfernt). Im Band um die Rissebene sind es 101 bzw. 11.
* Was das für die Rechnung heißt, zeigt keine Datei. Vergleichswert: ein Netz von 011 hatte „bad" mit
  Seitenverhältnis 60. Der billigste Test ist P3 (Leitung ohne Riss auf diesem Netz) und der
  Zeittest: Meldet MUMPS dort Fehler oder stimmen Stromein- und -austritt nicht, muss das Netz ohne
  die entarteten Zellen neu erzeugt werden (in einer Kopie der Config in 019, 016 bleibt unverändert).
* Für die 017-Netze und das 068-Netz steht die Prüfung noch aus (`check_mesh_h.py` ist dafür da).

### Nicht geprüft / offen

* Ob die 017-Netze dieselbe Schale haben wie 016. h ≤ ε/2 für das 068- und die 017-Netze.
* SHA-256 der `.leS`-Kopie auf der Toshiba-Platte gegen die auf dem Mac.
* Der `docker run`-Zweig von `run_all_local.sh` in 078 ist weiterhin nie aus der Mac-Shell gelaufen
  (die Gegenprobe lief mit `NO_DOCKER=1` in einem Container).
* Iterative Löser für das Leitungsproblem (`--solver cg_hypre`, `cg_gamg` in Fall 08) sind nicht gelaufen.
* Schrittzeit auf `medium`: keine Messung. Vorschlag: ein kurzer Zeittest mit 96 Kernen, sobald P1
  geprüft ist (das Netz ist jetzt da).
* Ob die entarteten Zellen an der Außenfläche der Schale die Löser stören.
* Ob das Netz bei einem zweiten Lauf desselben Jobs bitgleich entsteht (Prüfsumme liegt jetzt vor).
* Ob frühere Läufe (015–018) in jedem Zeitschritt neu übersetzt haben (würde die Größe des Caches
  erklären) und ob sie als ein MPI-Lauf liefen.
* Welche der 21 Leitungslösungen auf dem großen Netz 1165 s brauchte (zehnmal so lang wie das Mittel).
* MPI auf dem Cluster ist weiterhin nicht nachgewiesen: Der korrigierte Prüfjob ist nicht gelaufen.

### Entscheidungen bei Alex

1. Erledigt am 29.12.: Netzjob `mesh-les-frac` freigegeben und eingereicht (60023993); Commit und Push
   dieses Ordners nach `Meshing` freigegeben.
2. Erledigt am 29.12.: Prüfjob `p1-078-verif` freigegeben und eingereicht (60025498), mit `-C i02 -N 1`
   statt `-C i01`. Ergebnis: TIMEOUT, siehe oben.
3. Offen: Commit von `multiphysics.py` und 078 in `dolfinx_alex` (Branch nennt Alex; für den Cluster
   nicht nötig).
4. Offen: neue Freigabe für den korrigierten Prüfjob `p1-078-verif` (Konto `p0023647`, 96 Kerne auf
   einem i02-Knoten × 90 min = höchstens 144 Kernstunden, keine Abhängigkeit).
5. Offen: Was mit dem alten Übersetzungs-Cache geschieht (`$HOME/dolfinx_alex/shared/as12vapa/.cache/fenics`,
   16 GB, 502 719 Dateien). Löschen macht ein Drittel des Cluster-HOME frei und ist gefahrlos, solange
   kein Job daraus liest (die Dateien entstehen bei Bedarf neu). Ich lösche nichts ohne Freigabe.
6. Offen: dauerhafte Kopie des Netzes. `dlfx_mesh.h5` (99,5 MB) liegt nur auf dem Scratch, der nach
   Wochen geleert wird. Vorschlag: Kopie auf den Mac nach
   `Meshing/pygalmesh/data/resources/generated_meshes/JM-25-77/leS-reduce-4/JM-25-77_les_fracture_medium_segmented/`
   (rsync, danach SHA-256 vergleichen). Nicht kopiert, wartet auf Freigabe.
7. Offen: Netz trotz „bad" verwenden und in P3 und im Zeittest prüfen (mein Vorschlag) oder gleich
   ohne die entarteten Randzellen neu erzeugen.
