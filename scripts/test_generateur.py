"""Tests du générateur d'instances (étapes 7-8) et de la chaîne générateur -> modèles.

    pytest scripts/test_generateur.py -v
    GENERATEUR=chemin/wildFireGrid_corrige.mzn SCENARIO=chemin/scenario_defaut.dzn \
        pytest scripts/test_generateur.py -v

Par défaut, le générateur testé est models/wildFireGrid.mzn (version de Samuel sur main),
sans fichier de scénario. Ces tests décrivent ce que les modèles A et B attendent d'une
instance générée : tant que le générateur ne les respecte pas, ils échouent et le message
dit pourquoi.

Contrôles :
- le générateur se lance avec -D "wind=...; speed_idx=..." comme l'indique son en-tête ;
- la sortie contient tous les champs du format commun (models/data.dzn) ;
- population à évacuer nulle là où le feu n'arrive jamais (sinon les abris se remplissent
  au pas 0 sans évacuer personne de menacé) ;
- abris distincts, dans la grille, sur des cellules que le feu n'atteint pas avant l'horizon ;
- instance résolue par A (CP-SAT) et B (CP-SAT), solution rejouée sans erreur, et
  sauvés <= min(population, capacité des abris).
"""

import os
import re
import shutil
import subprocess

import pytest

from chemins_B import lire_dzn
from resoudre import RACINE, resoudre
from test_modeles import rejouer

GENERATEUR = os.environ.get("GENERATEUR", os.path.join(RACINE, "models", "wildFireGrid.mzn"))
SCENARIO = os.environ.get("SCENARIO")
MARGE = 4          # même valeur que data/params_defaut.dzn
PAQUETS_CIBLE = 40  # arc_capacity = population / 40, pour garder B à ~40-100 paquets
CHAMPS = ["rows", "cols", "population", "n_shelters", "shelter_row", "shelter_col",
          "shelter_capacity", "fire_arrival", "alert_delay", "travel_time_step", "horizon"]
# GEN_D : liste de valeurs -D séparées par « | » (ex. "k=9;|k=6;" pour models/grid/model.mzn).
# Par défaut : vent x vitesse, comme l'en-tête de l'ancien wildFireGrid.mzn.
GEN_D = os.environ.get("GEN_D")
SCENARIOS = (GEN_D.split("|") if GEN_D else
             [f"wind={v}; speed_idx={s};" for v, s in [("NW", 1), ("NW", 2), ("W", 2), ("S", 3)]])

pytestmark = pytest.mark.skipif(shutil.which("minizinc") is None, reason="MiniZinc absent")


def lancer(defs):
    cmd = ["minizinc", "--solver", "chuffed", GENERATEUR]
    if SCENARIO:
        cmd.append(SCENARIO)
    cmd += ["-D", defs]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600)


def _id(defs):
    return re.sub(r"\W+", "_", defs).strip("_")


@pytest.fixture(scope="module", params=SCENARIOS, ids=_id)
def instance(request, tmp_path_factory):
    p = lancer(request.param)
    assert p.returncode == 0, f"le générateur ne se lance pas avec -D : {p.stderr.strip()[:300]}"
    bloc = [b for b in p.stdout.split("----------") if "rows" in b][-1]
    chemin = tmp_path_factory.mktemp("gen") / f"{_id(request.param)}.dzn"
    chemin.write_text(bloc, encoding="utf-8")
    return str(chemin)


def test_dzn_valide(instance):
    """Le .dzn doit être lisible par MiniZinc avec les modèles (syntaxe, pas de champ inconnu)."""
    mzn = os.path.join(RACINE, "models", "formulation_A", "flot_etendu.mzn")
    params = os.path.join(RACINE, "data", "params_defaut.dzn")
    p = subprocess.run(["minizinc", "--instance-check-only", mzn, instance, params],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, f"MiniZinc refuse l'instance : {p.stderr.strip()[:300]}"


def test_champs_du_format(instance):
    texte = re.sub(r"%[^\n]*", "", open(instance, encoding="utf-8").read())
    presents = set(re.findall(r"^\s*(\w+)\s*=", texte, flags=re.M))
    manquants = [c for c in CHAMPS if c not in presents]
    assert not manquants, f"champs absents de la sortie : {manquants}"


def test_population_seulement_menacee(instance):
    d = lire_dzn(instance)
    jamais = [(r + 1, c + 1, d["population"][r][c])
              for r in range(d["rows"]) for c in range(d["cols"])
              if d["fire_arrival"][r][c] > d["horizon"] and d["population"][r][c] > 0]
    total = sum(p for *_, p in jamais)
    assert not jamais, (f"{len(jamais)} cellules jamais atteintes par le feu ont une population "
                        f"(total {total}) : elles remplissent les abris au pas 0")


def test_abris(instance):
    d = lire_dzn(instance)
    abris = list(zip(d["shelter_row"], d["shelter_col"]))
    assert len(abris) == d["n_shelters"] == len(d["shelter_capacity"])
    assert len(set(abris)) == len(abris), "deux abris sur la même cellule"
    for r, c in abris:
        assert 1 <= r <= d["rows"] and 1 <= c <= d["cols"]
        assert d["fire_arrival"][r - 1][c - 1] > d["horizon"], f"abri ({r},{c}) atteint par le feu"
    assert all(k > 0 for k in d["shelter_capacity"])


@pytest.mark.parametrize("modele", ["A", "B"])
def test_chaine_vers_modeles(instance, modele):
    d = lire_dzn(instance)
    if "alert_delay" not in d or "travel_time_step" not in d:
        pytest.fail("instance incomplète (alert_delay / travel_time_step) : les modèles la refusent")
    total = sum(map(sum, d["population"]))
    params = instance.replace(".dzn", ".params.dzn")
    with open(params, "w", encoding="utf-8") as f:
        f.write(f"safety_margin = {MARGE};\narc_capacity = {max(1, -(-total // PAQUETS_CIBLE))};\n")
    res = resoudre(modele, instance, params, "cp-sat", temps=60)
    assert "sauves" in res, f"aucune solution en 60 s : {res.get('statut')} {res.get('erreur', '')[:300]}"
    rejouer(res, instance, params)
    assert res["sauves"] <= min(total, sum(d["shelter_capacity"]))
