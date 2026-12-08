#!/usr/bin/env bash
# Campagne de la phase 3 (protocole : results/phase3/PROTOCOLE.md).
# Reprise automatique : relancer la même commande ne refait pas les lancements déjà dans le CSV.
# Usage : bash results/phase3/lancer_campagne.sh [temps_limite_s] [processus]
set -u
T=${1:-120}; J=${2:-3}
CSV=results/phase3/campagne_t${T}.csv
BASE=results/phase3/instances/base
VAR=results/phase3/instances/variantes
PETITES="$BASE/grille_8x8_*[0-9].dzn,$BASE/grille_12x12_*[0-9].dzn,$BASE/grille_18x18_*[0-9].dzn"
TOUTES="$BASE/*[0-9].dzn"
VARS="$VAR/*[a-z0-9].dzn"
ACPSAT="A+redondante=false+anti_echange=false"
lot() { python scripts/lancer_lot.py --temps "$T" -j "$J" --csv "$CSV" --brut results/raw/phase3 "$@"; }
for INST in "$TOUTES" "$VARS"; do
  # méthodes à une seule graine (déterministes) : B Chuffed, AL HiGHS
  lot --instances "$INST" --configs B --solveurs chuffed --graines 0
  lot --instances "$INST" --configs AL --solveurs highs --graines 0
  # CP-SAT et LNS : 3 graines
  lot --instances "$INST" --configs "B,LNS" --solveurs cp-sat --graines 0,1,2
done
# A (flot étendu) : pas au-delà de 18x18 (24x24 : 400 000 variables, rien en phase 2)
for INST in "$PETITES" "$VARS"; do
  lot --instances "$INST" --configs A --solveurs chuffed --graines 0
  lot --instances "$INST" --configs "$ACPSAT" --solveurs cp-sat --graines 0,1,2
done
python scripts/analyser_lot.py "$CSV" -o results/phase3/figures_t${T}
