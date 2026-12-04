"""Tests de feu_abris.py — lancer avec :  pytest scripts/test_feu_abris.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from feu_abris import (temps_arrivee_feu, dernier_depart, placer_abris,
                       bilan, lire_dzn, ecrire_dzn)

DATA = os.path.join(os.path.dirname(__file__), "test_data", "data_exemple.dzn")


def test_retrouve_la_matrice_de_samuel():
    """Sans vent, 4-voisinage, 10 min/cellule, ignition (2,2) -> 10 x Manhattan."""
    d = lire_dzn(DATA)
    feu = temps_arrivee_feu(6, 6, [(2, 2)], temps_base=10, horizon=80)
    assert feu == d["fire_arrival"]


def test_vent_ouest_pousse_le_feu_vers_l_est():
    feu = temps_arrivee_feu(5, 9, [(3, 5)], 10, vent="O", force_vent=0.5)
    # 2 cellules à l'est arrivent plus tôt que 2 cellules à l'ouest
    assert feu[2][6] < feu[2][2]
    # sans vent : symétrique
    feu0 = temps_arrivee_feu(5, 9, [(3, 5)], 10)
    assert feu0[2][6] == feu0[2][2]


def test_cellule_incombustible_fait_obstacle():
    comb = [[1] * 5 for _ in range(3)]
    for l in range(3):
        comb[l][2] = 0  # une colonne de lac au milieu
    feu = temps_arrivee_feu(3, 5, [(2, 1)], 10, combustible=comb, horizon=100)
    assert feu[1][4] == 101  # le feu ne passe jamais de l'autre côté


def test_dernier_depart_simple():
    """Couloir 1 x 4 : feu à gauche, abri à droite, 4 min par pas."""
    feu = [[0, 10, 20, 99]]
    D = dernier_depart(1, 4, feu, abri=(1, 4), pas_trajet=4, marge=0, horizon=80)
    # abri : 80 ; cellule 3 : min(80-4, 20) = 20 ; cellule 2 : min(16, 10) = 10
    assert D[0][3] == 80 and D[0][2] == 20 and D[0][1] == 10
    # cellule d'ignition : D = 0 < alert_delay (5) -> piégée
    assert D[0][0] == 0 and D[0][0] < 5


def test_placement_sur_l_instance_exemple():
    d = lire_dzn(DATA)
    abris, caps, _ = placer_abris(6, 6, d["population"], d["fire_arrival"], 3,
                                  d["alert_delay"], d["travel_time_step"],
                                  marge=0, horizon=80, interdites={(2, 2)})
    assert len(abris) == 3 and len(caps) == 3
    for (l, c) in abris:
        assert (l, c) != (2, 2)
    b = bilan(6, 6, d["population"], d["fire_arrival"], abris, caps,
              d["alert_delay"], d["travel_time_step"], 0, 80)
    assert b["population_pouvant_atteindre_un_abri"] <= b["population_totale"]


def test_aller_retour_dzn(tmp_path):
    d = lire_dzn(DATA)
    chemin = tmp_path / "copie.dzn"
    ecrire_dzn(chemin, d, "test", "test")
    assert lire_dzn(chemin) == d
