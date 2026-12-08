#!/usr/bin/env python3
"""Lancement en lot : instance × configuration de modèle × solveur, avec temps limite (L4, étape 16).

Chaque lancement est contrôlé par le vérificateur indépendant et ajouté à un CSV (une ligne
par lancement). Le script peut reprendre un lot interrompu : les lignes déjà présentes dans
le CSV (même instance, configuration, solveur, graine, temps limite) ne sont pas relancées.

Exemples :
    # instances déjà écrites (.dzn + .params.dzn à côté)
    python scripts/lancer_lot.py --instances "data/instances/*.dzn" \\
        --configs A,B --solveurs chuffed,cp-sat --temps 300 -j 4 --csv results/lot.csv

    # familles générées à la volée (k × vent × vitesse du feu)
    python scripts/lancer_lot.py --generer "k=9,6,4;vent=NW,W,S;vitesse=2,4" \\
        --configs A,B,A1,B1 --solveurs cp-sat --temps 120 -j 4 --csv results/phase2/taille.csv

    # ablation : options des modèles après « + »
    python scripts/lancer_lot.py --instances "..." \\
        --configs "A,A+redondante=false,A+recherche=0,B,B+redondante=false" --solveurs chuffed

Configurations :
    A, B      formulations version 2 (models/formulation_*/)
    A1, B1    versions de la phase 1, pour mesurer les améliorations de l'étape 13
    AL        formulation A résolue en deux phases lexicographiques (max sauvés, puis
              recherche dichotomique du makespan), voir resoudre.resoudre_lexico
    H         hybride : LNS sur B (25 % du temps, au plus 30 s), puis appels à A avec un
              horizon d'abri réduit à partir du makespan de B et de la borne des sauvés
              (resoudre.resoudre_hybride)
    LNS       recherche à grand voisinage OR-Tools sur la formulation B (scripts/lns_B.py) ;
              le solveur est ignoré (CP-SAT via l'API Python)
    X+opt=v   options passées par -D au modèle (ex. A+recherche=0+anti_echange=false)
    B:k=10    nombre de chemins candidats de B (défaut 5), ex. B:k=10+redondante=false

Colonnes du CSV : voir CHAMPS ci-dessous. La « borne » est la borne supérieure des sauvés
calculée par le vérificateur (capacités d'arcs ignorées) ; ecart_borne = (borne − sauvés)
/ borne. Les solutions brutes sont gardées dans results/raw/ (non versionné).
"""

import argparse
import csv
import glob
import itertools
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resoudre import RACINE, resoudre, resoudre_lexico  # noqa: E402
from verificateur import Instance, lire_dzn, verifier  # noqa: E402

CHAMPS = ["instance", "k", "rows", "cols", "N", "K", "pas_min", "population",
          "capacite_abris", "borne", "config", "modele", "options", "k_chemins", "solveur",
          "graine", "temps_limite", "statut", "sauves", "pct_evacues", "ecart_borne",
          "makespan_pas", "makespan_min", "objectif", "borne_objectif", "temps_s",
          "temps_pretraitement_s", "temps_compilation_s", "temps_premiere_sol_s",
          "temps_derniere_sol_s", "nb_variables", "nb_variables_bool", "nb_contraintes",
          "noeuds", "echecs", "nb_solutions", "controle", "erreur"]
CLE = ("instance", "config", "solveur", "graine", "temps_limite")


# ---------------------------------------------------------------------------
# Instances
# ---------------------------------------------------------------------------

def parametres_de(inst):
    par = inst[:-4] + ".params.dzn"
    if not os.path.exists(par):
        par = os.path.join(RACINE, "data", "params_defaut.dzn")
    return par


def instances_fichiers(motif):
    res = []
    for m in motif.split(","):
        res += [f for f in sorted(glob.glob(m)) if not f.endswith(".params.dzn")]
    return [(f, parametres_de(f)) for f in res]


