# Textergebnisse zu P2 (lokal, Mac, 02.01.2027)

| Datei | Inhalt |
|---|---|
| `bruchlauf_45_schritte/` | Bruchlauf auf dem 068-Netz mit Auslesung (8 Prozesse, 45 Schritte): Graphs-File, Newton-Protokoll, Diagnose; Vergleich mit dem Juli-Lauf und mit den eigenen gespeicherten Feldern (`compare_*.txt`) |
| `fields_july_variants.*` | sechs Varianten der Leitfähigkeit auf jedem 8. gespeicherten Zustand des 068-Laufs vom 14.07.2026 |
| `fields_july_all.*` | jeder gespeicherte Zustand bis 109 von 147 (danach von mir beendet, Schaum schon durchgerissen), `cg_hypre` |
| `fields_shell_solver.*` | ein Zustand: Schalendicke, Quadratur, Löser |
| `tight_block.*`, `tight_foam.*` | vorgegebener Riss auf unregelmäßigen Netzen |
| `no_feedback_np*.log.txt` | Felder nach der Auslesung unverändert, Knotenreihenfolge |
| `netzpruefung_068.txt` | h gegen ε/2 |
| `endfassung_und_abbruchpruefungen.txt` | Endfassung (2 Schritte, `cg_hypre`, jeder 2. Schritt) und drei gewollte Abbrüche |

In `fields_july_*` ist `t` die Zeit des Zustands, `separated_y` die Prüfung des Zusammenhangs ohne
Leitungsrechnung. Felddateien (H5/XDMF) liegen nur unter `p2_readout/results/` auf dem Mac.
Der Ordnername des Bruchlaufs nennt `std_alsi10mg_as_built`; gerechnet wurde mit E = 73000, nu = 0,36,
Gc = 1. Das Startskript setzt die Namen jetzt richtig.
