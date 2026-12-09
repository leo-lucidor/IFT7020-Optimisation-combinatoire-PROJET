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


def resoudre_hybride(instance, parametres, solveur="highs", temps=60, options=(), libre=None,
                     fils=1, graine=None, part_lns=0.25, max_lns=30.0):
    """Méthode hybride « H » : la LNS sur B fournit un makespan qui borne les appels à A.

    AL commence par un flot maximal sur tout l'horizon (K pas), trop lent dès 18×18. Or le
    makespan optimal est en général bien plus petit que K. H procède ainsi :
    1. LNS sur la formulation B (scripts/lns_B.py) pendant min(max_lns, part_lns × temps) :
       plan réalisable rapide (S_B sauvés, makespan mk_B) ;
    2. U = borne supérieure des sauvés (vérificateur : capacités des abris et
       accessibilité, capacités d'arcs ignorées) ;
    3. si S_B < U : flot maximal de A avec un horizon d'abri réduit, mk_max = T pour
       T = mk_B, mk_B + 1, mk_B + 3, ... (galop) jusqu'à atteindre U ; S* = U est alors
       prouvé. Si l'on arrive à K sans atteindre U, S* = flot maximal sur tout l'horizon ;
    4. dichotomie sur le makespan : plus petit T tel que A (objectif=2, mk_max=T,
       sauves_min=S*) soit réalisable.
    Chaque appel avec un mk_max petit porte sur un réseau réduit, donc rapide.
    Options propres à H, passées comme les autres (« H+amorce=chuffed+lns_max=10 ») :
    amorce=chuffed remplace la LNS par B / Chuffed ; lns_max fixe le temps de l'amorce.
    On renvoie la meilleure solution au sens lexicographique (sauvés, puis makespan) parmi
    celles trouvées, B compris. OPTIMAL si S* est prouvé et si la dichotomie a été menée à
    terme (chaque test a abouti : solution ou insatisfiabilité).
    """
    from lns_B import resoudre_lns
    from verificateur import Instance, lire_dzn
    debut = time.perf_counter()
    reste = lambda: temps - (time.perf_counter() - debut)  # noqa: E731
    # Options propres à H (les autres vont à A) : amorce=lns|chuffed, lns_max=<s>
    amorce = "lns"
    base = []
    for o in options:
        cle, _, val = o.partition("=")
        if cle == "amorce":
            amorce = val
        elif cle == "lns_max":
            max_lns = float(val)
        else:
            base.append(o)
    I = Instance(lire_dzn(instance, parametres))
    U, K = I.borne_sauves(), I.K
    t_amorce = min(max_lns, part_lns * temps)
    if amorce == "chuffed":  # B avec Chuffed : bon plan en quelques secondes (phase 3)
        rb = resoudre("B", instance, parametres, "chuffed", t_amorce, graine=graine)
        rb["modele"] = "B"
    else:
        rb = resoudre_lns(instance, parametres, temps=t_amorce, graine=graine or 0)
    candidats = []
    if "sauves" in rb:
        candidats.append((rb["sauves"], -rb["makespan_pas"], time.perf_counter() - debut, rb))
    appels = 0
    termine = True     # tous les appels ont abouti (solution prouvée ou insatisfiabilité)
    S = hi = None
    lo = 0

    def appel(opts):
        nonlocal appels
        appels += 1
        r = resoudre("A", instance, parametres, solveur, max(reste(), 1), options=base + opts,
                     libre=libre, fils=fils, graine=graine)
        if "sauves" in r:
            candidats.append((r["sauves"], -r["makespan_pas"], time.perf_counter() - debut, r))
        return r

    # Étape 3 : S* (nombre maximal de sauvés)
    if "sauves" in rb and rb["sauves"] >= U:
        S, hi = U, rb["makespan_pas"]
    else:
        T, pas = (rb["makespan_pas"] if "sauves" in rb else 0), 1
        while reste() > 1:
            T = min(T, K)
            r = appel(["objectif=1", f"mk_max={T}"])
            if r["statut"] != "OPTIMAL":
                termine = False
                break
            if r["sauves"] >= U or T >= K:
                S, hi = r["sauves"], r["makespan_pas"]
                break
            lo, T, pas = T + 1, T + pas, pas * 2   # moins de U sauvés avec ce mk_max : T* > T

    # Étape 4 : plus petit makespan qui sauve S*
    if S is not None:
        while lo < hi and reste() > 1:
            T = (lo + hi) // 2
            r = appel(["objectif=2", f"mk_max={T}", f"sauves_min={S}"])
            if "sauves" in r and r["sauves"] >= S:
                hi = min(hi, r["makespan_pas"])
            elif r["statut"] == "INSATISFAISABLE":
                lo = T + 1
            else:
                termine = False
                break
    prouve = S is not None and termine and lo >= hi
    if not candidats:
        return {"modele": "H", "statut": "INCONNU", "temps_s": round(time.perf_counter() - debut, 3),
                "instance": os.path.basename(instance), "appels": appels}
    s, mk, t_sol, meilleur = max(candidats, key=lambda c: (c[0], c[1]))
    meilleur = dict(meilleur)
    origine = {"LNS": "B (LNS)", "B": "B (Chuffed)"}.get(meilleur.get("modele"), "A")
    meilleur.pop("historique", None)
    meilleur.pop("options", None)
    meilleur.update(modele="H", statut="OPTIMAL" if prouve else "SATISFAIT",
                    temps_s=round(time.perf_counter() - debut, 3),
                    instance=os.path.basename(instance), appels=appels,
                    temps_derniere_sol_s=round(t_sol, 3), origine=origine,
                    makespan_B=rb.get("makespan_pas"), sauves_B=rb.get("sauves"), borne=U,
                    borne_objectif=None)
    return meilleur


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modele", choices=sorted(MODELES) + ["AL", "H"],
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
    if args.modele == "H":
        res = resoudre_hybride(args.instance, args.parametres, args.solveur, args.temps,
                               args.options, libre, args.fils)
    elif args.modele == "AL":
        res = resoudre_lexico(args.instance, args.parametres, args.solveur, args.temps,
                              args.options, libre, args.fils)
    else:
        res = resoudre(args.modele, args.instance, args.parametres, args.solveur, args.temps,
                       args.k_chemins, args.taille_paquet, args.options, libre, args.fils)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
