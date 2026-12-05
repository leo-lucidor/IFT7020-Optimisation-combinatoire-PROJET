#!/usr/bin/env python3
"""Test de bout en bout de la phase 1 : générateur (L1) -> modèles A et B -> contrôle.

    python scripts/test_bout_en_bout.py models/wildFireGrid.mzn --temps 30
    python scripts/test_bout_en_bout.py wildFireGrid_corrige.mzn --scenario scenario_defaut.dzn

Étapes, pour chaque scénario (vent x vitesse) :
1. lance le générateur de Samuel (models/wildFireGrid.mzn ou sa version corrigée) et garde
   le dernier bloc de solution ;
2. vérifie que le .dzn produit contient tous les champs du format commun
   (models/data.dzn) et signale ceux qui manquent ;
3. complète les champs manquants avec des valeurs de test (--alert-delay, --pas) et écrit
   un fichier de paramètres (marge, capacité d'arc) ;
4. résout avec A et B, Chuffed et CP-SAT, via scripts/resoudre.py ;
5. rejoue chaque solution avec le contrôle minimal de test_modeles.rejouer (en attendant
   le vérificateur indépendant de l'étape 11) ;
6. écrit un CSV dans results/phase1/.

Le générateur n'est pas modifié. Il donne des valeurs par défaut à `wind` et `speed_idx`
alors que son en-tête dit de les passer par -D (ce qui provoque « multiple assignment ») :
le script en fait une copie temporaire sans ces deux valeurs par défaut.
"""

import argparse
import csv
import math
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chemins_B import lire_dzn  # noqa: E402
from resoudre import RACINE, resoudre  # noqa: E402
from test_modeles import rejouer  # noqa: E402

CHAMPS_FORMAT = ["rows", "cols", "population", "n_shelters", "shelter_row", "shelter_col",
                 "shelter_capacity", "fire_arrival", "alert_delay", "travel_time_step",
                 "horizon"]


def generer(mzn, vent, vitesse, scenario=None, solveur="chuffed"):
    """Lance le générateur et renvoie le texte .dzn du dernier bloc de solution.

    Si le modèle donne une valeur par défaut à `wind` ou `speed_idx` (version d'origine
    de Samuel), on la retire dans une copie temporaire pour pouvoir passer -D sans
    « multiple assignment ». La version corrigée n'en a pas besoin.
    """
    with open(mzn, encoding="utf-8") as f:
        src = f.read()
    patch = re.sub(r"^WIND: wind = \w+;", "WIND: wind;", src, flags=re.M)
    patch = re.sub(r"^int: speed_idx = \d+;", "int: speed_idx;", patch, flags=re.M)
    tmp = None
    if patch != src:
        with tempfile.NamedTemporaryFile("w", suffix=".mzn", delete=False) as t:
            t.write(patch)
        tmp = mzn = t.name
    cmd = ["minizinc", "--solver", solveur, mzn]
    if scenario:
        cmd.append(scenario)
    cmd += ["-D", f"wind={vent}; speed_idx={vitesse};"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    finally:
        if tmp:
            os.unlink(tmp)
    if p.returncode != 0:
        raise RuntimeError(p.stderr)
    blocs = [b for b in p.stdout.split("----------") if "rows" in b]
    return blocs[-1].strip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("generateur")
    ap.add_argument("--scenario", default=None,
                    help=".dzn de scénario pour le générateur corrigé (N, T, alert_delay...)")
    ap.add_argument("--vents", default="NW,W,S")
    ap.add_argument("--vitesses", default="1,2,3,4")
    ap.add_argument("--alert-delay", type=int, default=60, help="minutes (valeur de test)")
    ap.add_argument("--pas", type=int, default=30, help="travel_time_step en minutes (test)")
    ap.add_argument("--marge", type=int, default=4)
    ap.add_argument("--paquets-cible", type=int, default=40,
                    help="capacité d'arc = population totale / cette valeur (arrondie)")
    ap.add_argument("--temps", type=float, default=30)
    ap.add_argument("--solveurs", default="chuffed,cp-sat")
    ap.add_argument("--sortie", default=os.path.join(RACINE, "results", "phase1"))
    a = ap.parse_args(argv)

    dossier_inst = os.path.join(a.sortie, "instances")
    os.makedirs(dossier_inst, exist_ok=True)
    lignes = []
    for vent in a.vents.split(","):
        for vit in a.vitesses.split(","):
            nom = f"zhou_{vent}_v{vit}"
            brut = generer(a.generateur, vent, vit, a.scenario)
            champs = set(re.findall(r"^(\w+)\s*=", re.sub(r"%[^\n]*", "", brut), flags=re.M))
            manquants = [c for c in CHAMPS_FORMAT if c not in champs]
            ajout = ""
            if "alert_delay" in manquants:
                ajout += f"alert_delay = {a.alert_delay};   % AJOUTÉ par le test\n"
            if "travel_time_step" in manquants:
                ajout += f"travel_time_step = {a.pas};   % AJOUTÉ par le test\n"
            inst = os.path.join(dossier_inst, nom + ".dzn")
            with open(inst, "w", encoding="utf-8") as f:
                f.write(brut + ajout)
            d = lire_dzn(inst)
            total = sum(map(sum, d["population"]))
            cap_arc = max(1, math.ceil(total / a.paquets_cible))
            par = os.path.join(dossier_inst, nom + ".params.dzn")
            with open(par, "w", encoding="utf-8") as f:
                f.write(f"safety_margin = {a.marge};\narc_capacity = {cap_arc};\n")
            menaces = sum(d["population"][r][c] for r in range(d["rows"])
                          for c in range(d["cols"]) if d["fire_arrival"][r][c] <= d["horizon"])
            print(f"\n{nom}: population {total}, menacée {menaces}, abris "
                  f"{sum(d['shelter_capacity'])}, champs manquants {manquants or 'aucun'}",
                  flush=True)
            for modele in "AB":
                for solveur in a.solveurs.split(","):
                    res = resoudre(modele, inst, par, solveur, a.temps)
                    controle = "—"
                    if "sauves" in res:
                        try:
                            rejouer(res, inst, par)
                            controle = "OK"
                        except AssertionError as e:
                            controle = f"ÉCHEC: {e}"
                    ligne = {"instance": nom, "modele": modele, "solveur": solveur,
                             "statut": res["statut"], "sauves": res.get("sauves"),
                             "population": total, "menaces": menaces,
                             "capacite_abris": sum(d["shelter_capacity"]),
                             "makespan_pas": res.get("makespan_pas"),
                             "temps_s": res["temps_s"], "controle": controle,
                             "champs_ajoutes": " ".join(manquants),
                             "erreur": res.get("erreur", "")[:200]}
                    lignes.append(ligne)
                    print(f"  {modele} {solveur:8s} {res['statut']:10s} sauvés={res.get('sauves')} "
                          f"mk={res.get('makespan_pas')} t={res['temps_s']}s contrôle={controle}",
                          flush=True)
    csv_out = os.path.join(a.sortie, "bout_en_bout.csv")
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)
    print(f"\nCSV : {csv_out}")


if __name__ == "__main__":
    main()
