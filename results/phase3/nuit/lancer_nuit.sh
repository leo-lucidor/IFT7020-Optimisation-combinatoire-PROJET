#!/bin/sh
# Expériences de la nuit du 8 déc. (voir preparer_instances.py). Reprise automatique.
set -e
cd "$(dirname "$0")/../../.."
I=results/phase3/instances
lot() { python scripts/lancer_lot.py --brut results/raw/phase3_nuit "$@"; }
# 1. sensibilité (base 18×18 déjà dans hybride_t120.csv pour l'amorce LNS)
lot --instances "$I/sensibilite/*.dzn,$I/base/grille_18x18_*.dzn" --configs H+amorce=chuffed+lns_max=10 \
    --solveurs highs --temps 300 -j 3 --csv results/phase3/nuit/sensibilite.csv
# 2. plan complet
python results/phase3/nuit/preparer_instances.py factoriel
lot --instances "$I/factoriel/*.dzn" --configs H+amorce=chuffed+lns_max=10 \
    --solveurs highs --temps 300 -j 3 --csv results/phase3/nuit/factoriel.csv
# 3. amorce de H : B / Chuffed contre LNS (référence : hybride_t120.csv)
lot --instances "$I/base/*.dzn,$I/variantes/*.dzn" --configs H+amorce=chuffed+lns_max=10 \
    --solveurs highs --temps 120 -j 3 --csv results/phase3/nuit/amorce.csv
# 4. grille 72×72
python results/phase3/nuit/preparer_instances.py 72
lot --instances "$I/grand/grille_72x72_*.dzn" --configs H+amorce=chuffed+lns_max=60 \
    --solveurs highs --temps 3600 -j 1 --csv results/phase3/nuit/grand72.csv
echo FINI
