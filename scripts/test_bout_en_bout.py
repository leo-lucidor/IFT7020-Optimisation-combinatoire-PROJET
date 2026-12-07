#!/usr/bin/env python3
"""Test de bout en bout : générateur (L1) -> modèles A et B -> vérificateur (L4).

    python scripts/test_bout_en_bout.py --k 9 --vents NW,W,S --temps 60
    python scripts/test_bout_en_bout.py --k 9,6,3 --vents NW --vitesses 2,4 --temps 300

Pour chaque (résolution k, vent, vitesse du feu) :
1. génère l'instance et ses paramètres avec scripts/generer_instance.py
   (models/grid/model.mzn + models/grid/scenario.dzn) ;
2. résout avec A et B, Chuffed et CP-SAT, via scripts/resoudre.py ;
3. contrôle chaque solution avec le vérificateur indépendant (scripts/verificateur.py),
   qui donne aussi la borne supérieure des sauvés ;
4. écrit un CSV dans results/bout_en_bout/ (ou --sortie).
"""

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generer_instance import MARGE, PAQUETS_CIBLE, SCENARIO, generer  # noqa: E402
from resoudre import RACINE, resoudre  # noqa: E402
from verificateur import Instance, lire_dzn, verifier  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--k", default="9", help="résolutions, ex. 9,6,3 (diviseurs de 72)")
    ap.add_argument("--vents", default="NW,W,S")
    ap.add_argument("--vitesses", default="", help="speed_idx, ex. 2,4 (défaut : scénario)")
    ap.add_argument("--scenario", default=SCENARIO)
    ap.add_argument("--marge", type=int, default=MARGE)
    ap.add_argument("--paquets-cible", type=int, default=PAQUETS_CIBLE,
                    help="arc_capacity = ceil(population / cette valeur)")
    ap.add_argument("--temps", type=float, default=60)
    ap.add_argument("--solveurs", default="chuffed,cp-sat")
    ap.add_argument("--sortie", default=os.path.join(RACINE, "results", "bout_en_bout"))
    a = ap.parse_args(argv)

    dossier_inst = os.path.join(a.sortie, "instances")
    vitesses = [int(v) for v in a.vitesses.split(",") if v] or [None]
    lignes = []
    for k in [int(x) for x in a.k.split(",")]:
        for vent in a.vents.split(","):
            for vit in vitesses:
                inst, par = generer(k, dossier_inst, vent, vit, a.marge, a.paquets_cible,
                                    a.scenario)
                nom = os.path.basename(inst)[:-4]
                instance = Instance(lire_dzn(inst, par))
                borne = instance.borne_sauves()
                print(f"\n{nom} (k = {k}) : population {instance.total}, abris "
                      f"{sum(instance.cap_abri)}, borne {borne}, K = {instance.K}, "
                      f"pas {instance.tau} min", flush=True)
                for modele in "AB":
                    for solveur in a.solveurs.split(","):
                        res = resoudre(modele, inst, par, solveur, a.temps)
                        controle = "—"
                        if "sauves" in res:
                            r = verifier(res, instance)
                            controle = "OK" if r["valide"] else "ÉCHEC: " + "; ".join(r["erreurs"][:3])
                        ligne = {"instance": nom, "k": k, "modele": modele, "solveur": solveur,
                                 "statut": res["statut"], "sauves": res.get("sauves"),
                                 "borne": borne, "population": instance.total,
                                 "capacite_abris": sum(instance.cap_abri), "K": instance.K,
                                 "makespan_pas": res.get("makespan_pas"),
                                 "temps_s": res["temps_s"], "controle": controle,
                                 "erreur": res.get("erreur", "")[:200]}
                        lignes.append(ligne)
                        print(f"  {modele} {solveur:8s} {res['statut']:10s} sauvés={res.get('sauves')} "
                              f"mk={res.get('makespan_pas')} t={res['temps_s']}s contrôle={controle}",
                              flush=True)
    os.makedirs(a.sortie, exist_ok=True)
    csv_out = os.path.join(a.sortie, "bout_en_bout.csv")
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    print(f"\nCSV : {csv_out}")


if __name__ == "__main__":
    main()
