"""Tests de la visualisation (étape 15) et de l'analyse des lots, sans MiniZinc.

    pytest scripts/test_visualiser.py -v

La solution de mini_03 est écrite à la main (celle de data/mini/SOLUTIONS.md).
"""

import csv
import os

from analyser_lot import main as analyser
from lancer_lot import CHAMPS
from resoudre import RACINE
from verificateur import Instance, lire_dzn, verifier
from visualiser import courbe_sauves, main as visualiser, rejouer

MINI = os.path.join(RACINE, "data", "mini")
INST = os.path.join(MINI, "mini_03_piege.dzn")
PAR = os.path.join(MINI, "mini_03_piege.params.dzn")

# mini_03 : 3 personnes de (2,4) entrent au pas 1 ; 10 de (1,3) et 12 autres arrivent au pas 4
SOLUTION = {
    "modele": "A", "solveur": "test", "sauves": 25, "perdus": 12, "population": 37,
    "makespan_pas": 4, "makespan_min": 21, "K": 13,
    "mouvements": [[0, [2, 4], [2, 5], 3], [0, [2, 2], [2, 3], 10], [0, [1, 3], [1, 4], 10],
                   [1, [2, 3], [2, 4], 10], [1, [1, 4], [1, 5], 10],
                   [2, [2, 4], [2, 5], 10], [2, [1, 5], [2, 5], 10],
                   [3, [2, 5], [2, 5], 0]],
    "arrivees": [[1, 1, 3], [3, 1, 20], [4, 1, 2]],
}


def solution_valide():
    sol = dict(SOLUTION)
    sol["mouvements"] = [m for m in sol["mouvements"] if m[3] > 0]
    # 2 personnes de plus : (2,2) -> (2,3) -> (2,4) -> (2,5), arrivée au pas 4
    sol["mouvements"] += [[1, [2, 2], [2, 3], 2], [2, [2, 3], [2, 4], 2], [3, [2, 4], [2, 5], 2]]
    return sol


def test_solution_de_test_valide():
    r = verifier(solution_valide(), Instance(lire_dzn(INST, PAR)))
    assert r["valide"], r["erreurs"]


def test_rejouer_conserve_la_population():
    inst = Instance(lire_dzn(INST, PAR))
    sol = solution_valide()
    occ, flux, entrees = rejouer(inst, sol)
    for k in range(inst.K + 1):
        a_l_abri = sum(nb for kk, _, nb in sol["arrivees"] if kk < k)
        assert sum(occ[k].values()) + a_l_abri == inst.total
    t, cumul = courbe_sauves(inst, sol)
    assert cumul[-1] == 25 and t[0] == inst.alerte


def test_figures(tmp_path):
    import json
    chemin = tmp_path / "sol.json"
    chemin.write_text(json.dumps(solution_valide()))
    visualiser([INST, PAR, str(chemin), str(chemin), "--noms", "a,b", "-o",
                str(tmp_path / "fig"), "--gif"])
    for suffixe in ("carte.png", "instantanes.png", "courbe.png", "anim.gif"):
        assert (tmp_path / f"fig_{suffixe}").stat().st_size > 1000


def test_analyser_lot(tmp_path):
    lignes = []
    for i, (cfg, statut, sauves, mk) in enumerate([("A", "OPTIMAL", 25, 4), ("B", "SATISFAIT", 25, 6),
                                                   ("A1", "INCONNU", None, None)]):
        l = {c: "" for c in CHAMPS}
        l.update(instance="mini_03_piege", rows=2, cols=5, N=10, K=13, borne=25, config=cfg,
                 solveur="chuffed", statut=statut, temps_limite=60, temps_compilation_s=0.1,
                 temps_derniere_sol_s=0.5, controle="OK" if sauves else "—")
        if sauves:
            l.update(sauves=sauves, makespan_pas=mk, objectif=sauves * 14 - mk)
        lignes.append(l)
    chemin = tmp_path / "lot.csv"
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS)
        w.writeheader()
        w.writerows(lignes)
    analyser([str(chemin)])
    md = (tmp_path / "lot_synthese.md").read_text(encoding="utf-8")
    assert "**25 / 4 (0 s)**" in md and "25 / 6" in md
    assert "| B / chuffed | 10 | — | — | 0.00% | +2.0 |" in md
    assert (tmp_path / "lot_qualite.png").exists() and (tmp_path / "lot_temps.png").exists()
