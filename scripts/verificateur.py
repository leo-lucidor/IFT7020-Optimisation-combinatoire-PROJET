#!/usr/bin/env python3
"""Vérificateur indépendant des solutions (lot L4, étape 11 du plan).

Relit une instance (.dzn du format commun + fichier de paramètres) et une solution
(JSON produit par les formulations A ou B, via scripts/resoudre.py), puis contrôle :

1. **format** : champs présents, entiers, quantités strictement positives ;
2. **déplacements** : cellules dans la grille, voisines (4-voisinage), pas 0 <= k < K ;
3. **feu** : la cellule de départ est praticable au pas k, celle d'arrivée au pas k+1,
   et la cellule d'un abri l'est au pas où l'on y entre
   (praticable : alert_delay + k * travel_time_step <= fire_arrival - safety_margin) ;
4. **capacités** : au plus `arc_capacity` personnes par arc orienté et par pas
   (les mouvements identiques, par ex. deux paquets de B, sont additionnés) et au plus
   `shelter_capacity[j]` entrées dans l'abri j ;
5. **conservation** : en rejouant le plan pas à pas, on ne fait jamais partir ni entrer
   dans un abri plus de personnes qu'il n'y en a dans la cellule ;
6. **objectif** : sauves, perdus, population, makespan (pas et minutes), K, et la valeur
   agrégée sauves * (K + 1) - makespan sont recalculés et comparés à ceux annoncés.

Une personne qui ne bouge plus et que le feu rattrape est simplement « non évacuée »
(c'est le `drop` de A et le `route = 0` de B) : ce n'est pas une violation. Toute action
(partir, entrer dans un abri) faite depuis une cellule déjà brûlée en est une.

En plus, le vérificateur calcule une **borne supérieure** du nombre de sauvés
(capacités d'arcs ignorées) : min(capacité totale des abris, population des cellules
d'où un abri est atteignable à temps). Une solution qui la dépasse signale un bogue.

Le module ne dépend ni des modèles MiniZinc ni des autres scripts (il a son propre
lecteur .dzn) : c'est ce qui le rend indépendant.

Usage :
    python scripts/verificateur.py <instance>.dzn <parametres>.dzn <solution>.json
    python scripts/resoudre.py A inst.dzn par.dzn | python scripts/verificateur.py inst.dzn par.dzn -

La solution peut être un fichier JSON ou JSON Lines (la dernière ligne est prise, comme
la dernière solution améliorante). Code de sortie : 0 si valide, 1 sinon, 2 si aucune
solution à vérifier. --json affiche le rapport en JSON.
"""

import argparse
import json
import re
import sys
from collections import defaultdict, deque

CHAMPS_INSTANCE = ["rows", "cols", "population", "n_shelters", "shelter_row", "shelter_col",
                   "shelter_capacity", "fire_arrival", "alert_delay", "travel_time_step",
                   "horizon", "safety_margin", "arc_capacity"]
MAX_ERREURS_AFFICHEES = 20


# ---------------------------------------------------------------------------
# Lecture des données
# ---------------------------------------------------------------------------

def _entier(x):
    return int(x.strip())


def lire_dzn(*chemins):
    """Fusionne des .dzn en un dict {nom: int | list[int] | list[list[int]]}.

    Gère les entiers, les listes [a, b, ...] et les matrices [| a, b | c, d |].
    """
    d = {}
    for chemin in chemins:
        with open(chemin, encoding="utf-8") as f:
            texte = re.sub(r"%[^\n]*", "", f.read())
        for nom, valeur in re.findall(r"(\w+)\s*=\s*(.*?);", texte, flags=re.S):
            v = valeur.strip()
            if v.startswith("[|"):
                corps = v[2:].rstrip()
                corps = corps[:-1].rstrip() if corps.endswith("]") else corps
                corps = corps[:-1] if corps.endswith("|") else corps
                d[nom] = [[_entier(x) for x in ligne.split(",") if x.strip()]
                          for ligne in corps.split("|") if ligne.strip()]
            elif v.startswith("["):
                d[nom] = [_entier(x) for x in v[1:-1].split(",") if x.strip()]
            else:
                d[nom] = _entier(v)
    return d


def lire_solution(chemin):
    """Lit un JSON ou la dernière ligne JSON d'un fichier JSON Lines ('-' = stdin)."""
    texte = sys.stdin.read() if chemin == "-" else open(chemin, encoding="utf-8").read()
    texte = texte.strip()
    try:
        return json.loads(texte)
    except json.JSONDecodeError:
        lignes = [l for l in texte.splitlines() if l.strip().startswith("{")]
        if not lignes:
            raise ValueError("aucun objet JSON dans la solution")
        return json.loads(lignes[-1])


