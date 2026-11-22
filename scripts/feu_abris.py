#!/usr/bin/env python3
"""
L1 – Temps d'arrivée du feu (Dijkstra) et placement des abris
=============================================================

Ce script complète une instance .dzn (format figé par Samuel) :

  1. il calcule `fire_arrival` par un plus court chemin (Dijkstra) depuis le ou
     les points d'ignition. Le temps que met le feu pour passer d'une cellule à
     sa voisine dépend du vent (plus rapide sous le vent, plus lent contre lui) ;
  2. il place les abris (`shelter_row`, `shelter_col`, `shelter_capacity`) dans
     des cellules sûres, en couvrant le plus de population possible ;
  3. il réécrit le .dzn avec exactement les mêmes champs, pour que les modèles
     MiniZinc (L2, L3) n'aient rien à changer.

Il sert aussi à vérifier une instance existante (option --garder-abris) :
quelle population peut, au mieux, atteindre un abri sans croiser le feu.

Conventions (à valider avec L2 / L3)
------------------------------------
- Coordonnées 1-indexées comme dans le .dzn : (ligne, colonne), ligne 1 = nord.
- Temps en minutes, entiers partout (Chuffed n'aime pas les flottants).
- Une cellule que le feu n'atteint pas avant la fin de l'horizon reçoit
  horizon + 1 (« pas pendant l'horizon »). Ça garde des domaines petits.
- Vent : on donne la direction D'OÙ il vient (convention météo).
  « O » = vent d'ouest, il pousse le feu vers l'est.
- Une cellule est praticable à l'instant t si   t <= fire_arrival - marge.
- Déplacement d'une cellule à sa voisine : travel_time_step minutes.
- Atteindre un abri avant (son temps d'arrivée du feu - marge) et avant
  l'horizon suffit : une fois dans l'abri, on est considéré à l'abri.

Utilisation
-----------
    python feu_abris.py data/data.dzn --ignition 2,2 --temps-base 10 \
        --vent O --force-vent 0.5 --n-abris 3 --marge 4 \
        --sortie data/instance_vent_O.dzn --figure results/instance_vent_O.png
"""

import argparse
import heapq
import math
import re

# ---------------------------------------------------------------------------
# 1. Voisinage et vent
# ---------------------------------------------------------------------------

# (déplacement en ligne, déplacement en colonne). Ligne + 1 = vers le sud.
VOISINS_4 = [(-1, 0), (1, 0), (0, -1), (0, 1)]
VOISINS_8 = VOISINS_4 + [(-1, -1), (-1, 1), (1, -1), (1, 1)]

# Direction D'OÙ vient le vent  ->  direction VERS laquelle il pousse le feu.
# Exemple : vent du nord ("N") -> le feu est poussé vers le sud = (+1, 0).
VENT_POUSSE_VERS = {
    "N": (1, 0),   "NE": (1, -1), "E": (0, -1), "SE": (-1, -1),
    "S": (-1, 0),  "SO": (-1, 1), "O": (0, 1),  "NO": (1, 1),
}


def voisins(ligne, col, rows, cols, voisinage):
    """Renvoie les cellules voisines (0-indexées) qui sont dans la grille."""
    deplacements = VOISINS_4 if voisinage == 4 else VOISINS_8
    for dl, dc in deplacements:
        nl, nc = ligne + dl, col + dc
        if 0 <= nl < rows and 0 <= nc < cols:
            yield nl, nc, dl, dc


def temps_propagation(dl, dc, temps_base, vent, force_vent, combustible=1.0,
                      facteur_min=0.2):
    """
    Temps (minutes, entier >= 1) que met le feu pour passer d'une cellule à la
    voisine située dans la direction (dl, dc).

    - temps_base  : temps pour traverser une cellule sans vent (pas orthogonal).
    - Un pas en diagonale est sqrt(2) fois plus long.
    - Vent : la vitesse est multipliée par  1 + force_vent * cos(angle),
      où angle = écart entre la direction du pas et celle où le vent pousse.
      force_vent = 0.5 -> 1,5 fois plus vite sous le vent, 2 fois plus lent contre.
      Le facteur ne descend jamais sous facteur_min (le feu recule lentement).
    - combustible : multiplicateur de vitesse de la cellule d'arrivée
      (1 = normal, 0.5 = deux fois plus lent). 0 est traité à part (ne brûle pas).
    """
    distance = math.hypot(dl, dc)
    facteur = 1.0
    if vent is not None and force_vent > 0:
        vl, vc = VENT_POUSSE_VERS[vent]
        cos_angle = (dl * vl + dc * vc) / (distance * math.hypot(vl, vc))
        facteur = max(facteur_min, 1.0 + force_vent * cos_angle)
    temps = distance * temps_base / (facteur * combustible)
    return max(1, round(temps))  # on arrondit chaque arc : tout reste entier


