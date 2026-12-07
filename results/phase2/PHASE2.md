# Phase 2 – Consolidation des modèles (étapes 12 à 16)

Machine : conteneur 4 cœurs, 15 Go. MiniZinc 2.9.3, Chuffed 0.13.2, OR-Tools CP-SAT 9.12
(via MiniZinc) et 9.15 (API Python), HiGHS 1.9.0. **Chaque lancement est sur un seul fil**
(3 lancements en parallèle). Une seule graine par lancement : les écarts de quelques secondes
ne sont pas significatifs. Toutes les solutions trouvées (199 lancements) passent le
vérificateur indépendant.

| Fichier | Contenu |
|---|---|
| `passage_echelle.csv` | Étape 12 : 12 instances (k = 9, 8, 6, 4, 3, 2, soit 8×8 à 36×36 ; vents NW et S ; vitesse 2), 115 lancements de 120 s |
| `ablation.csv` | Étape 13 : 4 instances (8×8, 12×12), 84 lancements de 60 s |
| `figures/*_synthese.md` | Tableaux complets produits par `scripts/analyser_lot.py` |
| `figures/*_qualite.png`, `*_temps.png` | Écart des sauvés et temps jusqu'à la meilleure solution en fonction de N |
| `figures/plan_12x12_NW_*.png` | Plans visualisés (`scripts/visualiser.py`) : carte, instantanés, courbes comparées |
| `instances/` | Les instances (générées par `scripts/generer_instance.py`) |

Méthodes : **A**, **B** = modèles v2 ; **A1**, **B1** = modèles de la phase 1 ; **AL** = A en
deux phases (max sauvés, puis dichotomie sur le makespan) ; **LNS** = recherche à grand
voisinage OR-Tools sur B (`scripts/lns_B.py`). Les détails des modèles sont dans
`models/README.md`.

## 1. Où ça casse (étape 12)