# ---------------------------------------------------------------------------
# Instance
# ---------------------------------------------------------------------------

class Instance:
    def __init__(self, d):
        manquants = [c for c in CHAMPS_INSTANCE if c not in d]
        if manquants:
            raise ValueError(f"champs manquants dans l'instance : {', '.join(manquants)}")
        self.rows, self.cols = d["rows"], d["cols"]
        self.pop = d["population"]
        self.fire = d["fire_arrival"]
        for nom, m in (("population", self.pop), ("fire_arrival", self.fire)):
            if len(m) != self.rows or any(len(l) != self.cols for l in m):
                raise ValueError(f"{nom} n'a pas la taille {self.rows}x{self.cols}")
        self.n_sh = d["n_shelters"]
        self.abris = list(zip(d["shelter_row"], d["shelter_col"]))
        self.cap_abri = d["shelter_capacity"]
        if not (len(self.abris) == len(self.cap_abri) == self.n_sh):
            raise ValueError("n_shelters ne correspond pas aux listes d'abris")
        self.alerte = d["alert_delay"]
        self.tau = d["travel_time_step"]
        self.horizon = d["horizon"]
        self.marge = d["safety_margin"]
        self.cap_arc = d["arc_capacity"]
        self.K = (self.horizon - self.alerte) // self.tau
        self.total = sum(map(sum, self.pop))

    def dans_grille(self, cell):
        return 1 <= cell[0] <= self.rows and 1 <= cell[1] <= self.cols

    def instant(self, k):
        return self.alerte + k * self.tau

    def praticable(self, cell, k):
        l, c = cell
        return self.instant(k) <= self.fire[l - 1][c - 1] - self.marge

    def cellules(self):
        return [(l, c) for l in range(1, self.rows + 1) for c in range(1, self.cols + 1)]

    def voisins(self, cell):
        l, c = cell
        for dl, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            v = (l + dl, c + dc)
            if self.dans_grille(v):
                yield v

    def borne_sauves(self):
        """Borne supérieure des sauvés, capacités d'arcs ignorées.

        Recherche en largeur dans le réseau étendu dans le temps, à rebours depuis les
        états (abri, k) praticables : une cellule peuplée compte si l'état (cellule, 0)
        peut atteindre un abri en n'occupant que des états praticables (attente permise).
        """
        abris = set(self.abris)
        ok = set()  # états (cellule, k) d'où l'on peut encore atteindre un abri
        file = deque()
        for a in abris:
            for k in range(self.K + 1):
                if self.praticable(a, k):
                    ok.add((a, k))
                    file.append((a, k))
        while file:
            v, k = file.popleft()
            if k == 0:
                continue
            for u in list(self.voisins(v)) + [v]:  # déplacement ou attente vers (v, k)
                if (u, k - 1) not in ok and self.praticable(u, k - 1):
                    ok.add((u, k - 1))
                    file.append((u, k - 1))
        atteignable = sum(self.pop[l - 1][c - 1] for (l, c) in self.cellules()
                          if ((l, c), 0) in ok)
        return min(sum(self.cap_abri), atteignable)


# ---------------------------------------------------------------------------
# Vérification
# ---------------------------------------------------------------------------