# ---------------------------------------------------------------------------
# 2. Temps d'arrivée du feu : Dijkstra
# ---------------------------------------------------------------------------

def temps_arrivee_feu(rows, cols, ignitions, temps_base, vent=None,
                      force_vent=0.0, voisinage=4, combustible=None,
                      horizon=None):
    """
    Dijkstra multi-source sur la grille.

    ignitions   : liste de (ligne, col) 1-indexées ; le feu y est à t = 0.
    combustible : matrice rows x cols optionnelle (1 = normal, 0 = ne brûle pas,
                  ex. lac ou route large).
    horizon     : si donné, toute valeur > horizon (ou jamais atteinte) devient
                  horizon + 1.

    Renvoie une matrice rows x cols d'entiers (minutes).
    """
    INFINI = math.inf
    arrivee = [[INFINI] * cols for _ in range(rows)]
    tas = []  # file de priorité : (temps, ligne, col)

    for (l, c) in ignitions:
        arrivee[l - 1][c - 1] = 0
        heapq.heappush(tas, (0, l - 1, c - 1))

    while tas:
        t, l, c = heapq.heappop(tas)
        if t > arrivee[l][c]:
            continue  # entrée périmée : on a déjà trouvé mieux pour cette cellule
        for nl, nc, dl, dc in voisins(l, c, rows, cols, voisinage):
            comb = 1.0 if combustible is None else combustible[nl][nc]
            if comb == 0:
                continue  # cellule incombustible : le feu ne la traverse pas
            nouveau = t + temps_propagation(dl, dc, temps_base, vent,
                                            force_vent, comb)
            if nouveau < arrivee[nl][nc]:
                arrivee[nl][nc] = nouveau
                heapq.heappush(tas, (nouveau, nl, nc))

    # Plafonnement à horizon + 1 et conversion en entiers
    resultat = []
    for ligne in arrivee:
        nouvelle = []
        for t in ligne:
            if horizon is not None and t > horizon:
                t = horizon + 1
            elif t == INFINI:
                t = 10 ** 6  # sans horizon : grande valeur entière
            nouvelle.append(int(t))
        resultat.append(nouvelle)
    return resultat


# ---------------------------------------------------------------------------
# 3. Peut-on atteindre un abri sans croiser le feu ?
# ---------------------------------------------------------------------------

def dernier_depart(rows, cols, feu, abri, pas_trajet, marge, horizon,
                   voisinage=4):
    """
    Pour un abri donné, calcule pour chaque cellule c :

        D[c] = dernier instant où l'on peut encore être dans c et atteindre
               l'abri sans jamais être dans une cellule en feu (avec la marge).

    Une personne de la cellule c peut rejoindre l'abri si  D[c] >= alert_delay.
    (Attendre n'aide jamais : le feu ne fait qu'avancer. Donc partir dès
    l'alerte est toujours le mieux, et ce test est exact si on ignore les
    capacités.)

    Calcul : Dijkstra « à l'envers » depuis l'abri, qui maximise D :
        D[abri] = min(horizon, feu[abri] - marge)
        D[u]    = max sur les voisins v de  min(D[v] - pas_trajet, feu[u] - marge)

    Les déplacements sont toujours en 4-voisinage par défaut (comme les modèles).
    Renvoie une matrice rows x cols ; -inf = abri inatteignable depuis c.
    """
    MOINS_INFINI = -math.inf
    D = [[MOINS_INFINI] * cols for _ in range(rows)]
    al, ac = abri[0] - 1, abri[1] - 1
    D[al][ac] = min(horizon, feu[al][ac] - marge)
    if D[al][ac] < 0:
        return D  # l'abri brûle trop tôt : inutilisable

    tas = [(-D[al][ac], al, ac)]  # heapq est un tas min : on stocke -D
    while tas:
        moins_d, l, c = heapq.heappop(tas)
        d = -moins_d
        if d < D[l][c]:
            continue
        for nl, nc, _, _ in voisins(l, c, rows, cols, voisinage):
            candidat = min(d - pas_trajet, feu[nl][nc] - marge)
            if candidat > D[nl][nc] and candidat >= 0:
                D[nl][nc] = candidat
                heapq.heappush(tas, (-candidat, nl, nc))
    return D


