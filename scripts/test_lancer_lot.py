"""Test du lancement en lot (étape 16) sur les mini-instances.

    pytest scripts/test_lancer_lot.py -v
"""

import csv
import os
import shutil

import pytest

from lancer_lot import CHAMPS, main
from resoudre import RACINE

pytestmark = pytest.mark.skipif(shutil.which("minizinc") is None, reason="MiniZinc absent")


def test_lot_et_reprise(tmp_path):
    sortie = tmp_path / "lot.csv"
    motif = os.path.join(RACINE, "data", "mini", "mini_0[12]*.dzn")
    args = ["--instances", motif, "--configs", "A,B:k=20,A+redondante=false", "--solveurs", "chuffed",
            "--temps", "30", "--csv", str(sortie), "--brut", str(tmp_path / "brut")]
    main(args)
    with open(sortie, newline="", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    assert len(lignes) == 2 * 3
    assert set(lignes[0]) == set(CHAMPS)
    assert all(l["controle"] == "OK" and l["statut"] == "OPTIMAL" for l in lignes)
    assert len(os.listdir(tmp_path / "brut")) == 6
    # reprise : rien n'est relancé, une nouvelle config s'ajoute
    main(args[:3] + ["A,B:k=20,A+redondante=false,A1"] + args[4:])
    with open(sortie, newline="", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    assert len(lignes) == 2 * 4
    assert sum(l["config"] == "A1" for l in lignes) == 2
