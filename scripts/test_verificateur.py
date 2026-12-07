"""Tests du vérificateur indépendant (L4). N'a pas besoin de MiniZinc.

    pytest scripts/test_verificateur.py -v

On part d'une solution optimale de mini_03_piege écrite à la main (voir
data/mini/SOLUTIONS.md), on vérifie qu'elle passe, puis on la casse de plusieurs
façons et on vérifie que chaque défaut est détecté.
"""

import copy
import json
import os

import pytest

from verificateur import Instance, lire_dzn, main, verifier

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MINI = os.path.join(RACINE, "data", "mini")


def instance(nom):
    return Instance(lire_dzn(os.path.join(MINI, nom + ".dzn"),
                             os.path.join(MINI, nom + ".params.dzn")))


# mini_03 : K = 13, abri (2,5) de capacité 25, arc_capacity 10.
#   (2,4) : 4 personnes vers l'abri au pas 0, entrent au pas 1 ;
#   (1,3) : 10 personnes par le haut, départ 0, entrent au pas 3 ;
#   (2,2) : 10 personnes par le bas, départ 0, entrent au pas 3 ;
#   (2,2) : 1 personne part au pas 1, entre au pas 4.
# 25 sauvés, 12 perdus, makespan 4 pas = 5 + 4*4 = 21 min.
SOL_MINI03 = {
    "modele": "main", "sauves": 25, "perdus": 12, "population": 37,
    "makespan_pas": 4, "makespan_min": 21, "K": 13,
    "mouvements": [
        [0, [2, 4], [2, 5], 4],
        [0, [1, 3], [1, 4], 10], [1, [1, 4], [1, 5], 10], [2, [1, 5], [2, 5], 10],
        [0, [2, 2], [2, 3], 10], [1, [2, 3], [2, 4], 10], [2, [2, 4], [2, 5], 10],
        [1, [2, 2], [2, 3], 1], [2, [2, 3], [2, 4], 1], [3, [2, 4], [2, 5], 1],
    ],
    "arrivees": [[1, 1, 4], [3, 1, 20], [4, 1, 1]],
}


def casse(modif):
    sol = copy.deepcopy(SOL_MINI03)
    modif(sol)
    return verifier(sol, instance("mini_03_piege"))


def a_erreur(rapport, prefixe):
    return any(e.startswith(prefixe) for e in rapport["erreurs"])


def test_solution_optimale_valide():
    r = verifier(SOL_MINI03, instance("mini_03_piege"))
    assert r["valide"], r["erreurs"]
    assert r["recalcule"]["objectif"] == 25 * 14 - 4
    assert r["recalcule"]["borne_sauves"] == 25  # abri plein : la borne est atteinte


def test_solution_vide_valide():
    """Ne rien faire est réalisable : tout le monde est non évacué."""
    sol = {"sauves": 0, "perdus": 37, "makespan_pas": 0, "mouvements": [], "arrivees": []}
    r = verifier(sol, instance("mini_03_piege"))
    assert r["valide"], r["erreurs"]
    assert r["avertissements"]  # population, makespan_min, K absents


def test_borne_sans_capacite():
    """mini_03 : (1,1) est piégée ; sans limite d'abri, 31 personnes peuvent s'en sortir."""
    inst = instance("mini_03_piege")
    inst.cap_abri = [1000]
    assert inst.borne_sauves() == 31


def test_mouvements_dupliques_additionnes():
    """Deux paquets de B sur le même arc au même pas : la capacité porte sur la somme."""
    def deux_paquets(s):  # 10 personnes de (2,2) au pas 0 -> deux paquets de 5
        s["mouvements"][4] = [0, [2, 2], [2, 3], 5]
        s["mouvements"].append([0, [2, 2], [2, 3], 5])
    r = casse(deux_paquets)
    assert r["valide"], r["erreurs"]
    r = casse(lambda s: s["mouvements"].append([0, [2, 2], [2, 3], 1]))
    assert a_erreur(r, "capacité d'arc")


