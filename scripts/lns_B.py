#!/usr/bin/env python3
"""Recherche à grand voisinage (LNS) sur la formulation B, avec OR-Tools CP-SAT (étape 14).

Technique « non vue en classe » pour les grosses instances, où les modèles MiniZinc ne
trouvent plus rien (ou rien de bon) dans le temps limite.

Même problème que models/formulation_B/affectation.mzn : chaque paquet de personnes choisit
un chemin candidat vers un abri (ou aucun) et un pas de départ ; une fois parti, il avance
d'une cellule par pas. Les paquets, chemins candidats et derniers départs viennent de
scripts/chemins_B.py. Le modèle CP-SAT est écrit directement avec l'API Python :

- y[g, p] (booléen) : le paquet g prend le chemin p ; au plus un chemin par paquet ;
- dep[g] : pas de départ, dep[g] <= dernier départ de p si y[g, p] ;
- congestion : pour chaque arc, une contrainte AddCumulative sur des intervalles
  optionnels de durée 1 (début dep[g] + décalage, présents si y[g, p]) ;
- capacité des abris ; makespan >= dep[g] + longueur(p) si y[g, p] ;
- objectif : max sauves * (K + 1) - makespan (lexicographique, comme A et B).

Algorithme :
1. solution initiale gloutonne (paquets dans l'ordre des cellules, chemin le plus court,
   départ au plus tôt qui respecte les capacités) ;
2. tant qu'il reste du temps : choisir un voisinage (paquets à « libérer »), fixer tous
   les autres paquets à leur valeur courante, résoudre le sous-problème avec CP-SAT
   (quelques secondes, solution courante en indication, objectif >= courant) ;
   garder la nouvelle solution si elle n'est pas pire ;
3. voisinages, tirés à tour de rôle : paquets aléatoires ; paquets d'une zone (autour
   d'une cellule tirée au hasard) ; paquets d'un abri + paquets non évacués ; paquets
   qui arrivent en dernier (makespan) + aléatoires ;
4. taille adaptative : +10 % si le sous-problème est résolu à l'optimum (on peut libérer
   plus), −10 % s'il est coupé par le temps.

Usage :
    python scripts/lns_B.py <instance>.dzn <parametres>.dzn --temps 120 [-k 5] [--graine 0]
    python scripts/lns_B.py ... --mode direct      # CP-SAT seul sur le même modèle (référence)

Sortie : une ligne JSON au même format que scripts/resoudre.py (lisible par le
vérificateur), avec en plus "historique" : [[temps_s, objectif], ...].
"""

import argparse
import json
import math
import os
import random
import sys
import time

from ortools.sat.python import cp_model

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chemins_B  # noqa: E402


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------

