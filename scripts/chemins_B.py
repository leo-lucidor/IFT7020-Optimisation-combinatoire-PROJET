#!/usr/bin/env python3
"""Prétraitement de la formulation B (lot L3) : paquets de personnes et chemins candidats.

Lit une instance au format commun (models/data.dzn) et le fichier de paramètres
(safety_margin, arc_capacity), puis écrit un second .dzn avec :

- les **paquets** : la population de chaque cellule est découpée en paquets d'au plus
  `taille_paquet` personnes (par défaut arc_capacity) ;
- les **chemins candidats** : pour chaque cellule peuplée et chaque abri, les k plus
  courts chemins simples (4-voisinage) qui restent praticables pour au moins un
  départ. Pour chacun, on calcule le **dernier pas de départ possible** :
  un paquet parti au pas d est dans la i-ème cellule du chemin au pas d + i, et doit
  y être avant le feu, donc  d <= last_safe[v_i] - i  pour tout i, et  d + L <= K ;
- les **utilisations d'arcs** (chemin, arc, décalage) qui alimentent les contraintes
  cumulatives du modèle.

Usage :
    python scripts/chemins_B.py <instance>.dzn <parametres>.dzn -o <chemins>.dzn [-k 5]

puis :
    minizinc --solver chuffed models/formulation_B/affectation.mzn \
             <instance>.dzn <parametres>.dzn <chemins>.dzn

Conventions identiques à la formulation A (voir models/README.md).
"""

import argparse
import itertools
import re
import sys

import networkx as nx

# Même ordre que dans les modèles MiniZinc : nord, sud, ouest, est.
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


# ---------------------------------------------------------------------------
# Lecture .dzn (entiers, listes et matrices 2D seulement)
# ---------------------------------------------------------------------------

def lire_dzn(*chemins):
    """Fusionne un ou plusieurs .dzn en un dict {nom: int | list | list[list]}."""
    d = {}
    for chemin in chemins:
        with open(chemin, encoding="utf-8") as f:
            texte = re.sub(r"%[^\n]*", "", f.read())
        for nom, valeur in re.findall(r"(\w+)\s*=\s*(.*?);", texte, flags=re.S):
            valeur = valeur.strip()
            if valeur.startswith("[|"):
                lignes = valeur[2:].rstrip("]").rstrip().rstrip("|").split("|")
                d[nom] = [[int(x) for x in l.replace(",", " ").split()] for l in lignes if l.strip()]
            elif valeur.startswith("["):
                d[nom] = [int(x) for x in valeur[1:-1].replace(",", " ").split()]
            else:
                d[nom] = int(valeur)
    return d


# ---------------------------------------------------------------------------
# Calculs
# ---------------------------------------------------------------------------

def nb_pas(d):
    return (d["horizon"] - d["alert_delay"]) // d["travel_time_step"]


