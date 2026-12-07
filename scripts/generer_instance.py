#!/usr/bin/env python3
"""Génère une instance avec models/grid/model.mzn et son fichier de paramètres.

    python scripts/generer_instance.py -k 9 -o data/instances
    python scripts/generer_instance.py -k 3 --vent W --vitesse 2 -o data/instances

Écrit <nom>.dzn (format commun) et <nom>.params.dzn (safety_margin, arc_capacity),
avec <nom> = grille_<n>x<n>_<vent>_v<vitesse> (n = 72 / k).

- La résolution k (blocs par côté de cellule, diviseur de B = 72) est passée par -D.
- Le vent et la vitesse du feu sont dans scenario.dzn ; ils ne peuvent pas être passés
  par -D (« multiple assignment ») : on écrit une copie temporaire du scénario.
- arc_capacity (absente du format commun) vaut, à titre provisoire,
  ceil(population à évacuer / paquets_cible), comme en phase 1 : ça garde la formulation B
  à environ paquets_cible paquets.
"""

import argparse
import math
import os
import re
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATEUR = os.path.join(RACINE, "models", "grid", "model.mzn")
SCENARIO = os.path.join(RACINE, "models", "grid", "scenario.dzn")
MARGE = 4            # minutes, même valeur que data/params_defaut.dzn
PAQUETS_CIBLE = 40


def _valeur(texte, nom):
    m = re.search(rf"^\s*{nom}\s*=\s*(\w+)\s*;", texte, flags=re.M)
    return m.group(1) if m else None


def generer_dzn(k, vent=None, vitesse=None, scenario=SCENARIO, generateur=GENERATEUR,
                solveur="chuffed", timeout=600):
    """Lance le générateur et renvoie (texte .dzn, vent, vitesse) du dernier bloc."""
    with open(scenario, encoding="utf-8") as f:
        sc = f.read()
    if vent is not None:
        sc = re.sub(r"^(\s*wind\s*=\s*)\w+", rf"\g<1>{vent}", sc, flags=re.M)
    if vitesse is not None:
        sc = re.sub(r"^(\s*speed_idx\s*=\s*)\d+", rf"\g<1>{vitesse}", sc, flags=re.M)
    with tempfile.NamedTemporaryFile("w", suffix=".dzn", delete=False, encoding="utf-8") as t:
        t.write(sc)
    try:
        p = subprocess.run(["minizinc", "--solver", solveur, generateur, t.name,
                            "-D", f"k={k};"], capture_output=True, text=True, timeout=timeout)
    finally:
        os.unlink(t.name)
    if p.returncode != 0:
        raise RuntimeError(f"le générateur a échoué (k={k}) : {p.stderr.strip()[:500]}")
    blocs = [b for b in p.stdout.split("----------") if "rows" in b]
    if not blocs:
        raise RuntimeError(f"aucune solution du générateur (k={k}) : {p.stdout[-300:]}")
    texte = "\n".join(l for l in blocs[-1].splitlines() if not l.startswith("=====")).strip()
    return texte + "\n", _valeur(sc, "wind"), _valeur(sc, "speed_idx")


def population_totale(texte_dzn):
    m = re.search(r"^population\s*=\s*\[\|(.*?)\|\]", re.sub(r"%[^\n]*", "", texte_dzn),
                  flags=re.M | re.S)
    return sum(int(x) for x in re.findall(r"-?\d+", m.group(1))) if m else 0


def generer(k, dossier, vent=None, vitesse=None, marge=MARGE, paquets_cible=PAQUETS_CIBLE,
            scenario=SCENARIO, nom=None):
    """Écrit l'instance et ses paramètres dans `dossier`. Renvoie (inst, params)."""
    texte, vent, vitesse = generer_dzn(k, vent, vitesse, scenario)
    n = int(_valeur(texte, "rows"))
    nom = nom or f"grille_{n}x{n}_{vent}_v{vitesse}"
    os.makedirs(dossier, exist_ok=True)
    inst = os.path.join(dossier, nom + ".dzn")
    par = os.path.join(dossier, nom + ".params.dzn")
    with open(inst, "w", encoding="utf-8") as f:
        f.write(f"% Généré par scripts/generer_instance.py (k = {k})\n" + texte)
    cap = max(1, math.ceil(population_totale(texte) / paquets_cible))
    with open(par, "w", encoding="utf-8") as f:
        f.write(f"% Paramètres provisoires (scripts/generer_instance.py)\n"
                f"safety_margin = {marge};   % minutes\n"
                f"arc_capacity = {cap};   % = ceil(population / {paquets_cible})\n")
    return inst, par


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-k", type=int, required=True, help="blocs par côté de cellule (divise 72)")
    p.add_argument("--vent", default=None, help="NW W SW S SE E NE N (défaut : scénario)")
    p.add_argument("--vitesse", type=int, default=None, help="speed_idx 1..4 (défaut : scénario)")
    p.add_argument("--scenario", default=SCENARIO)
    p.add_argument("--marge", type=int, default=MARGE)
    p.add_argument("--paquets-cible", type=int, default=PAQUETS_CIBLE)
    p.add_argument("-o", "--dossier", default=os.path.join(RACINE, "data", "instances"))
    a = p.parse_args(argv)
    inst, par = generer(a.k, a.dossier, a.vent, a.vitesse, a.marge, a.paquets_cible, a.scenario)
    print(f"{inst}\n{par}", file=sys.stderr)


if __name__ == "__main__":
    main()
