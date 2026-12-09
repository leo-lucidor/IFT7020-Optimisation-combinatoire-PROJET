#!/bin/sh
# Suite : abris à 100 % × délai d'alerte (lancée après lancer_nuit.sh).
set -e
cd "$(dirname "$0")/../../.."
python results/phase3/nuit/preparer_instances.py croise
python scripts/lancer_lot.py --brut results/raw/phase3_nuit --instances "results/phase3/instances/sensibilite/*CAP100_ALERT*.dzn" \
    --configs H+amorce=chuffed+lns_max=10 --solveurs highs --temps 300 -j 3 --csv results/phase3/nuit/croise.csv
echo FINI2