def couverture(rows, cols, population, feu, abris, alert_delay, pas_trajet,
               marge, horizon):
    """
    Pour chaque abri, l'ensemble des cellules peuplées qui peuvent l'atteindre
    à temps, et la marge (D[c] - alert_delay) dont elles disposent.

    Renvoie un dict  abri -> {(l, c) 0-indexé : marge en minutes}.
    """
    resultat = {}
    for abri in abris:
        D = dernier_depart(rows, cols, feu, abri, pas_trajet, marge, horizon)
        resultat[abri] = {
            (l, c): D[l][c] - alert_delay
            for l in range(rows) for c in range(cols)
            if population[l][c] > 0 and D[l][c] >= alert_delay
        }
    return resultat


# ---------------------------------------------------------------------------
# 4. Placement des abris
# ---------------------------------------------------------------------------

def arrondir_dizaine_sup(x):
    return max(10, int(math.ceil(x / 10.0)) * 10)


def placer_abris(rows, cols, population, feu, n_abris, alert_delay,
                 pas_trajet, marge, horizon, distance_min=2,
                 bord_seulement=False, facteur_capacite=1.2,
                 interdites=()):
    """
    Heuristique gloutonne simple et explicable :

    1. Candidats = cellules « sûres » : feu[c] - marge >= horizon (l'abri tient
       jusqu'à la fin de l'horizon). S'il y en a moins que n_abris, on prend
       les cellules que le feu atteint le plus tard (avertissement affiché).
       Option : seulement les cellules du bord (sorties de la carte).
    2. À chaque tour, on choisit le candidat qui couvre le plus de population
       pas encore couverte (couverte = peut atteindre l'abri sans croiser le
       feu). À couverture égale, celui qui rapproche le plus les gens d'un
       abri (somme population x distance, comme une k-médiane), ce qui répartit
       les abris. Deux abris sont séparés d'au moins distance_min (Manhattan).
    3. Chaque cellule couverte est rattachée à l'abri le plus proche parmi ceux
       qu'elle peut atteindre à temps ; capacité = facteur_capacite x
       population rattachée, arrondie à la dizaine supérieure.
       facteur_capacite < 1 rend les capacités contraignantes.

    Renvoie (abris, capacites, infos) ; abris en coordonnées 1-indexées.
    """
    toutes = [(l + 1, c + 1) for l in range(rows) for c in range(cols)
              if (l + 1, c + 1) not in interdites]
    if bord_seulement:
        toutes = [(l, c) for (l, c) in toutes
                  if l in (1, rows) or c in (1, cols)]

    sures = [(l, c) for (l, c) in toutes if feu[l - 1][c - 1] - marge >= horizon]
    avertissements = []
    if len(sures) < n_abris:
        avertissements.append(
            f"Seulement {len(sures)} cellule(s) sûre(s) jusqu'à l'horizon ; "
            f"on complète avec les cellules que le feu atteint le plus tard.")
        sures = sorted(toutes, key=lambda p: -feu[p[0] - 1][p[1] - 1])
        sures = sures[:max(n_abris * 4, 10)]

    cov = couverture(rows, cols, population, feu, sures, alert_delay,
                     pas_trajet, marge, horizon)

    def distance(cellule0, abri1):
        """Manhattan entre une cellule 0-indexée et un abri 1-indexé."""
        return abs(cellule0[0] + 1 - abri1[0]) + abs(cellule0[1] + 1 - abri1[1])

    def cout_total(abris):
        """Somme population x distance à l'abri atteignable le plus proche."""
        total = 0
        for (l, c) in set().union(*(cov[a] for a in abris)):
            total += population[l][c] * min(distance((l, c), a)
                                            for a in abris if (l, c) in cov[a])
        return total

    choisis, deja_couvert = [], set()
    for _ in range(n_abris):
        meilleur, meilleur_score = None, None
        for cand in sures:
            if cand in choisis:
                continue
            if any(abs(cand[0] - a[0]) + abs(cand[1] - a[1]) < distance_min
                   for a in choisis):
                continue
            gain = sum(population[l][c] for (l, c) in cov[cand]
                       if (l, c) not in deja_couvert)
            # On maximise : d'abord la couverture, puis on minimise la distance,
            # puis on préfère l'abri que le feu atteint le plus tard.
            score = (gain, -cout_total(choisis + [cand]),
                     feu[cand[0] - 1][cand[1] - 1])
            if meilleur_score is None or score > meilleur_score:
                meilleur, meilleur_score = cand, score
        if meilleur is None:
            avertissements.append("Plus de candidat respectant distance_min.")
            break
        choisis.append(meilleur)
        deja_couvert |= set(cov[meilleur])

    # Rattachement à l'abri atteignable le plus proche, puis capacités
    rattache = {a: 0 for a in choisis}
    for (l, c) in deja_couvert:
        a = min((a for a in choisis if (l, c) in cov[a]),
                key=lambda a: (distance((l, c), a), -cov[a][(l, c)]))
        rattache[a] += population[l][c]
    capacites = [arrondir_dizaine_sup(facteur_capacite * rattache[a])
                 for a in choisis]

    infos = {"avertissements": avertissements, "population_rattachee": rattache}
    return choisis, capacites, infos