@pytest.mark.parametrize("modif, prefixe", [
    # passage dans le feu : (1,1) brûle à 0 min
    (lambda s: s["mouvements"].append([0, [1, 1], [1, 2], 1]), "feu"),
    # arrivée en (1,3) au pas 4 (t = 21 > 20 - 2)
    (lambda s: s["mouvements"].append([3, [1, 2], [1, 3], 1]), "feu"),
    # téléportation
    (lambda s: s["mouvements"].__setitem__(0, [0, [2, 4], [1, 5], 4]), "adjacence"),
    # hors grille
    (lambda s: s["mouvements"].append([0, [2, 5], [2, 6], 1]), "grille"),
    # pas hors horizon
    (lambda s: s["mouvements"].append([13, [2, 4], [2, 5], 1]), "temps"),
    # capacité d'arc : 11 > 10
    (lambda s: s["mouvements"].__setitem__(1, [0, [1, 3], [1, 4], 11]), "capacité d'arc"),
    # capacité d'abri : 26 > 25
    (lambda s: s["arrivees"].__setitem__(2, [4, 1, 2]), "capacité d'abri"),
    # abri inexistant
    (lambda s: s["arrivees"].append([5, 2, 1]), "abri"),
    # conservation : 2 personnes entrent dans l'abri au pas 4, une seule est là
    (lambda s: s["arrivees"].__setitem__(2, [4, 1, 2]), "conservation"),
    # conservation : 16 personnes partent de (2,2) qui n'en a que 15
    (lambda s: s["mouvements"].extend([[1, [2, 2], [2, 1], 5]]), "conservation"),
    # entrée dans l'abri d'une personne qui n'y est pas encore (arrive au pas 3)
    (lambda s: s["arrivees"].__setitem__(1, [2, 1, 20]), "conservation"),
    # objectif mal annoncé
    (lambda s: s.__setitem__("sauves", 26), "objectif"),
    (lambda s: s.__setitem__("perdus", 11), "objectif"),
    (lambda s: s.__setitem__("makespan_pas", 3), "objectif"),
    (lambda s: s.__setitem__("makespan_min", 17), "objectif"),
    (lambda s: s.__setitem__("K", 12), "objectif"),
    # quantités négatives ou nulles
    (lambda s: s["mouvements"].append([0, [2, 2], [2, 1], -3]), "format"),
    (lambda s: s.pop("arrivees"), "format"),
])
def test_defaut_detecte(modif, prefixe):
    r = casse(modif)
    assert not r["valide"]
    assert a_erreur(r, prefixe), r["erreurs"]


def test_abri_brule():
    """mini_03 : l'abri (2,5) brûle à 50 min ; y entrer au pas 12 (t = 53) est interdit."""
    sol = copy.deepcopy(SOL_MINI03)
    sol["arrivees"][2] = [12, 1, 1]
    sol["makespan_pas"], sol["makespan_min"] = 12, 53
    r = verifier(sol, instance("mini_03_piege"))
    assert a_erreur(r, "feu"), r["erreurs"]


def test_paquets_B():
    sol = copy.deepcopy(SOL_MINI03)
    sol["paquets"] = [[[1, 1], 6, 0, 0], [[1, 3], 10, 1, 0], [[1, 3], 2, 0, 0],
                      [[2, 2], 10, 2, 0], [[2, 2], 5, 2, 1], [[2, 4], 4, 3, 0]]
    assert verifier(sol, instance("mini_03_piege"))["valide"]
    sol["paquets"].pop()
    assert a_erreur(verifier(sol, instance("mini_03_piege")), "paquets")


def test_ligne_de_commande(tmp_path, capsys):
    inst = os.path.join(MINI, "mini_03_piege.dzn")
    par = os.path.join(MINI, "mini_03_piege.params.dzn")
    f = tmp_path / "sol.jsonl"
    mauvaise = dict(SOL_MINI03, sauves=0)
    f.write_text(json.dumps(mauvaise) + "\n" + json.dumps(SOL_MINI03) + "\n")
    assert main([inst, par, str(f)]) == 0      # dernière ligne = solution valide
    assert "VALIDE" in capsys.readouterr().out
    f.write_text(json.dumps(mauvaise))
    assert main([inst, par, str(f), "--json"]) == 1
    f.write_text(json.dumps({"statut": "INCONNU"}))
    assert main([inst, par, str(f)]) == 2
