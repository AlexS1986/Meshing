#!/bin/bash
# Laeuft IM Container: legt die Ordner aus ALEX_OVERLAY (durch ":" getrennt) VOR den PYTHONPATH
# des Images und startet dann den uebergebenen Befehl. PYTHONPATH darf nicht ersetzt werden:
# das Image traegt darin auch den Pfad von dolfinx (lokal geprueft am 29.12.2026).
export PYTHONPATH="${ALEX_OVERLAY:+$ALEX_OVERLAY:}${PYTHONPATH:-}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export MPLBACKEND="${MPLBACKEND:-Agg}"
exec "$@"