def bilan(rows, cols, population, feu, abris, capacites, alert_delay,
          pas_trajet, marge, horizon):
    """Résumé lisible : population totale, couverte, non couverte, capacité."""
    cov = couverture(rows, cols, population, feu, abris, alert_delay,
                     pas_trajet, marge, horizon)
    couvertes = set().union(*cov.values()) if cov else set()
    total = sum(map(sum, population))
    pop_couverte = sum(population[l][c] for (l, c) in couvertes)
    non_couvertes = [(l + 1, c + 1, population[l][c])
                     for l in range(rows) for c in range(cols)
                     if population[l][c] > 0 and (l, c) not in couvertes]
    return {
        "population_totale": total,
        "population_pouvant_atteindre_un_abri": pop_couverte,
        "capacite_totale": sum(capacites),
        # Borne supérieure simple du nombre d'évacués (ignore les capacités
        # des routes) : utile pour le vérificateur L4.
        "borne_sup_evacues": min(pop_couverte, sum(capacites)),
        "cellules_non_couvertes": non_couvertes,
        "par_abri": {a: sum(population[l][c] for (l, c) in cov[a])
                     for a in abris},
    }


# ---------------------------------------------------------------------------
# 5. Lecture / écriture du .dzn
# ---------------------------------------------------------------------------

def lire_dzn(chemin):
    """Lit un .dzn simple (entiers, tableaux 1D et 2D) dans un dict."""
    with open(chemin, encoding="utf-8") as f:
        texte = re.sub(r"%.*", "", f.read())  # retire les commentaires
    donnees = {}
    for nom, valeur in re.findall(r"(\w+)\s*=\s*(.*?);", texte, flags=re.S):
        valeur = valeur.strip()
        if valeur.startswith("[|"):
            lignes = valeur[2:-2].split("|")
            donnees[nom] = [[int(x) for x in l.split(",") if x.strip()]
                            for l in lignes if l.strip()]
        elif valeur.startswith("["):
            donnees[nom] = [int(x) for x in valeur[1:-1].split(",") if x.strip()]
        else:
            donnees[nom] = int(valeur)
    return donnees


def matrice_dzn(m):
    largeur = max(len(str(v)) for ligne in m for v in ligne)
    lignes = ["  " + ", ".join(f"{v:>{largeur}}" for v in ligne) + " |"
              for ligne in m]
    return "[|\n" + "\n".join(lignes) + "]"