def instances_generees(spec, dossier):
    """spec = "k=9,6;vent=NW,W;vitesse=2,4" -> fichiers générés dans `dossier`."""
    from generer_instance import generer
    axes = {"k": ["9"], "vent": [None], "vitesse": [None]}
    for morceau in spec.split(";"):
        if morceau.strip():
            nom, _, vals = morceau.partition("=")
            axes[nom.strip()] = [v.strip() for v in vals.split(",") if v.strip()]
    res = []
    for k, vent, vit in itertools.product(axes["k"], axes["vent"], axes["vitesse"]):
        res.append(generer(int(k), dossier, vent, int(vit) if vit else None))
    return res


def resolution_k(inst):
    with open(inst, encoding="utf-8") as f:
        m = re.search(r"\(k = (\d+)\)", f.readline())
    return int(m.group(1)) if m else ""


def decrire_instance(inst, par):
    I = Instance(lire_dzn(inst, par))
    return {"instance": os.path.basename(inst)[:-4], "k": resolution_k(inst),
            "rows": I.rows, "cols": I.cols, "N": I.rows * I.cols, "K": I.K, "pas_min": I.tau,
            "population": I.total, "capacite_abris": sum(I.cap_abri),
            "borne": I.borne_sauves()}


# ---------------------------------------------------------------------------
# Configurations
# ---------------------------------------------------------------------------

def lire_config(texte):
    """'B:k=10+redondante=false' -> ('B', 10, ['redondante=false'])."""
    tete, *opts = texte.split("+")
    modele, _, kk = tete.partition(":")
    k_chemins = int(kk.split("=")[1]) if kk else 5
    return modele.strip(), k_chemins, [o.strip() for o in opts if o.strip()]


def un_lancement(tache):
    """Exécuté dans un processus fils. Renvoie la ligne du CSV."""
    inst, par, desc, config, solveur, graine, temps, dossier_brut, fils = tache
    modele, k_chemins, opts = lire_config(config)
    ligne = dict(desc, config=config, modele=modele, options=" ".join(opts),
                 k_chemins=k_chemins if modele.startswith(("B", "LNS")) else "",
                 solveur=solveur if modele != "LNS" else "cp-sat (API)", graine=graine,
                 temps_limite=temps)
    try:
        if modele == "LNS":
            from lns_B import resoudre_lns
            res = resoudre_lns(inst, par, temps=temps, k_chemins=k_chemins, graine=graine,
                               options=opts)
        elif modele == "H":
            from resoudre import resoudre_hybride
            res = resoudre_hybride(inst, par, solveur, temps, options=opts, graine=graine,
                                   fils=fils)
        elif modele == "AL":
            res = resoudre_lexico(inst, par, solveur, temps, options=opts, graine=graine,
                                  fils=fils)
        else:
            res = resoudre(modele, inst, par, solveur, temps, k_chemins, options=list(opts),
                           graine=graine, fils=fils)
    except Exception as e:  # noqa: BLE001 — une erreur ne doit pas arrêter le lot
        res = {"statut": "ERREUR", "erreur": repr(e)[:300], "temps_s": ""}
    controle = "—"
    if "sauves" in res:
        r = verifier(res, Instance(lire_dzn(inst, par)))
        controle = "OK" if r["valide"] else "ÉCHEC: " + "; ".join(r["erreurs"][:3])
        b = desc["borne"]
        ligne.update(sauves=res["sauves"], makespan_pas=res["makespan_pas"],
                     makespan_min=res.get("makespan_min"),
                     pct_evacues=round(100 * res["sauves"] / desc["population"], 2)
                     if desc["population"] else "",
                     ecart_borne=round((b - res["sauves"]) / b, 4) if b else 0,
                     objectif=res["sauves"] * (desc["K"] + 1) - res["makespan_pas"])
        if dossier_brut:
            os.makedirs(dossier_brut, exist_ok=True)
            nom = f"{desc['instance']}__{config}__{solveur}__g{graine}__t{temps}.json"
            with open(os.path.join(dossier_brut, re.sub(r"[^\w.+=,-]", "_", nom)), "w") as f:
                json.dump(res, f)
    for c in ("statut", "borne_objectif", "temps_s", "temps_pretraitement_s",
              "temps_compilation_s", "temps_premiere_sol_s", "temps_derniere_sol_s",
              "nb_variables", "nb_variables_bool", "nb_contraintes", "noeuds", "echecs",
              "nb_solutions"):
        if c in res:
            ligne[c] = res[c]
    ligne["controle"] = controle
    ligne["erreur"] = (res.get("erreur") or "").replace("\n", " ")[:300]
    return ligne


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------