def dernier_pas_praticable(d, K):
    """last_safe[(l, c)] : dernier pas k tel que t_k <= fire - marge (-1 si aucun)."""
    res = {}
    for l in range(1, d["rows"] + 1):
        for c in range(1, d["cols"] + 1):
            reste = d["fire_arrival"][l - 1][c - 1] - d["safety_margin"] - d["alert_delay"]
            res[(l, c)] = -1 if reste < 0 else min(K, reste // d["travel_time_step"])
    return res


def arcs_ordonnes(rows, cols):
    """Arcs orientés dans le même ordre que `arc_from`/`arc_to` des modèles."""
    arcs = []
    for l in range(1, rows + 1):
        for c in range(1, cols + 1):
            for dl, dc in DIRECTIONS:
                if 1 <= l + dl <= rows and 1 <= c + dc <= cols:
                    arcs.append(((l, c), (l + dl, c + dc)))
    return arcs


def dernier_depart(chemin, last_safe, K):
    """Dernier pas de départ qui garde tout le chemin praticable (-1 si aucun)."""
    L = len(chemin) - 1
    return min([K - L] + [last_safe[v] - i for i, v in enumerate(chemin)])


def chemins_candidats(d, last_safe, K, k_chemins, max_essais=200):
    """{(origine, abri j): [(chemin, dernier_depart)]}, chemins par longueur croissante."""
    rows, cols = d["rows"], d["cols"]
    G = nx.Graph()
    praticables = [v for v, k in last_safe.items() if k >= 0]
    G.add_nodes_from(praticables)
    for (u, v) in arcs_ordonnes(rows, cols):
        if u in G and v in G:
            G.add_edge(u, v)

    abris = list(zip(d["shelter_row"], d["shelter_col"]))
    res = {}
    for l in range(1, rows + 1):
        for c in range(1, cols + 1):
            o = (l, c)
            if d["population"][l - 1][c - 1] <= 0 or o not in G:
                continue
            for j, a in enumerate(abris, start=1):
                if a not in G or not nx.has_path(G, o, a):
                    continue
                trouves = []
                for chemin in itertools.islice(nx.shortest_simple_paths(G, o, a), max_essais):
                    if len(chemin) - 1 > K:
                        break  # les suivants sont encore plus longs
                    dd = dernier_depart(chemin, last_safe, K)
                    if dd >= 0:
                        trouves.append((chemin, dd))
                        if len(trouves) >= k_chemins:
                            break
                if trouves:
                    res[(o, j)] = trouves
    return res


def paquets(d, taille):
    """Liste de (cellule, taille) : chaque population découpée en paquets <= taille."""
    res = []
    for l in range(1, d["rows"] + 1):
        for c in range(1, d["cols"] + 1):
            p = d["population"][l - 1][c - 1]
            while p > 0:
                q = min(taille, p)
                res.append(((l, c), q))
                p -= q
    return res


# ---------------------------------------------------------------------------
# Écriture
# ---------------------------------------------------------------------------

def liste(v):
    return "[" + ", ".join(str(x) for x in v) + "]"


def construire(d, k_chemins, taille_paquet=None):
    K = nb_pas(d)
    last_safe = dernier_pas_praticable(d, K)
    cid = lambda v: (v[0] - 1) * d["cols"] + v[1]
    arc_index = {a: i for i, a in enumerate(arcs_ordonnes(d["rows"], d["cols"]), start=1)}

    cands = chemins_candidats(d, last_safe, K, k_chemins)
    path_origin, path_shelter, path_len, path_latest = [], [], [], []
    use_path, use_arc, use_offset = [], [], []
    # Chemins regroupés par origine et triés par longueur : la stratégie de recherche de
    # Chuffed essaie les plus petits indices d'abord.
    tous = sorted(((o, len(chemin), j, chemin, dd)
                   for (o, j), lst in cands.items() for chemin, dd in lst),
                  key=lambda t: (t[0], t[1], t[2]))
    for o, _, j, chemin, dd in tous:
        p = len(path_origin) + 1
        path_origin.append(cid(o))
        path_shelter.append(j)
        path_len.append(len(chemin) - 1)
        path_latest.append(dd)
        for i in range(len(chemin) - 1):
            use_path.append(p)
            use_arc.append(arc_index[(chemin[i], chemin[i + 1])])
            use_offset.append(i)

    taille = taille_paquet or d["arc_capacity"]
    pq = paquets(d, taille)

    # Tâches de la v2 du modèle : (paquet g, utilisation u d'un chemin de sa cellule),
    # regroupées par arc pour que chaque cumulative lise une tranche contiguë.
    uses_par_origine = {}
    for u, p in enumerate(use_path, start=1):
        uses_par_origine.setdefault(path_origin[p - 1], []).append(u)
    taches = sorted(((use_arc[u - 1], g, u)
                     for g, (v, _) in enumerate(pq, start=1)
                     for u in uses_par_origine.get(cid(v), [])))
    n_arcs = len(arc_index)
    arc_first, arc_count = [1] * n_arcs, [0] * n_arcs
    for i, (a, _, _) in enumerate(taches, start=1):
        if arc_count[a - 1] == 0:
            arc_first[a - 1] = i
        arc_count[a - 1] += 1
    return {
        "K": K,
        "n_packets": len(pq),
        "packet_cell": [cid(v) for v, _ in pq],
        "packet_size": [q for _, q in pq],
        "n_paths": len(path_origin),
        "path_origin": path_origin,
        "path_shelter": path_shelter,
        "path_len": path_len,
        "path_latest": path_latest,
        "n_uses": len(use_path),
        "use_path": use_path,
        "use_arc": use_arc,
        "use_offset": use_offset,
        "n_tasks": len(taches),
        "task_packet": [g for _, g, _ in taches],
        "task_use": [u for _, _, u in taches],
        "arc_first": arc_first,
        "arc_count": arc_count,
    }


def ecrire(chemin_sortie, b, k_chemins, taille, version=2):
    """Écrit le .dzn des chemins. version=1 : champs de affectation_v1.mzn seulement
    (MiniZinc refuse les champs que le modèle ne déclare pas)."""
    champs = ["packet_cell", "packet_size", "path_origin", "path_shelter", "path_len",
              "path_latest", "use_path", "use_arc", "use_offset"]
    scalaires = ["n_packets", "n_paths", "n_uses"]
    if version >= 2:
        champs += ["task_packet", "task_use", "arc_first", "arc_count"]
        scalaires += ["n_tasks"]
    lignes = [
        "% Généré par scripts/chemins_B.py : ne pas modifier à la main.",
        f"% k = {k_chemins} chemins par (cellule, abri), paquets de {taille} personnes au plus.",
    ] + [f"{c} = {b[c]};" for c in scalaires] + [f"{c} = {liste(b[c])};" for c in champs]
    with open(chemin_sortie, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("instance")
    p.add_argument("parametres")
    p.add_argument("-o", "--sortie", required=True)
    p.add_argument("-k", "--k-chemins", type=int, default=5,
                   help="chemins candidats par (cellule, abri) (défaut 5)")
    p.add_argument("--taille-paquet", type=int, default=None,
                   help="taille max d'un paquet (défaut : arc_capacity)")
    p.add_argument("--version", type=int, default=2, choices=[1, 2],
                   help="version du modèle B visée (défaut 2)")
    args = p.parse_args(argv)

    d = lire_dzn(args.instance, args.parametres)
    b = construire(d, args.k_chemins, args.taille_paquet)
    taille = args.taille_paquet or d["arc_capacity"]
    ecrire(args.sortie, b, args.k_chemins, taille, args.version)
    print(f"{b['n_packets']} paquets, {b['n_paths']} chemins, {b['n_uses']} utilisations d'arcs "
          f"-> {args.sortie}", file=sys.stderr)


if __name__ == "__main__":
    main()
