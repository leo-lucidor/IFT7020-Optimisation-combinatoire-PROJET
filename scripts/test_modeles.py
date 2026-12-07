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


# ---------------------------------------------------------------------------
# Phase 2 : versions 1 (base de comparaison), décomposition lexicographique, LNS
# ---------------------------------------------------------------------------

def solveur_dispo(nom):
    import subprocess
    p = subprocess.run(["minizinc", "--solvers"], capture_output=True, text=True)
    return nom.lower() in p.stdout.lower()


@pytest.mark.parametrize("modele", ["A1", "B1"])
@pytest.mark.parametrize("nom", sorted(ATTENDU))
def test_versions_1(nom, modele):
    """Les modèles de la phase 1 restent utilisables (base des comparaisons)."""
    inst, par = fichiers(nom)
    res = resoudre(modele, inst, par, "cp-sat", temps=60, k_chemins=20)
    assert res["statut"] == "OPTIMAL", res
    assert (res["sauves"], res["makespan_pas"]) == ATTENDU[nom][:2]
    rejouer(res, inst, par)


@pytest.mark.parametrize("option,solveur", [("redondante=false", "chuffed"),
                                            ("anti_echange=false", "chuffed"),
                                            ("recherche=2", "cp-sat")])
def test_options_A(option, solveur):
    """Les options d'ablation de A ne changent pas l'optimum.

    Non testé avec Chuffed : recherche=0 (l'ancienne stratégie ne prouve plus l'optimum de
    mini_01 et mini_02 en 30 s avec les contraintes de la v2) et recherche=2 (sans
    annotation, Chuffed ne trouve rien en 60 s). Ce sont des résultats d'ablation."""
    inst, par = fichiers("mini_03_piege")
    res = resoudre("A", inst, par, solveur, temps=60, options=[option], libre=False)
    assert res["statut"] == "OPTIMAL", res
    assert (res["sauves"], res["makespan_pas"]) == ATTENDU["mini_03_piege"][:2]


@pytest.mark.parametrize("option", ["redondante=false", "recherche=1", "recherche=3"])
def test_options_B(option):
    inst, par = fichiers("mini_02_goulot")
    res = resoudre("B", inst, par, "chuffed", temps=60, k_chemins=20, options=[option])
    assert res["statut"] == "OPTIMAL", res
    assert (res["sauves"], res["makespan_pas"]) == ATTENDU["mini_02_goulot"][:2]


@pytest.mark.parametrize("solveur", ["cp-sat", "highs"])
@pytest.mark.parametrize("nom", sorted(ATTENDU))
def test_A_lexicographique(nom, solveur):
    """A en deux phases (max sauvés, puis dichotomie sur le makespan) = même optimum."""
    if not solveur_dispo(solveur):
        pytest.skip(f"{solveur} absent")
    from resoudre import resoudre_lexico
    inst, par = fichiers(nom)
    res = resoudre_lexico(inst, par, solveur, temps=60)
    assert res["statut"] == "OPTIMAL", res
    assert (res["sauves"], res["makespan_pas"]) == ATTENDU[nom][:2]
    rejouer(res, inst, par)


@pytest.mark.parametrize("mode", ["lns", "direct"])
@pytest.mark.parametrize("nom", sorted(ATTENDU))
def test_lns_B(nom, mode):
    """LNS OR-Tools sur B : solution valide, jamais meilleure que l'optimum de A."""
    pytest.importorskip("ortools")
    from lns_B import resoudre_lns
    inst, par = fichiers(nom)
    res = resoudre_lns(inst, par, temps=5, k_chemins=20, mode=mode)
    rejouer(res, inst, par)
    assert (res["sauves"], -res["makespan_pas"]) <= (ATTENDU[nom][0], -ATTENDU[nom][1])
    if mode == "direct":  # CP-SAT seul prouve l'optimum de B, égal à celui de A ici
        assert res["statut"] == "OPTIMAL"
        assert (res["sauves"], res["makespan_pas"]) == ATTENDU[nom][:2]