def deja_faits(csv_path):
    if not os.path.exists(csv_path):
        return set()
    with open(csv_path, newline="", encoding="utf-8") as f:
        return {tuple(str(l[c]) for c in CLE) for l in csv.DictReader(f)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--instances", help="motif(s) glob des .dzn, séparés par des virgules")
    src.add_argument("--generer", help='familles à générer, ex. "k=9,6;vent=NW,W;vitesse=2,4"')
    ap.add_argument("--dossier-instances", default=os.path.join(RACINE, "data", "instances"),
                    help="où écrire les instances générées")
    ap.add_argument("--configs", default="A,B")
    ap.add_argument("--solveurs", default="chuffed,cp-sat")
    ap.add_argument("--temps", type=float, default=300, help="temps limite par lancement (s)")
    ap.add_argument("--graines", default="0", help="graines du solveur, ex. 0,1,2")
    ap.add_argument("-j", "--processus", type=int, default=1,
                    help="lancements en parallèle (chacun sur un fil)")
    ap.add_argument("--csv", required=True)
    ap.add_argument("--brut", default=os.path.join(RACINE, "results", "raw"),
                    help="dossier des solutions JSON ('' pour ne pas les garder)")
    ap.add_argument("--fils", type=int, default=1,
                    help="fils par lancement pour les modèles MiniZinc (défaut 1 ; la LNS reste à 1). "
                         "Le CSV ne garde pas cette valeur : utiliser un fichier à part")
    ap.add_argument("--refaire", action="store_true", help="ignorer les lignes déjà présentes")
    a = ap.parse_args(argv)

    if a.instances:
        paires = instances_fichiers(a.instances)
    else:
        paires = instances_generees(a.generer, a.dossier_instances)
    if not paires:
        sys.exit("aucune instance")
    descriptions = {inst: decrire_instance(inst, par) for inst, par in paires}

    faits = set() if a.refaire else deja_faits(a.csv)
    taches = []
    for (inst, par), config, solveur, graine in itertools.product(
            paires, a.configs.split(","), a.solveurs.split(","), a.graines.split(",")):
        if config.startswith("LNS") and solveur != a.solveurs.split(",")[0]:
            continue  # LNS n'utilise pas le solveur MiniZinc : une seule fois
        desc = descriptions[inst]
        sol = solveur if not config.startswith("LNS") else "cp-sat (API)"
        cle = (desc["instance"], config, sol, str(graine), str(a.temps))
        if cle in faits:
            continue
        taches.append((inst, par, desc, config, solveur, int(graine), a.temps, a.brut, a.fils))

    print(f"{len(taches)} lancements ({len(paires)} instances), {a.processus} en parallèle, "
          f"{a.temps:g} s chacun -> {a.csv}", file=sys.stderr, flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(a.csv)), exist_ok=True)
    nouveau = a.refaire or not os.path.exists(a.csv)
    with open(a.csv, "w" if nouveau else "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS, extrasaction="ignore")
        if nouveau:
            w.writeheader()
        debut = time.time()
        with ProcessPoolExecutor(max_workers=a.processus) as ex:
            futurs = [ex.submit(un_lancement, t) for t in taches]
            for i, fut in enumerate(as_completed(futurs), start=1):
                l = fut.result()
                w.writerow(l)
                f.flush()
                print(f"[{i}/{len(taches)} {time.time() - debut:6.0f}s] {l['instance']:22s} "
                      f"{l['config']:24s} {l['solveur']:8s} {l.get('statut', ''):10s} "
                      f"sauvés={l.get('sauves', '')}/{l['borne']} mk={l.get('makespan_pas', '')} "
                      f"t={l.get('temps_s', '')} {l['controle']}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