def liste_dzn(v):
    return "[" + ", ".join(str(x) for x in v) + "]"


def ecrire_dzn(chemin, d, description_feu, description_abris):
    """Écrit le .dzn avec les mêmes champs et le même ordre que data.dzn."""
    texte = f"""% --- Grid ---
rows = {d['rows']};
cols = {d['cols']};

% --- Population per cell (people living in each cell) ---
population = {matrice_dzn(d['population'])};

% --- Shelters ---
% {description_abris}
n_shelters = {d['n_shelters']};
shelter_row      = {liste_dzn(d['shelter_row'])};
shelter_col      = {liste_dzn(d['shelter_col'])};
shelter_capacity = {liste_dzn(d['shelter_capacity'])};

% --- Fire arrival time per cell (minutes) ---
% {description_feu}
fire_arrival = {matrice_dzn(d['fire_arrival'])};

% --- Evacuation parameters ---
alert_delay      = {d['alert_delay']};    % minutes before people can start moving
travel_time_step = {d['travel_time_step']};    % minutes to move one cell (4-neighbour)
horizon          = {d['horizon']};   % planning horizon (minutes)
"""
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)


# ---------------------------------------------------------------------------
# 6. Figure (utile pour déboguer et pour le rapport)
# ---------------------------------------------------------------------------