Meilleur résultat par taille (sauvés / makespan en pas ; **gras** = optimum prouvé ;
borne = borne supérieure des sauvés, capacités d'arcs ignorées ; entre parenthèses, temps
jusqu'à la meilleure solution). Instances NW, plus 18×18 S qui se comporte autrement ; le
tableau complet (12 instances, 12 méthodes) est dans `figures/passage_echelle_synthese.md`.

| Grille (N, K) | A CP-SAT | A Chuffed | AL HiGHS | B CP-SAT | LNS | borne |
|---|---|---|---|---|---|---|
| 8×8 NW (64, 26) | **24 945 / 8** (27 s) | 24 945 / 10 | **24 945 / 8** (3 s) | 24 113 / 8 | 24 113 / 8 (1 s) | 24 945 |
| 9×9 NW (81, 29) | 20 055 / 11 | 19 524 / 29 | **20 055 / 7** (5 s) | 19 859 / 8 | 19 859 / 8 (9 s) | 20 055 |
| 12×12 NW (144, 39) | 18 820 / 39 | 19 405 / 39 | **19 500 / 6** (17 s) | 19 067 / 7 | 19 067 / 7 (6 s) | 19 500 |
| 18×18 NW (324, 59) | — | — | **10 257 / 6** (96 s) | 10 212 / 8 | 10 212 / 8 (12 s) | 10 257 |
| 18×18 S (324, 59) | — | — | 9 990 / 59 | 9 950 / 9 | 9 950 / 9 (28 s) | 9 990 |
| 24×24 NW (576, 79) | — | — | 6 613 / 78 | **6 858** / 8 | 6 858 / 7 (82 s) | 6 858 |
| 36×36 NW (1 296, 119) | — | — | — | **4 308** / 8 | 4 308 / 8 (91 s) | 4 308 |

(B et LNS atteignent la borne des sauvés en 24×24 et 36×36 : le premier critère est donc
optimal, seul le makespan n'est pas prouvé.)

**Taille de rupture** (plus grande grille où la méthode trouve une solution sur les deux
instances, 120 s) :

| Méthode | solution | optimum prouvé | compilation à cette taille |
|---|---|---|---|
| A1 Chuffed / CP-SAT | — / 9×9 | — / 8×8 | 33 s (12×12), > 120 s (18×18) |
| A Chuffed | 12×12 (mauvaise qualité) | — | 3 s (12×12) |
| A CP-SAT | 9×9 | 8×8 | 13 s (18×18), 69 s (24×24) |
| AL CP-SAT | 9×9 | 9×9 (et 12×12 S) | — |
| AL HiGHS | 24×24 (dégradé) | 12×12 (et 18×18 NW) | 30 s par appel en 18×18 |
| B1 Chuffed / CP-SAT | 18×18 | — | 46 s (18×18) |
| B Chuffed / CP-SAT | 36×36 | — | 1,7 s (36×36) |
| LNS | 36×36 | — | 0,1 s |

Ce qui casse, dans l'ordre :

1. **La compilation de A**, avant toute résolution. La v1 coûtait O(N³) à la compilation
   (358 s pour 18×18). La v2 la ramène à 8 s seule (13 s sous charge), mais le modèle reste
   en O(N·K) variables avec K qui croît comme la racine de N : 408 000 variables en 24×24,
   1,4 million en 36×36 (≈ 3 Go pour MiniZinc, autant pour le solveur).
2. **La preuve du makespan**. L'objectif agrégé `sauves·(K+1) − makespan` est mal géré
   par CP-SAT sur un fil : en 12×12, A CP-SAT trouve des plans où tout le monde arrive
   au dernier pas (makespan 39, voir `figures/plan_12x12_NW_courbe.png`).
3. **B ne casse pas en taille** (le nombre de paquets reste ≈ 40 + nombre de cellules
   peuplées, et la compilation reste sous 2 s), mais elle **perd 0,4 à 3,5 % de sauvés**
   par rapport à A sur les petites grilles : un paquet ne s'arrête pas en route et n'a que
   k chemins. Passer à k = 10 ne change rien (ablation) : c'est l'absence d'attente qui coûte.

## 2. Ce qu'apporte chaque amélioration (étape 13)

60 s, grilles 8×8 et 12×12. Lecture : valeur obtenue avec la version complète → sans
l'élément.

**Formulation A**

- **Compilation** (voisins par direction, point fixe) : 33 s → 3,4 s en 12×12, 358 s → 8 s
  en 18×18. C'est le gain le plus important : sans lui, rien n'est possible au-delà du 12×12.
- **Stratégie de recherche gloutonne pas par pas** : *indispensable pour Chuffed*. Avec
  l'ancienne stratégie (`recherche=0`), Chuffed ne trouve **aucune** solution en 60 s sur
  aucune des quatre instances ; avec la nouvelle, il trouve 24 945 / 10 en 5 s sur le 8×8.
  Diagnostic : les arcs « qui ne descendent pas » étaient décidés à la fin, donc la
  population des pas suivants n'était pas fixée et la descente gloutonne échouait ; en plus,
  Chuffed créait 3,6 à 10 millions de littéraux pour des domaines de 0 à 891.
- **Contrainte redondante** (sorties cumulées ≤ entrées) : utile pour Chuffed
  (12×12 NW : 19 399 → rien), **nuisible pour CP-SAT** (12×12 NW : 17 463 / 39 → 19 500 / 9).
- **Anti-échange** : neutre pour Chuffed, **nuisible pour CP-SAT** (sans elle, CP-SAT prouve
  l'optimum de 8×8 S et 12×12 S, ce qu'il ne fait pas avec).
- **Deux phases (AL)** : sans le makespan, A est un flot maximal dans un réseau étendu dans
  le temps (matrice totalement unimodulaire) ; la phase 1 est donc facile pour un solveur
  linéaire. Avec HiGHS, AL prouve l'optimum jusqu'en 12×12 (et 18×18 NW) en 3 à 96 s, là où
  A en un seul bloc ne prouve que le 8×8.

**Formulation B**

- **Compilation** (tâches regroupées par arc en Python) : 12 s → 0,2 s en 12×12,
  46 s → 0,3 s en 18×18. Les valeurs trouvées sont les mêmes qu'avec B1 à temps égal, mais
  B1 n'a plus le temps de chercher dès 18×18.
- **Cumulatives redondantes** (abris, départs) : aucun effet mesurable.
- **Ordre des paquets** pour Chuffed : l'ordre des cellules (v1, gardé par défaut) est le
  meilleur ; « urgents d'abord » perd jusqu'à 2 % de sauvés.

**Pour la phase 3** : lancer A avec CP-SAT avec `-D redondante=false -D anti_echange=false`
(non fait ici pour garder une campagne homogène ; à décider en équipe, voir la section 5).

## 3. Recherche à grand voisinage (étape 14)

`scripts/lns_B.py` : solution gloutonne, puis sous-problèmes CP-SAT de 3 s où tous les
paquets sont fixés sauf un voisinage (aléatoire, zone, abri, paquets arrivés au makespan),
taille adaptative.

- Elle atteint la meilleure valeur de B **beaucoup plus tôt** que CP-SAT sur le modèle
  MiniZinc : 1 s contre 11 à 17 s en 8×8, 6 s contre 17 s en 12×12 NW, 12 s contre 14 s en
  18×18 NW. Le même modèle CP-SAT résolu d'un bloc (`mode=direct`) atteint les mêmes valeurs
  mais seulement en fin de temps (60 s).
- En 24×24 et 36×36, elle atteint la borne des sauvés avec un makespan de 7 à 8 pas.
- Limite : elle optimise B, donc elle hérite de son écart à A (pas d'attente en route).

## 4. Visualisation et lancement en lot (étapes 15 et 16)

```bash
# lancer une campagne (reprise automatique si on relance la même commande)
python scripts/lancer_lot.py --instances "results/phase2/instances/grille_12x12_*[0-9].dzn" \
    --configs "A,AL,B,LNS" --solveurs chuffed,cp-sat,highs --temps 300 -j 3 --csv results/lot.csv
# tableaux et figures
python scripts/analyser_lot.py results/lot.csv -o results/figures
# visualiser un plan (solutions brutes dans results/raw/)
python scripts/visualiser.py inst.dzn inst.params.dzn sol.json -o results/figures/plan --gif
```

Campagnes de ce dossier : `scripts/lancer_lot.py` avec `--configs A,B,LNS --solveurs
chuffed,cp-sat`, puis `A,AL` avec `highs`, `AL` avec `cp-sat`, `A1,B1` (jusqu'au 18×18 NW)
et la grille 36×36 seule ; temps limite 120 s (60 s pour l'ablation).

## 5. Limites et décisions à prendre

- **Une seule graine** et un seul fil : à refaire avec plusieurs graines en phase 3 (option
  `--graines 0,1,2`). CP-SAT est conçu pour plusieurs fils (`-p 4`) ; le comparer à Chuffed
  sur un fil le désavantage.
- **HiGHS** n'est pas dans le plan initial (Chuffed et CP-SAT). Il est fourni avec MiniZinc
  et c'est lui qui donne les optimums de référence au-delà du 8×8 : à valider en équipe.
- Les options de A pour CP-SAT (section 2) : garder le modèle tel quel pour tous les
  solveurs, ou une configuration par solveur.
- Les instances générées ont `arc_capacity = population / 40` et des abris à 70 % de la
  population menacée : le premier critère est presque toujours la capacité des abris, et la
  difficulté vient surtout du makespan. Faire varier ces paramètres en phase 3 (étape 17).
- Grilles plus fines que 24×24 : seule B (et la LNS) passe. Pour A, il faudrait agréger les
  pas de temps ou restreindre la zone (risque déjà noté dans le plan).
