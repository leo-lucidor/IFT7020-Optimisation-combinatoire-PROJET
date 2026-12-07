#!/usr/bin/env python3
"""Lance la formulation A ou B sur une instance et affiche le résultat en JSON.

Usage :
    python scripts/resoudre.py A data/mini/mini_01_libre.dzn data/mini/mini_01_libre.params.dzn
    python scripts/resoudre.py B <instance>.dzn data/params_defaut.dzn --solveur cp-sat --temps 300 -k 5
    python scripts/resoudre.py A1 <instance>.dzn <params>.dzn       # version 1 (phase 1)
    python scripts/resoudre.py A <instance>.dzn <params>.dzn -D recherche=0 -D redondante=false

Le JSON contient la sortie du modèle (sauves, perdus, makespan_pas, makespan_min,
mouvements [pas, [l,c] départ, [l,c] arrivée, nb], arrivees [pas, abri, nb]) et :
statut (OPTIMAL, SATISFAIT, INCONNU, INSATISFAISABLE), solveur, temps_s, et les
statistiques de MiniZinc quand elles existent : nb_variables, nb_contraintes,
temps_compilation_s, borne_objectif, noeuds, echecs, temps_premiere_sol_s,
temps_derniere_sol_s.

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
    # Versions de la phase 1, gardées pour mesurer l'effet des améliorations (étape 13)
    "A1": os.path.join(RACINE, "models", "formulation_A", "flot_etendu_v1.mzn"),
    "B1": os.path.join(RACINE, "models", "formulation_B", "affectation_v1.mzn"),
}
STATS = {"flatIntVars": "nb_variables", "flatIntConstraints": "nb_contraintes",
         "flatBoolVars": "nb_variables_bool", "flatTime": "temps_compilation_s",
         "objectiveBound": "borne_objectif", "nodes": "noeuds", "failures": "echecs"}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chemins_B  # noqa: E402


def resoudre(modele, instance, parametres, solveur="chuffed", temps=60, k_chemins=5,
             taille_paquet=None, options=(), libre=None, fils=1, graine=None):
    """Renvoie un dict (sortie JSON du modèle + statut, solveur, temps_s, statistiques).

    modele  : A, B (version 2) ou A1, B1 (version 1, phase 1).
    options : affectations passées par -D, ex. ["redondante=false", "recherche=0"].
    libre   : recherche libre (-f). Par défaut : oui pour CP-SAT, non pour Chuffed.
    fils    : nombre de fils du solveur (-p), 1 par défaut pour des mesures comparables.
    graine  : graine aléatoire du solveur (-r), None = celle par défaut.

    Le temps limite couvre compilation + résolution (--time-limit de MiniZinc).
    """
    fichiers = [MODELES[modele], instance, parametres]
    tmp = None
    pretraitement = 0.0
    if modele.startswith("B"):
        t0 = time.perf_counter()
        d = chemins_B.lire_dzn(instance, parametres)
        b = chemins_B.construire(d, k_chemins, taille_paquet)
        tmp = tempfile.NamedTemporaryFile("w", suffix=".dzn", delete=False)
        tmp.close()
        chemins_B.ecrire(tmp.name, b, k_chemins, taille_paquet or d["arc_capacity"],
                         version=1 if modele == "B1" else 2)
        fichiers.append(tmp.name)
        pretraitement = time.perf_counter() - t0

    # -i : afficher chaque solution améliorante. Sans lui, CP-SAT n'affiche rien quand
    # le temps limite coupe la recherche (MiniZinc l'arrête avant la sortie finale).
    # -s / --compiler-statistics : statistiques (taille du modèle, borne, nœuds).
    # --output-time : instant de chaque solution (temps jusqu'à la première / dernière).
    cmd = ["minizinc", "--solver", solveur, "--time-limit", str(int(temps * 1000)), "-i",
           "-s", "--compiler-statistics", "--output-time"]
    if libre is None:
        libre = solveur == "cp-sat"
    if libre:
        cmd.append("-f")
    if fils and fils > 1:
        cmd += ["-p", str(fils)]
    if graine is not None:
        cmd += ["-r", str(graine)]
    for o in options:
        cmd += ["-D", o if o.endswith(";") else o + ";"]
    debut = time.perf_counter()
    # Garde-fou : certains solveurs (HiGHS pendant la compilation, par exemple) ne
    # respectent pas toujours --time-limit. On coupe 30 s après et on garde la sortie.
    proc = subprocess.Popen(cmd + fichiers, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    try:
        stdout, stderr = proc.communicate(timeout=temps + 30)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, stderr = proc.communicate()
        code = -9
        stderr = (stderr or "") + f"\ncoupé par resoudre.py après {temps + 30:g} s"
    finally:
        if tmp:
            os.unlink(tmp.name)
    duree = time.perf_counter() - debut

    sortie = stdout or ""
    lignes = sortie.splitlines()
    solutions = [l for l in lignes if l.startswith("{")]
    res = json.loads(solutions[-1]) if solutions else {"modele": modele}
    res["modele"] = modele
    instants = [float(l.split()[-2]) for l in lignes
                if l.startswith("% time elapsed:")]
    stats = {}
    for l in lignes:
        if l.startswith("%%%mzn-stat:") and "=" in l:
            cle, _, val = l[len("%%%mzn-stat:"):].strip().partition("=")
            if cle in STATS:
                try:
                    stats[STATS[cle]] = float(val) if "." in val or "e" in val else int(val)
                except ValueError:
                    pass
    res.update(stats)
    res["nb_solutions"] = len(solutions)
    if instants and solutions:
        # une ligne « time elapsed » suit chaque solution (et la ligne finale)
        res["temps_premiere_sol_s"] = instants[0]
        res["temps_derniere_sol_s"] = instants[min(len(solutions), len(instants)) - 1]
    if pretraitement:
        res["temps_pretraitement_s"] = round(pretraitement, 3)
    if "=====UNSATISFIABLE=====" in sortie:
        statut = "INSATISFAISABLE"
    elif "==========" in sortie:
        statut = "OPTIMAL"
    elif solutions:
        statut = "SATISFAIT"
    else:
        statut = "INCONNU"
    if code != 0 and not solutions:
        res["erreur"] = (stderr or "").strip()[-2000:]
    res.update({"statut": statut, "solveur": solveur, "temps_s": round(duree, 3),
                "instance": os.path.basename(instance)})
    if modele.startswith("B"):
        res["k_chemins"] = k_chemins
    if options:
        res["options"] = " ".join(options)
    return res


def resoudre_lexico(instance, parametres, solveur="cp-sat", temps=60, options=(), libre=None,
                    fils=1, graine=None):
    """Formulation A en deux phases (modèle « AL »).

    1. max sauvés seul (objectif=1) : c'est un problème de flot maximal dans le réseau
       étendu dans le temps (matrice totalement unimodulaire), bien plus facile que
       l'objectif agrégé ;
    2. recherche dichotomique du plus petit makespan T tel qu'on sauve encore S* personnes :
       chaque test est une recherche de solution réalisable (objectif=2) avec
       mk_max = T, qui réduit le réseau. La réalisabilité est monotone en T.

    Le temps limite est partagé entre les appels. Le résultat est OPTIMAL si la phase 1
    est prouvée et si chaque test de la phase 2 a abouti (solution ou insatisfiabilité).
    """
    debut = time.perf_counter()
    reste = lambda: temps - (time.perf_counter() - debut)  # noqa: E731
    base = list(options)
    r1 = resoudre("A", instance, parametres, solveur, temps, options=base + ["objectif=1"],
                  libre=libre, fils=fils, graine=graine)
    meilleur = dict(r1)
    if "sauves" not in r1:
        meilleur.update(modele="AL", temps_s=round(time.perf_counter() - debut, 3))
        return meilleur
    S = r1["sauves"]
    prouve = r1["statut"] == "OPTIMAL"
    t_derniere = r1.get("temps_derniere_sol_s", 0)
    lo, hi = 0, r1["makespan_pas"]
    appels = 1
    compilation = r1.get("temps_compilation_s", 0) or 0
    while lo < hi and reste() > 1:
        T = (lo + hi) // 2
        t_appel = time.perf_counter() - debut
        r = resoudre("A", instance, parametres, solveur, reste(),
                     options=base + ["objectif=2", f"mk_max={T}", f"sauves_min={S}"],
                     libre=libre, fils=fils, graine=graine)
        appels += 1
        compilation += r.get("temps_compilation_s", 0) or 0
        if "sauves" in r and r["sauves"] >= S:
            hi = r["makespan_pas"]
            meilleur = dict(r)
            t_derniere = t_appel + (r.get("temps_derniere_sol_s") or r["temps_s"])
        elif r["statut"] == "INSATISFAISABLE":
            lo = T + 1
        else:  # temps écoulé sans réponse : on ne peut plus rien prouver
            prouve = False
            break
    statut = "OPTIMAL" if prouve and lo >= hi else "SATISFAIT"
    meilleur.update(modele="AL", statut=statut, temps_s=round(time.perf_counter() - debut, 3),
                    instance=os.path.basename(instance), appels=appels,
                    temps_compilation_s=round(compilation, 3),
                    temps_premiere_sol_s=r1.get("temps_premiere_sol_s"),
                    temps_derniere_sol_s=round(t_derniere, 3),
                    nb_variables=r1.get("nb_variables"), nb_contraintes=r1.get("nb_contraintes"),
                    borne_objectif=None)
    meilleur.pop("options", None)
    if options:
        meilleur["options"] = " ".join(options)
    return meilleur


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modele", choices=sorted(MODELES) + ["AL"],
                   help="A, B (v2), A1, B1 (v1) ou AL (A en deux phases lexicographiques)")
    p.add_argument("instance")
    p.add_argument("parametres")
    p.add_argument("--solveur", default="chuffed", help="chuffed ou cp-sat (défaut chuffed)")
    p.add_argument("--temps", type=float, default=60, help="temps limite en secondes")
    p.add_argument("-k", "--k-chemins", type=int, default=5, help="formulation B seulement")
    p.add_argument("--taille-paquet", type=int, default=None, help="formulation B seulement")
    p.add_argument("-D", dest="options", action="append", default=[],
                   help="option du modèle, ex. -D recherche=0 (répétable)")
    p.add_argument("--libre", choices=["oui", "non"], default=None,
                   help="recherche libre (-f) ; défaut : oui pour CP-SAT, non pour Chuffed")
    p.add_argument("-p", "--fils", type=int, default=1, help="fils du solveur (défaut 1)")
    args = p.parse_args(argv)
    libre = None if args.libre is None else args.libre == "oui"
    if args.modele == "AL":
        res = resoudre_lexico(args.instance, args.parametres, args.solveur, args.temps,
                              args.options, libre, args.fils)
    else:
        res = resoudre(args.modele, args.instance, args.parametres, args.solveur, args.temps,
                       args.k_chemins, args.taille_paquet, args.options, libre, args.fils)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