def _est_entier(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _cellule(x):
    if isinstance(x, (list, tuple)) and len(x) == 2 and all(_est_entier(v) for v in x):
        return (x[0], x[1])
    return None


def verifier(sol, inst):
    """Contrôle une solution (dict) sur une instance (Instance ou dict .dzn fusionné).

    Renvoie un rapport : {"valide": bool, "erreurs": [...], "avertissements": [...],
    "recalcule": {...}}. Ne lève pas d'exception sur une solution invalide.
    """
    if not isinstance(inst, Instance):
        inst = Instance(inst)
    erreurs, avert = [], []
    K = inst.K

    for champ in ("sauves", "perdus", "makespan_pas", "mouvements", "arrivees"):
        if champ not in sol:
            erreurs.append(f"format : champ « {champ} » absent")
    if erreurs:
        return {"valide": False, "erreurs": erreurs, "avertissements": avert, "recalcule": {}}

    # --- Mouvements : format, grille, adjacence, pas, feu ---
    flux = defaultdict(int)            # (k, u, v) -> personnes
    sorties = defaultdict(int)         # (k, u) -> personnes qui partent de u au pas k
    entrees = defaultdict(int)         # (k+1, v) -> personnes qui arrivent en v au pas k+1
    for i, m in enumerate(sol["mouvements"]):
        if not (isinstance(m, list) and len(m) == 4):
            erreurs.append(f"format : mouvement n° {i} mal formé : {m}")
            continue
        k, u, v, nb = m[0], _cellule(m[1]), _cellule(m[2]), m[3]
        if not _est_entier(k) or u is None or v is None or not _est_entier(nb):
            erreurs.append(f"format : mouvement n° {i} mal formé : {m}")
            continue
        if nb <= 0:
            erreurs.append(f"format : mouvement {m} avec un nombre de personnes <= 0")
            continue
        if not (inst.dans_grille(u) and inst.dans_grille(v)):
            erreurs.append(f"grille : mouvement {m} hors de la grille {inst.rows}x{inst.cols}")
            continue
        if abs(u[0] - v[0]) + abs(u[1] - v[1]) != 1:
            erreurs.append(f"adjacence : {list(u)} -> {list(v)} (pas {k}) n'est pas un arc "
                           "du 4-voisinage")
            continue
        if not 0 <= k < K:
            erreurs.append(f"temps : mouvement {m} au pas {k} hors de 0..{K - 1}")
            continue
        if not inst.praticable(u, k):
            erreurs.append(f"feu : départ de {list(u)} au pas {k} (t = {inst.instant(k)} min) "
                           f"alors que la cellule brûle à {inst.fire[u[0]-1][u[1]-1]} min "
                           f"(marge {inst.marge})")
        if not inst.praticable(v, k + 1):
            erreurs.append(f"feu : arrivée en {list(v)} au pas {k + 1} "
                           f"(t = {inst.instant(k + 1)} min) alors que la cellule brûle à "
                           f"{inst.fire[v[0]-1][v[1]-1]} min (marge {inst.marge})")
        flux[(k, u, v)] += nb
        sorties[(k, u)] += nb
        entrees[(k + 1, v)] += nb

    for (k, u, v), q in sorted(flux.items()):
        if q > inst.cap_arc:
            erreurs.append(f"capacité d'arc : {q} personnes sur {list(u)} -> {list(v)} au pas "
                           f"{k} (max {inst.cap_arc})")

    # --- Arrivées dans les abris ---
    par_abri = defaultdict(int)
    entrees_abri = defaultdict(int)    # (k, cellule) -> personnes qui entrent dans un abri
    for i, a in enumerate(sol["arrivees"]):
        if not (isinstance(a, list) and len(a) == 3 and all(_est_entier(x) for x in a)):
            erreurs.append(f"format : arrivée n° {i} mal formée : {a}")
            continue
        k, j, nb = a
        if nb <= 0:
            erreurs.append(f"format : arrivée {a} avec un nombre de personnes <= 0")
            continue
        if not 1 <= j <= inst.n_sh:
            erreurs.append(f"abri : arrivée {a} dans un abri inexistant (1..{inst.n_sh})")
            continue
        if not 0 <= k <= K:
            erreurs.append(f"temps : arrivée {a} au pas {k} hors de 0..{K}")
            continue
        cell = inst.abris[j - 1]
        if not inst.praticable(cell, k):
            erreurs.append(f"feu : entrée dans l'abri {j} {list(cell)} au pas {k} "
                           f"(t = {inst.instant(k)} min) alors qu'il brûle à "
                           f"{inst.fire[cell[0]-1][cell[1]-1]} min (marge {inst.marge})")
        par_abri[j] += nb
        entrees_abri[(k, cell)] += nb

    for j in range(1, inst.n_sh + 1):
        if par_abri[j] > inst.cap_abri[j - 1]:
            erreurs.append(f"capacité d'abri : {par_abri[j]} personnes dans l'abri {j} "
                           f"(max {inst.cap_abri[j - 1]})")

    # --- Conservation : on rejoue le plan pas à pas ---
    occ = {cell: inst.pop[cell[0] - 1][cell[1] - 1] for cell in inst.cellules()}
    for k in range(K + 1):
        for cell in inst.cellules():
            partent = sorties[(k, cell)] + entrees_abri[(k, cell)]
            if partent > occ[cell]:
                erreurs.append(f"conservation : au pas {k}, {partent} personnes quittent "
                               f"{list(cell)} (déplacement ou abri) mais il n'y en a que "
                               f"{occ[cell]}")
            occ[cell] -= partent
        for cell in inst.cellules():
            occ[cell] += entrees[(k + 1, cell)]
    restants = sum(occ.values())  # personnes jamais mises à l'abri (négatif si erreur)

    # --- Objectif ---
    sauves = sum(par_abri.values())
    makespan = max((a[0] for a in sol["arrivees"]
                    if isinstance(a, list) and len(a) == 3 and _est_entier(a[0])
                    and _est_entier(a[2]) and a[2] > 0), default=0)
    objectif = sauves * (K + 1) - makespan
    borne = inst.borne_sauves()
    recalcule = {"sauves": sauves, "perdus": inst.total - sauves, "population": inst.total,
                 "makespan_pas": makespan, "makespan_min": inst.instant(makespan), "K": K,
                 "objectif": objectif, "borne_sauves": borne,
                 "non_evacues_dans_la_grille": restants}

    annonce = {c: sol[c] for c in recalcule if c in sol}
    for champ, val in annonce.items():
        if val != recalcule[champ]:
            erreurs.append(f"objectif : « {champ} » annoncé {val}, recalculé {recalcule[champ]}")
    for champ in ("population", "makespan_min", "K"):
        if champ not in sol:
            avert.append(f"champ « {champ} » absent de la solution (non contrôlé)")
    if restants != inst.total - sauves and not any(e.startswith("conservation") for e in erreurs):
        erreurs.append(f"conservation : {restants} personnes restent dans la grille, "
                       f"{inst.total - sauves} attendues")
    if sauves > borne:
        erreurs.append(f"borne : {sauves} sauvés dépassent la borne supérieure {borne}")

    # --- Paquets (formulation B) : ils doivent couvrir exactement la population ---
    if "paquets" in sol:
        par_cellule = defaultdict(int)
        for p in sol["paquets"]:
            cell = _cellule(p[0]) if isinstance(p, list) and p else None
            if cell is None or len(p) < 2 or not _est_entier(p[1]):
                erreurs.append(f"format : paquet mal formé : {p}")
                continue
            par_cellule[cell] += p[1]
        for cell in inst.cellules():
            if par_cellule[cell] != inst.pop[cell[0] - 1][cell[1] - 1]:
                erreurs.append(f"paquets : {par_cellule[cell]} personnes en paquets en "
                               f"{list(cell)}, population {inst.pop[cell[0]-1][cell[1]-1]}")

    return {"valide": not erreurs, "erreurs": erreurs, "avertissements": avert,
            "recalcule": recalcule}


def verifier_fichiers(instance, parametres, solution):
    """Raccourci : chemins de fichiers (ou dict de solution) -> rapport."""
    inst = Instance(lire_dzn(instance, parametres))
    sol = solution if isinstance(solution, dict) else lire_solution(solution)
    return verifier(sol, inst)


# ---------------------------------------------------------------------------
# Ligne de commande
# ---------------------------------------------------------------------------

def afficher(rapport, sol):
    r = rapport["recalcule"]
    tete = f"{sol.get('modele', '?')} / {sol.get('solveur', '?')} / {sol.get('instance', '?')}"
    print(f"Solution {tete} : {'VALIDE' if rapport['valide'] else 'INVALIDE'}")
    if r:
        ecart = r["borne_sauves"] - r["sauves"]
        print(f"  sauvés {r['sauves']} / {r['population']} (borne {r['borne_sauves']}, "
              f"écart {ecart}), perdus {r['perdus']}, makespan {r['makespan_pas']} pas "
              f"= {r['makespan_min']} min, K = {r['K']}, objectif {r['objectif']}")
    for e in rapport["erreurs"][:MAX_ERREURS_AFFICHEES]:
        print(f"  ERREUR  {e}")
    if len(rapport["erreurs"]) > MAX_ERREURS_AFFICHEES:
        print(f"  ... et {len(rapport['erreurs']) - MAX_ERREURS_AFFICHEES} autres erreurs")
    for a in rapport["avertissements"]:
        print(f"  note    {a}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("instance")
    p.add_argument("parametres")
    p.add_argument("solution", help="fichier JSON / JSON Lines, ou - pour l'entrée standard")
    p.add_argument("--json", action="store_true", help="afficher le rapport en JSON")
    a = p.parse_args(argv)

    inst = Instance(lire_dzn(a.instance, a.parametres))
    sol = lire_solution(a.solution)
    if "sauves" not in sol:
        msg = f"aucune solution à vérifier (statut {sol.get('statut', '?')})"
        print(json.dumps({"valide": None, "erreurs": [msg]}) if a.json else msg)
        return 2
    rapport = verifier(sol, inst)
    if a.json:
        print(json.dumps(rapport, ensure_ascii=False))
    else:
        afficher(rapport, sol)
    return 0 if rapport["valide"] else 1


if __name__ == "__main__":
    sys.exit(main())
