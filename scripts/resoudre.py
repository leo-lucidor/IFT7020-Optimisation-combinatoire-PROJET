#!/usr/bin/env python3
"""Lance la formulation A ou B sur une instance et affiche le résultat en JSON.

Usage :
    python scripts/resoudre.py A data/mini/mini_01_libre.dzn data/mini/mini_01_libre.params.dzn
    python scripts/resoudre.py B <instance>.dzn data/params_defaut.dzn --solveur cp-sat --temps 300 -k 5

Le JSON contient la sortie du modèle (sauves, perdus, makespan_pas, makespan_min,
mouvements [pas, [l,c] départ, [l,c] arrivée, nb], arrivees [pas, abri, nb]) et :
statut (OPTIMAL, SATISFAIT, INCONNU, INSATISFAISABLE), solveur, temps_s.

Choix du lancement :
- CP-SAT est lancé en recherche libre (-f) : il ignore alors nos annotations, ce qui
  est nettement meilleur (6×6 d'exemple : optimum en 1 s contre rien en 60 s) ;
- Chuffed suit les annotations de recherche des modèles.
Ce module sert aussi aux tests (scripts/test_modeles.py) et pourra servir au
lancement en lot (L4).
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELES = {
    "A": os.path.join(RACINE, "models", "formulation_A", "flot_etendu.mzn"),
    "B": os.path.join(RACINE, "models", "formulation_B", "affectation.mzn"),
}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chemins_B  # noqa: E402


def resoudre(modele, instance, parametres, solveur="chuffed", temps=60, k_chemins=5,
             taille_paquet=None):
    """Renvoie un dict (sortie JSON du modèle + statut, solveur, temps_s)."""
    fichiers = [MODELES[modele], instance, parametres]
    tmp = None
    if modele == "B":
        d = chemins_B.lire_dzn(instance, parametres)
        b = chemins_B.construire(d, k_chemins, taille_paquet)
        tmp = tempfile.NamedTemporaryFile("w", suffix=".dzn", delete=False)
        tmp.close()
        chemins_B.ecrire(tmp.name, b, k_chemins, taille_paquet or d["arc_capacity"])
        fichiers.append(tmp.name)

    # -i : afficher chaque solution améliorante. Sans lui, CP-SAT n'affiche rien quand
    # le temps limite coupe la recherche (MiniZinc l'arrête avant la sortie finale).
    cmd = ["minizinc", "--solver", solveur, "--time-limit", str(int(temps * 1000)), "-i"]
    if solveur == "cp-sat":
        cmd.append("-f")
    debut = time.perf_counter()
    try:
        proc = subprocess.run(cmd + fichiers, capture_output=True, text=True,
                              timeout=temps + 60)
    finally:
        if tmp:
            os.unlink(tmp.name)
    duree = time.perf_counter() - debut

    sortie = proc.stdout
    solutions = [l for l in sortie.splitlines() if l.startswith("{")]
    res = json.loads(solutions[-1]) if solutions else {"modele": modele}
    if "=====UNSATISFIABLE=====" in sortie:
        statut = "INSATISFAISABLE"
    elif "==========" in sortie:
        statut = "OPTIMAL"
    elif solutions:
        statut = "SATISFAIT"
    else:
        statut = "INCONNU"
    if proc.returncode != 0 and not solutions:
        res["erreur"] = proc.stderr.strip()[-2000:]
    res.update({"statut": statut, "solveur": solveur, "temps_s": round(duree, 3),
                "instance": os.path.basename(instance)})
    if modele == "B":
        res["k_chemins"] = k_chemins
    return res


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modele", choices=["A", "B"])
    p.add_argument("instance")
    p.add_argument("parametres")
    p.add_argument("--solveur", default="chuffed", help="chuffed ou cp-sat (défaut chuffed)")
    p.add_argument("--temps", type=float, default=60, help="temps limite en secondes")
    p.add_argument("-k", "--k-chemins", type=int, default=5, help="formulation B seulement")
    p.add_argument("--taille-paquet", type=int, default=None, help="formulation B seulement")
    args = p.parse_args(argv)
    res = resoudre(args.modele, args.instance, args.parametres, args.solveur, args.temps,
                   args.k_chemins, args.taille_paquet)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