def dessiner(chemin, d, ignitions, non_couvertes, titre=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    feu, pop = d["fire_arrival"], d["population"]
    rows, cols = d["rows"], d["cols"]
    fig, ax = plt.subplots(figsize=(1.1 * cols + 2, 1.1 * rows + 1))
    im = ax.imshow(feu, cmap="YlOrRd_r", vmin=0, vmax=d["horizon"] + 1)
    for l in range(rows):
        for c in range(cols):
            # texte blanc sur les cases foncées (feu précoce)
            couleur = "white" if feu[l][c] < 0.35 * d["horizon"] else "black"
            ax.text(c, l - 0.15, f"{feu[l][c]}′", ha="center", va="center",
                    fontsize=9, color=couleur)
            if pop[l][c]:
                ax.text(c, l + 0.22, f"{pop[l][c]} p", ha="center",
                        va="center", fontsize=7, color=couleur)
    for (l, c, _) in non_couvertes:
        ax.add_patch(plt.Rectangle((c - 1.5, l - 1.5), 1, 1, fill=False,
                                   hatch="///", edgecolor="#555", lw=0))
    for (l, c) in ignitions:
        ax.plot(c - 1, l - 1, marker="*", ms=22, color="black")
    for i, (l, c) in enumerate(zip(d["shelter_row"], d["shelter_col"])):
        ax.plot(c - 1, l - 1, marker="s", ms=26, mfc="none", mec="#1f5fbf",
                mew=3)
        ax.text(c - 1 + 0.42, l - 1 - 0.38, f"A{i+1}\n{d['shelter_capacity'][i]}",
                fontsize=7, color="#1f5fbf", ha="right", va="top")
    ax.set_xticks(range(cols), [str(c + 1) for c in range(cols)])
    ax.set_yticks(range(rows), [str(l + 1) for l in range(rows)])
    ax.set_xlabel("colonne")
    ax.set_ylabel("ligne (1 = nord)")
    ax.set_title(titre, fontsize=10)
    fig.colorbar(im, ax=ax, label="arrivée du feu (min)")
    fig.tight_layout()
    fig.savefig(chemin, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 7. Programme principal
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entree", help=".dzn de départ (grille + population + paramètres)")
    p.add_argument("--ignition", action="append", required=True,
                   help="point d'ignition 'ligne,col' (1-indexé) ; répétable")
    p.add_argument("--temps-base", type=float, default=10,
                   help="minutes pour que le feu traverse une cellule sans vent")
    p.add_argument("--vent", choices=list(VENT_POUSSE_VERS), default=None,
                   help="direction d'où vient le vent")
    p.add_argument("--force-vent", type=float, default=0.0,
                   help="0 = pas d'effet ; 0.5 = 1,5x plus vite sous le vent")
    p.add_argument("--voisinage", type=int, choices=[4, 8], default=4,
                   help="propagation du feu en 4 ou 8 voisins")
    p.add_argument("--n-abris", type=int, default=3)
    p.add_argument("--marge", type=int, default=0,
                   help="marge de sécurité (min) avant l'arrivée du feu")
    p.add_argument("--distance-min", type=int, default=2,
                   help="distance de Manhattan minimale entre deux abris")
    p.add_argument("--bord-seulement", action="store_true",
                   help="abris uniquement sur le bord de la grille")
    p.add_argument("--facteur-capacite", type=float, default=1.2)
    p.add_argument("--garder-abris", action="store_true",
                   help="ne pas replacer les abris, seulement recalculer le feu et faire le bilan")
    p.add_argument("--sortie", help=".dzn à écrire")
    p.add_argument("--figure", help="image PNG de l'instance")
    args = p.parse_args()

    d = lire_dzn(args.entree)
    rows, cols, horizon = d["rows"], d["cols"], d["horizon"]
    ignitions = [tuple(int(x) for x in s.split(",")) for s in args.ignition]

    d["fire_arrival"] = temps_arrivee_feu(
        rows, cols, ignitions, args.temps_base, args.vent, args.force_vent,
        args.voisinage, horizon=horizon)
    desc_feu = (f"Dijkstra (feu_abris.py) : ignition {ignitions} à t=0, "
                f"{args.temps_base:g} min/cellule sans vent, vent "
                f"{args.vent or 'aucun'} force {args.force_vent:g}, "
                f"{args.voisinage}-voisinage ; valeurs > horizon -> horizon+1.")

    if args.garder_abris:
        abris = list(zip(d["shelter_row"], d["shelter_col"]))
        capacites = d["shelter_capacity"]
        desc_abris = "Abris repris du fichier d'entrée."
    else:
        abris, capacites, infos = placer_abris(
            rows, cols, d["population"], d["fire_arrival"], args.n_abris,
            d["alert_delay"], d["travel_time_step"], args.marge, horizon,
            args.distance_min, args.bord_seulement, args.facteur_capacite,
            interdites=set(ignitions))
        for a in infos["avertissements"]:
            print("ATTENTION :", a)
        d["n_shelters"] = len(abris)
        d["shelter_row"] = [a[0] for a in abris]
        d["shelter_col"] = [a[1] for a in abris]
        d["shelter_capacity"] = capacites
        desc_abris = (f"Placement glouton (feu_abris.py) : marge {args.marge} min, "
                      f"distance min {args.distance_min}, capacité = "
                      f"{args.facteur_capacite:g} x population rattachée.")

    b = bilan(rows, cols, d["population"], d["fire_arrival"], abris, capacites,
              d["alert_delay"], d["travel_time_step"], args.marge, horizon)

    print("\nTemps d'arrivée du feu (min) :")
    for ligne in d["fire_arrival"]:
        print("  " + " ".join(f"{v:>3}" for v in ligne))
    print("\nAbris :")
    for a, cap in zip(abris, capacites):
        print(f"  {a}  feu à {d['fire_arrival'][a[0]-1][a[1]-1]:>3} min, "
              f"capacité {cap:>4}, population pouvant l'atteindre {b['par_abri'][a]}")
    print(f"\nPopulation totale            : {b['population_totale']}")
    print(f"Peut atteindre un abri       : {b['population_pouvant_atteindre_un_abri']}")
    print(f"Capacité totale des abris    : {b['capacite_totale']}")
    print(f"Borne sup. du nb d'évacués   : {b['borne_sup_evacues']}")
    if b["cellules_non_couvertes"]:
        print("Cellules piégées (ligne, col, pop) :", b["cellules_non_couvertes"])

    if args.sortie:
        ecrire_dzn(args.sortie, d, desc_feu, desc_abris)
        print(f"\n.dzn écrit : {args.sortie}")
    if args.figure:
        titre = (f"Ignition {ignitions}, vent {args.vent or 'aucun'} "
                 f"(force {args.force_vent:g}), marge {args.marge} min")
        dessiner(args.figure, d, ignitions, b["cellules_non_couvertes"], titre)
        print(f"Figure écrite : {args.figure}")


if __name__ == "__main__":
    main()
