"""Tests du générateur d'instances (models/grid/model.mzn) et de la chaîne générateur -> modèles.

    pytest scripts/test_generateur.py -v
    GEN_K="9,6,3,2" GEN_K_CHAINE="9,6" pytest scripts/test_generateur.py -v

Le générateur est lancé par scripts/generer_instance.py (résolution k par -D, vent et
vitesse du feu par une copie du scénario). Ces tests décrivent ce que les modèles A et B
attendent d'une instance générée.

Contrôles, pour chaque résolution k de GEN_K (défaut 9, 6, 3) :
- le .dzn est accepté par MiniZinc avec les modèles et contient tous les champs du format ;
- population à évacuer nulle là où le feu n'arrive jamais pendant la simulation ;
- abris distincts, dans la grille, sur des cellules que le feu n'atteint pas ;
- le pas de temps suit la taille de cellule (cellules plus petites -> pas plus court).
Pour chaque k de GEN_K_CHAINE (défaut 9 seulement, les grilles plus fines sont trop
longues pour un test) : A et B (CP-SAT, 60 s) trouvent une solution que le vérificateur
indépendant valide.
"""

import os
import re
import shutil
import subprocess

import pytest

from generer_instance import generer
from resoudre import RACINE, resoudre
from test_modeles import rejouer
from verificateur import Instance, lire_dzn

CHAMPS = ["rows", "cols", "population", "n_shelters", "shelter_row", "shelter_col",
          "shelter_capacity", "fire_arrival", "alert_delay", "travel_time_step", "horizon"]
K_STRUCT = [int(k) for k in os.environ.get("GEN_K", "9,6,3").split(",")]
K_CHAINE = [int(k) for k in os.environ.get("GEN_K_CHAINE", "9").split(",")]

pytestmark = pytest.mark.skipif(shutil.which("minizinc") is None, reason="MiniZinc absent")


def jamais_atteint(inst):
    """Valeur de fire_arrival qui signifie « jamais atteint » (écrite en commentaire)."""
    with open(inst, encoding="utf-8") as f:
        m = re.search(r"(\d+) = never reached", f.read())
    return int(m.group(1)) if m else None


@pytest.fixture(scope="module")
def instances(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("gen")
    return {k: generer(k, str(dossier)) for k in sorted(set(K_STRUCT + K_CHAINE))}


@pytest.mark.parametrize("k", K_STRUCT)
def test_dzn_valide(instances, k):
    inst, par = instances[k]
    mzn = os.path.join(RACINE, "models", "formulation_A", "flot_etendu.mzn")
    p = subprocess.run(["minizinc", "--instance-check-only", mzn, inst, par],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, f"MiniZinc refuse l'instance : {p.stderr.strip()[:300]}"


@pytest.mark.parametrize("k", K_STRUCT)
def test_champs_du_format(instances, k):
    texte = re.sub(r"%[^\n]*", "", open(instances[k][0], encoding="utf-8").read())
    presents = set(re.findall(r"^\s*(\w+)\s*=", texte, flags=re.M))
    manquants = [c for c in CHAMPS if c not in presents]
    assert not manquants, f"champs absents de la sortie : {manquants}"
    assert presents <= set(CHAMPS), f"champs inconnus : {presents - set(CHAMPS)}"


@pytest.mark.parametrize("k", K_STRUCT)
def test_population_seulement_menacee(instances, k):
    inst = instances[k][0]
    d = lire_dzn(inst)
    jamais = jamais_atteint(inst)
    assert jamais is not None, "le commentaire « <valeur> = never reached » est absent"
    hors_feu = [(r + 1, c + 1) for r in range(d["rows"]) for c in range(d["cols"])
                if d["fire_arrival"][r][c] >= jamais and d["population"][r][c] > 0]
    assert not hors_feu, (f"{len(hors_feu)} cellules jamais atteintes par le feu ont une "
                          "population : elles rempliraient les abris sans évacuer de menacés")
    assert sum(map(sum, d["population"])) > 0


@pytest.mark.parametrize("k", K_STRUCT)
def test_abris(instances, k):
    d = lire_dzn(instances[k][0])
    abris = list(zip(d["shelter_row"], d["shelter_col"]))
    assert len(abris) == d["n_shelters"] == len(d["shelter_capacity"])
    assert len(set(abris)) == len(abris), "deux abris sur la même cellule"
    for r, c in abris:
        assert 1 <= r <= d["rows"] and 1 <= c <= d["cols"]
        assert d["fire_arrival"][r - 1][c - 1] > d["horizon"], f"abri ({r},{c}) atteint par le feu"
    assert all(q > 0 for q in d["shelter_capacity"])


def test_pas_suit_la_resolution(instances):
    """Le pas de temps est le temps de traversée d'une cellule : il croît avec k."""
    pas = {k: lire_dzn(instances[k][0])["travel_time_step"] for k in K_STRUCT}
    ks = sorted(pas)
    assert all(pas[a] <= pas[b] for a, b in zip(ks, ks[1:])), pas
    for k in ks:
        d = lire_dzn(instances[k][0])
        assert (d["horizon"] - d["alert_delay"]) // d["travel_time_step"] >= 1


def test_vent_par_scenario(tmp_path):
    """Le vent passe par une copie du scénario et change bien la propagation."""
    nw = lire_dzn(generer(9, str(tmp_path), vent="NW")[0])
    w = lire_dzn(generer(9, str(tmp_path), vent="W")[0])
    assert nw["fire_arrival"] != w["fire_arrival"]


@pytest.mark.parametrize("modele", ["A", "B"])
@pytest.mark.parametrize("k", K_CHAINE)
def test_chaine_vers_modeles(instances, k, modele):
    inst, par = instances[k]
    res = resoudre(modele, inst, par, "cp-sat", temps=60)
    assert "sauves" in res, (f"aucune solution en 60 s (K = {Instance(lire_dzn(inst, par)).K}) : "
                             f"{res.get('statut')} {res.get('erreur', '')[:300]}")
    rejouer(res, inst, par)  # vérificateur indépendant
