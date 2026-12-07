"""Tests des formulations A et B sur les mini-instances (étape 10 du plan).

    pytest scripts/test_modeles.py -v

Nécessite MiniZinc avec Chuffed et OR-Tools CP-SAT (scripts/check_solvers.sh).
Les valeurs attendues sont justifiées à la main dans data/mini/SOLUTIONS.md.
En plus des valeurs, chaque solution est rejouée ici (contrôle minimal : population,
capacités, feu) puis vérifiée par le vérificateur indépendant (scripts/verificateur.py).
"""

import os
import shutil
from collections import defaultdict

import pytest

from chemins_B import lire_dzn
from resoudre import RACINE, resoudre
from verificateur import verifier_fichiers

MINI = os.path.join(RACINE, "data", "mini")
SOLVEURS = ["chuffed", "cp-sat"]

# instance -> (sauvés, makespan en pas, makespan en minutes)
ATTENDU = {
    "mini_01_libre": (30, 4, 4),
    "mini_02_goulot": (20, 6, 6),
    "mini_03_piege": (25, 4, 21),
}

pytestmark = pytest.mark.skipif(shutil.which("minizinc") is None, reason="MiniZinc absent")


def fichiers(nom):
    return os.path.join(MINI, nom + ".dzn"), os.path.join(MINI, nom + ".params.dzn")


def rejouer(res, inst, par):
    """Contrôle complet par le vérificateur indépendant (L4), puis contrôle simple."""
    rapport = verifier_fichiers(inst, par, res)
    assert rapport["valide"], "vérificateur : " + "; ".join(rapport["erreurs"][:5])
    d = lire_dzn(inst, par)
    tau, alerte, marge = d["travel_time_step"], d["alert_delay"], d["safety_margin"]
    cap = d["arc_capacity"]
    K = res["K"]

    def praticable(cell, k):
        l, c = cell
        return alerte + k * tau <= d["fire_arrival"][l - 1][c - 1] - marge

    flux = defaultdict(int)
    for k, u, v, nb in res["mouvements"]:
        u, v = tuple(u), tuple(v)
        assert abs(u[0] - v[0]) + abs(u[1] - v[1]) == 1, "déplacement non adjacent"
        assert 0 <= k < K
        assert praticable(u, k) and praticable(v, k + 1), f"passage dans le feu {u}->{v} au pas {k}"
        flux[(k, u, v)] += nb
    assert all(q <= cap for q in flux.values()), "capacité d'arc dépassée"

    par_abri = defaultdict(int)
    for k, j, nb in res["arrivees"]:
        cell = (d["shelter_row"][j - 1], d["shelter_col"][j - 1])
        assert praticable(cell, k), "abri atteint après le feu"
        par_abri[j] += nb
    for j, nb in par_abri.items():
        assert nb <= d["shelter_capacity"][j - 1], "capacité d'abri dépassée"

    total = sum(map(sum, d["population"]))
    assert res["sauves"] == sum(par_abri.values())
    assert res["sauves"] + res["perdus"] == total
    attendu_mk = max([k for k, _, nb in res["arrivees"] if nb > 0], default=0)
    assert res["makespan_pas"] == attendu_mk


@pytest.mark.parametrize("solveur", SOLVEURS)
@pytest.mark.parametrize("nom", sorted(ATTENDU))
def test_formulation_A(nom, solveur):
    inst, par = fichiers(nom)
    res = resoudre("A", inst, par, solveur, temps=60)
    assert res["statut"] == "OPTIMAL", res
    assert (res["sauves"], res["makespan_pas"], res["makespan_min"]) == ATTENDU[nom]
    rejouer(res, inst, par)


@pytest.mark.parametrize("solveur", SOLVEURS)
@pytest.mark.parametrize("nom", sorted(ATTENDU))
def test_formulation_B_assez_de_chemins(nom, solveur):
    """Avec assez de chemins candidats, B atteint l'optimum de A sur les mini-instances."""
    inst, par = fichiers(nom)
    res = resoudre("B", inst, par, solveur, temps=60, k_chemins=20)
    assert res["statut"] == "OPTIMAL", res
    assert (res["sauves"], res["makespan_pas"], res["makespan_min"]) == ATTENDU[nom]
    rejouer(res, inst, par)


@pytest.mark.parametrize("nom", sorted(ATTENDU))
def test_B_jamais_meilleur_que_A(nom):
    """Avec peu de chemins, B reste réalisable et jamais meilleur que A."""
    inst, par = fichiers(nom)
    a = resoudre("A", inst, par, "cp-sat", temps=60)
    b = resoudre("B", inst, par, "cp-sat", temps=60, k_chemins=1)
    assert b["statut"] == "OPTIMAL"
    rejouer(b, inst, par)
    assert (b["sauves"], -b["makespan_pas"]) <= (a["sauves"], -a["makespan_pas"])