class DonneesB:
    """Paquets, chemins et utilisations d'arcs (sortie de chemins_B.construire)."""

    def __init__(self, instance, parametres, k_chemins=5, taille_paquet=None):
        d = chemins_B.lire_dzn(instance, parametres)
        b = chemins_B.construire(d, k_chemins, taille_paquet)
        self.d, self.b = d, b
        self.K = b["K"]
        self.rows, self.cols = d["rows"], d["cols"]
        self.cap_arc = d["arc_capacity"]
        self.cap_abri = d["shelter_capacity"]
        self.n_abris = d["n_shelters"]
        self.total = sum(map(sum, d["population"]))
        self.arcs = chemins_B.arcs_ordonnes(self.rows, self.cols)
        self.cell_pq = b["packet_cell"]
        self.taille = b["packet_size"]
        self.G = len(self.taille)
        # chemins : origine, abri, longueur, dernier départ, liste (arc, décalage)
        self.P = b["n_paths"]
        self.p_origine = b["path_origin"]
        self.p_abri = b["path_shelter"]
        self.p_len = b["path_len"]
        self.p_lat = b["path_latest"]
        self.p_uses = [[] for _ in range(self.P)]
        for p, a, o in zip(b["use_path"], b["use_arc"], b["use_offset"]):
            self.p_uses[p - 1].append((a - 1, o))
        par_cell = {}
        for p in range(self.P):
            par_cell.setdefault(self.p_origine[p], []).append(p)
        # chemins de chaque paquet, triés par longueur (comme dans chemins_B)
        self.options = [par_cell.get(self.cell_pq[g], []) for g in range(self.G)]

    def rc(self, cid):
        return [(cid - 1) // self.cols + 1, (cid - 1) % self.cols + 1]


# ---------------------------------------------------------------------------
# Solution : route[g] (indice de chemin 0-based, ou -1) et dep[g]
# ---------------------------------------------------------------------------

def evaluer(D, route, dep):
    sauves = sum(D.taille[g] for g in range(D.G) if route[g] >= 0)
    mk = max([dep[g] + D.p_len[route[g]] for g in range(D.G) if route[g] >= 0], default=0)
    return sauves, mk, sauves * (D.K + 1) - mk


def glouton(D, ordre=None):
    """Paquet par paquet : premier (chemin, départ) qui respecte capacités et feu."""
    charge = {}
    reste = list(D.cap_abri)
    route, dep = [-1] * D.G, [0] * D.G
    for g in (ordre or range(D.G)):
        q = D.taille[g]
        meilleur = None
        for p in D.options[g]:
            if reste[D.p_abri[p] - 1] < q:
                continue
            for t in range(D.p_lat[p] + 1):
                if meilleur is not None and t + D.p_len[p] >= meilleur[2]:
                    break
                if all(charge.get((a, t + o), 0) + q <= D.cap_arc for a, o in D.p_uses[p]):
                    meilleur = (p, t, t + D.p_len[p])
                    break
        if meilleur:
            p, t, _ = meilleur
            route[g], dep[g] = p, t
            reste[D.p_abri[p] - 1] -= q
            for a, o in D.p_uses[p]:
                charge[(a, t + o)] = charge.get((a, t + o), 0) + q
    return route, dep


# ---------------------------------------------------------------------------
# Modèle CP-SAT
# ---------------------------------------------------------------------------

class ModeleB:
    def __init__(self, D):
        self.D = D
        m = self.m = cp_model.CpModel()
        K = D.K
        self.y = {}
        self.dep = [m.NewIntVar(0, max([D.p_lat[p] for p in D.options[g]], default=0), f"dep{g}")
                    for g in range(D.G)]
        self.evac = [m.NewBoolVar(f"evac{g}") for g in range(D.G)]
        self.mk = m.NewIntVar(0, K, "makespan")
        par_arc = {}
        par_abri = [[] for _ in range(D.n_abris)]
        for g in range(D.G):
            ys = []
            for p in D.options[g]:
                y = m.NewBoolVar(f"y{g}_{p}")
                self.y[g, p] = y
                ys.append(y)
                m.Add(self.dep[g] <= D.p_lat[p]).OnlyEnforceIf(y)
                m.Add(self.mk >= self.dep[g] + D.p_len[p]).OnlyEnforceIf(y)
                par_abri[D.p_abri[p] - 1].append(D.taille[g] * y)
                for a, o in D.p_uses[p]:
                    iv = m.NewOptionalFixedSizeIntervalVar(self.dep[g] + o, 1, y, f"i{g}_{p}_{a}")
                    par_arc.setdefault(a, []).append((iv, D.taille[g]))
            m.Add(sum(ys) == self.evac[g])
            m.Add(self.dep[g] == 0).OnlyEnforceIf(self.evac[g].Not())  # bris de symétrie
        for a, lst in par_arc.items():
            m.AddCumulative([iv for iv, _ in lst], [q for _, q in lst], D.cap_arc)
        for j in range(D.n_abris):
            if par_abri[j]:
                m.Add(sum(par_abri[j]) <= D.cap_abri[j])
        # paquets identiques (même cellule, même taille) : départs ordonnés quand ils
        # prennent le même chemin n'est pas exprimable simplement ; on ordonne evac.
        for g in range(D.G - 1):
            if D.cell_pq[g] == D.cell_pq[g + 1] and D.taille[g] == D.taille[g + 1]:
                m.AddImplication(self.evac[g + 1], self.evac[g])
        self.sauves = sum(D.taille[g] * self.evac[g] for g in range(D.G))
        # variable explicite pour l'objectif : les sous-problèmes LNS la bornent
        self.obj = m.NewIntVar(-K, D.total * (K + 1), "objectif")
        m.Add(self.obj == self.sauves * (K + 1) - self.mk)
        m.Maximize(self.obj)

    def indiquer(self, m, route, dep):
        m.ClearHints()
        for (g, p), y in self.y.items():
            m.AddHint(y, route[g] == p)
        for g in range(self.D.G):
            m.AddHint(self.dep[g], dep[g])
            m.AddHint(self.evac[g], route[g] >= 0)
        m.AddHint(self.mk, evaluer(self.D, route, dep)[1])

    def lire(self, s):
        route, dep = [-1] * self.D.G, [0] * self.D.G
        for (g, p), y in self.y.items():
            if s.Value(y):
                route[g] = p
        for g in range(self.D.G):
            dep[g] = s.Value(self.dep[g]) if route[g] >= 0 else 0
        return route, dep


def solveur(temps, graine, fils=1):
    s = cp_model.CpSolver()
    s.parameters.max_time_in_seconds = max(0.05, temps)
    s.parameters.num_workers = fils
    s.parameters.random_seed = graine
    return s


# ---------------------------------------------------------------------------
# LNS
# ---------------------------------------------------------------------------

def voisinage(D, route, dep, rng, taille, type_v):
    """Ensemble de paquets à libérer."""
    G = D.G
    taille = max(1, min(G, taille))
    if type_v == "aleatoire":
        return set(rng.sample(range(G), taille))
    if type_v == "zone":
        c = D.rc(D.cell_pq[rng.randrange(G)])
        dist = sorted(range(G), key=lambda g: abs(D.rc(D.cell_pq[g])[0] - c[0])
                      + abs(D.rc(D.cell_pq[g])[1] - c[1]) + rng.random() * 0.5)
        return set(dist[:taille])
    if type_v == "abri":
        j = rng.randrange(D.n_abris) + 1
        lst = [g for g in range(G) if route[g] < 0 or D.p_abri[route[g]] == j]
        rng.shuffle(lst)
        lib = set(lst[:taille])
        if len(lib) < taille:
            lib |= set(rng.sample(range(G), taille - len(lib)))
        return lib
    # « critique » : tous les paquets qui arrivent au makespan (pour pouvoir le
    # réduire, il faut tous les déplacer), plus des paquets non évacués ou aléatoires
    arr = {g: dep[g] + D.p_len[route[g]] for g in range(G) if route[g] >= 0}
    mk = max(arr.values(), default=0)
    lib = {g for g, t in arr.items() if t >= mk}
    non_evac = [g for g in range(G) if route[g] < 0]
    rng.shuffle(non_evac)
    lib |= set(non_evac[:max(0, taille // 2 - len(lib))])
    reste = [g for g in range(G) if g not in lib]
    lib |= set(rng.sample(reste, min(len(reste), taille - len(lib))))
    return lib


def resoudre_lns(instance, parametres, temps=60, k_chemins=5, graine=0, options=(),
                 mode="lns", temps_sous_pb=3.0, fraction=0.15, verbeux=False):
    """Renvoie un dict au format de scripts/resoudre.py (plus « historique »)."""
    for o in options:  # options de lancer_lot : mode=direct, sous_pb=5, fraction=0.2
        nom, _, val = o.partition("=")
        if nom == "mode":
            mode = val
        elif nom == "sous_pb":
            temps_sous_pb = float(val)
        elif nom == "fraction":
            fraction = float(val)
    debut = time.perf_counter()
    rng = random.Random(graine)
    D = DonneesB(instance, parametres, k_chemins)
    M = ModeleB(D)
    t_modele = time.perf_counter() - debut
    historique = []
    statut = "SATISFAIT"
    borne = None

    def ecoule():
        return time.perf_counter() - debut

    route, dep = glouton(D)
    meilleur = evaluer(D, route, dep)
    historique.append([round(ecoule(), 3), meilleur[2]])
    t_premiere = ecoule()

    if mode == "direct":
        M.indiquer(M.m, route, dep)
        s = solveur(temps - ecoule(), graine)
        st = s.Solve(M.m)
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            r2, d2 = M.lire(s)
            if evaluer(D, r2, d2)[2] >= meilleur[2]:
                route, dep = r2, d2
                meilleur = evaluer(D, route, dep)
                historique.append([round(ecoule(), 3), meilleur[2]])
            borne = int(s.BestObjectiveBound())
            if st == cp_model.OPTIMAL:
                statut = "OPTIMAL"
        iterations = 1
    else:
        taille = max(2, int(fraction * D.G))
        types = ["aleatoire", "zone", "abri", "critique"]
        iterations = 0
        while ecoule() < temps - 0.1 and D.G > 0:
            type_v = types[iterations % len(types)]
            libres = voisinage(D, route, dep, rng, taille, type_v)
            sp = M.m.clone()
            # variables du modèle principal = mêmes indices dans la copie
            for (g, p), y in M.y.items():
                if g not in libres:
                    sp.Add(sp.GetBoolVarFromProtoIndex(y.Index()) == int(route[g] == p))
            for g in range(D.G):
                if g not in libres:
                    sp.Add(sp.GetIntVarFromProtoIndex(M.dep[g].Index()) == dep[g])
            sp.Add(sp.GetIntVarFromProtoIndex(M.obj.Index()) >= meilleur[2])
            _indiquer_copie(sp, M, route, dep)
            s = solveur(min(temps_sous_pb, temps - ecoule()), graine + iterations)
            st = s.Solve(sp)
            iterations += 1
            if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                r2, d2 = _lire_copie(s, sp, M)
                val = evaluer(D, r2, d2)
                if val[2] >= meilleur[2]:
                    if val[2] > meilleur[2]:
                        historique.append([round(ecoule(), 3), val[2]])
                        if verbeux:
                            print(f"{ecoule():7.1f}s it {iterations:4d} {type_v:9s} "
                                  f"|V|={len(libres):4d} sauvés={val[0]} mk={val[1]}",
                                  file=sys.stderr)
                    route, dep, meilleur = r2, d2, val
            if st == cp_model.OPTIMAL:
                taille = min(D.G, math.ceil(taille * 1.1))
            else:
                taille = max(2, int(taille * 0.9))
            if len(libres) >= D.G and st == cp_model.OPTIMAL:
                statut = "OPTIMAL"  # tout était libre : l'optimum est prouvé
                break

    sauves, mk, _ = meilleur
    res = sortie_json(D, route, dep)
    res.update({"statut": statut, "solveur": "cp-sat (API)", "temps_s": round(ecoule(), 3),
                "instance": os.path.basename(instance), "k_chemins": k_chemins,
                "historique": historique, "iterations": iterations, "mode": mode,
                "temps_premiere_sol_s": round(t_premiere, 3),
                "temps_derniere_sol_s": historique[-1][0],
                "temps_compilation_s": round(t_modele, 3),
                "nb_variables": len(M.m.Proto().variables),
                "nb_contraintes": len(M.m.Proto().constraints),
                "nb_solutions": len(historique)})
    if borne is not None:
        res["borne_objectif"] = borne
    return res


def _indiquer_copie(sp, M, route, dep):
    D = M.D
    for (g, p), y in M.y.items():
        sp.AddHint(sp.GetBoolVarFromProtoIndex(y.Index()), route[g] == p)
    for g in range(D.G):
        sp.AddHint(sp.GetIntVarFromProtoIndex(M.dep[g].Index()), dep[g])
        sp.AddHint(sp.GetBoolVarFromProtoIndex(M.evac[g].Index()), route[g] >= 0)
    sp.AddHint(sp.GetIntVarFromProtoIndex(M.mk.Index()), evaluer(D, route, dep)[1])


def _lire_copie(s, sp, M):
    D = M.D
    route, dep = [-1] * D.G, [0] * D.G
    for (g, p), y in M.y.items():
        if s.Value(sp.GetBoolVarFromProtoIndex(y.Index())):
            route[g] = p
    for g in range(D.G):
        if route[g] >= 0:
            dep[g] = s.Value(sp.GetIntVarFromProtoIndex(M.dep[g].Index()))
    return route, dep


def sortie_json(D, route, dep):
    sauves, mk, _ = evaluer(D, route, dep)
    mouvements, arrivees, paquets = [], [], []
    for g in range(D.G):
        p = route[g]
        paquets.append([D.rc(D.cell_pq[g]), D.taille[g], p + 1, dep[g]])
        if p < 0:
            continue
        for a, o in D.p_uses[p]:
            u, v = D.arcs[a]
            mouvements.append([dep[g] + o, list(u), list(v), D.taille[g]])
        arrivees.append([dep[g] + D.p_len[p], D.p_abri[p], D.taille[g]])
    return {"modele": "LNS", "sauves": sauves, "perdus": D.total - sauves,
            "population": D.total, "makespan_pas": mk,
            "makespan_min": D.d["alert_delay"] + mk * D.d["travel_time_step"], "K": D.K,
            "mouvements": mouvements, "arrivees": arrivees, "paquets": paquets}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance")
    ap.add_argument("parametres")
    ap.add_argument("--temps", type=float, default=60)
    ap.add_argument("-k", "--k-chemins", type=int, default=5)
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--mode", choices=["lns", "direct"], default="lns")
    ap.add_argument("--sous-pb", type=float, default=3.0, help="temps par sous-problème (s)")
    ap.add_argument("--fraction", type=float, default=0.15,
                    help="part initiale des paquets libérés")
    ap.add_argument("-v", "--verbeux", action="store_true")
    a = ap.parse_args(argv)
    res = resoudre_lns(a.instance, a.parametres, a.temps, a.k_chemins, a.graine, (),
                       a.mode, a.sous_pb, a.fraction, a.verbeux)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
