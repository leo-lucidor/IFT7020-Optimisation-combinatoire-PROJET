# Modèles MiniZinc (lots L2 et L3)

| Fichier | Formulation |
|---|---|
| `formulation_A/flot_etendu.mzn` | A : flot dans un réseau étendu dans le temps (v2, phase 2) |
| `formulation_B/affectation.mzn` | B : affectation (chemin précalculé) et ordonnancement (cumulative par arc) (v2) |
| `formulation_A/flot_etendu_v1.mzn`, `formulation_B/affectation_v1.mzn` | Versions de la phase 1, gardées comme base de comparaison (`A1`, `B1`) |
| `../scripts/chemins_B.py` | Prétraitement de B : paquets, k chemins candidats, dernier départ, tâches par arc |
| `../scripts/resoudre.py` | Lance A, B, A1, B1 ou AL (A en deux phases lexicographiques) et affiche le résultat en JSON |
| `../scripts/lns_B.py` | Recherche à grand voisinage OR-Tools CP-SAT sur la formulation B (étape 14) |
| `../scripts/lancer_lot.py` | Lancement en lot instance × configuration × solveur → CSV (étape 16) |
| `../scripts/analyser_lot.py` | Synthèse d'un CSV de lot : tableau Markdown, taille de rupture, figures |
| `../scripts/visualiser.py` | Carte, instantanés, courbe des sauvés et animation d'un plan (étape 15) |
| `../scripts/test_modeles.py` | Tests sur les mini-instances (`data/mini/`) |
| `../scripts/verificateur.py` | Vérificateur indépendant des solutions (L4) |
| `../scripts/generer_instance.py` | Génère une instance (`grid/model.mzn`, résolution k) et ses paramètres |

Résultats et analyse de la phase 2 : `results/phase2/PHASE2.md`.

## Lancer

```bash
# Formulation A
minizinc --solver chuffed models/formulation_A/flot_etendu.mzn \
         data/mini/mini_03_piege.dzn data/mini/mini_03_piege.params.dzn

# Formulation B (deux étapes)
python scripts/chemins_B.py data/mini/mini_03_piege.dzn data/mini/mini_03_piege.params.dzn \
       -o /tmp/chemins.dzn -k 5
minizinc --solver chuffed models/formulation_B/affectation.mzn \
         data/mini/mini_03_piege.dzn data/mini/mini_03_piege.params.dzn /tmp/chemins.dzn

# Plus simple : le script fait tout et renvoie du JSON
python scripts/resoudre.py B models/data.dzn data/params_defaut.dzn --solveur cp-sat --temps 300

# Tests
pytest scripts/test_modeles.py -v
```

`resoudre.py` lance CP-SAT en recherche libre (`-f`) et Chuffed avec les annotations des
modèles (option `--libre oui|non` pour changer). Sur le 6×6 d'exemple, CP-SAT avec les
annotations v1 ne trouve pas mieux que 407 sauvés en 60 s, alors qu'en recherche libre il
prouve l'optimum en 1 s. Toutes les mesures sont faites sur un seul fil (`-p 1`).

```bash
# Variantes et options des modèles (paramètres « opt » : absents = modèle complet)
python scripts/resoudre.py A1 inst.dzn par.dzn --solveur cp-sat          # version phase 1
python scripts/resoudre.py A inst.dzn par.dzn -D redondante=false -D recherche=0
python scripts/resoudre.py AL inst.dzn par.dzn --solveur highs --temps 120  # deux phases
python scripts/lns_B.py inst.dzn par.dzn --temps 120 -v                    # LNS sur B
```

| Option (`-D`) | Modèle | Effet |
|---|---|---|
| `redondante=false` | A, B | retire les contraintes redondantes (A : sorties cumulées ≤ entrées ; B : cumulatives des abris et des départs) |
| `anti_echange=false` | A | permet les allers-retours simultanés sur un arc |
| `recherche=0` / `2` | A | annotations de la v1 / aucune annotation (défaut 1 : glouton pas par pas) |
| `recherche=1` / `3` / `2` | B | paquets urgents d'abord / proches d'un abri d'abord / aucune (défaut 0 : ordre des cellules) |
| `objectif=1` / `2` | A | max sauvés seulement / première solution réalisable (utilisés par AL) |
| `mk_max=T`, `sauves_min=S` | A | personne n'entre dans un abri après le pas T / au moins S sauvés (utilisés par AL) |

## Paramètres hors format

Le format commun (`models/data.dzn`) ne donne ni la marge de sécurité ni la capacité des
routes. En attendant une décision d'équipe, elles sont dans un second fichier passé à
MiniZinc :

```
safety_margin = 4;   % minutes
arc_capacity  = 20;  % personnes par pas de temps et par arc orienté
```

`data/params_defaut.dzn` sert pour les instances générées. Chaque mini-instance a son
propre `.params.dzn`.

## Conventions communes à A et B

- **Temps** : pas k = 0..K, avec `K = (horizon − alert_delay) div travel_time_step`.
  Le pas k correspond à l'instant `t_k = alert_delay + k · travel_time_step` minutes.
- **Déplacement** : une cellule voisine (4-voisinage) par pas. Cellule d'indice
  `(ligne − 1) · cols + colonne`, ligne 1 en haut.
- **Feu** : la cellule c est praticable au pas k si `t_k ≤ fire_arrival[c] − safety_margin`
  (même convention que `scripts/feu_abris.py`).
- **Abri** : une personne est sauvée dès qu'elle entre dans la cellule d'un abri encore
  praticable, dans la limite de `shelter_capacity`. On peut traverser la cellule d'un abri
  sans s'y arrêter.
- **Capacité** : au plus `arc_capacity` personnes par arc orienté et par pas.
- **Objectif** : maximiser `sauves · (K + 1) − makespan`, où `makespan` est le pas de la
  dernière entrée dans un abri (0 si personne). Comme `makespan ≤ K`, c'est exactement
  l'ordre lexicographique : d'abord les sauvés, ensuite le makespan.

## Sortie (identique pour A et B)

Une ligne JSON par solution :

```json
{"modele":"A","sauves":25,"perdus":12,"population":37,"makespan_pas":4,"makespan_min":21,"K":13,
 "mouvements":[[0,[1,3],[1,4],10], ...],   // [pas, départ [l,c], arrivée [l,c], nb]
 "arrivees":[[3,1,20],[4,1,5]]}            // [pas, abri, nb]
```

B ajoute `"paquets":[[[l,c], taille, chemin, départ], ...]`.

## Générer une instance

```bash
python scripts/generer_instance.py -k 9 -o data/instances            # 8×8 (grossière)
python scripts/generer_instance.py -k 3 --vent W --vitesse 2 -o data/instances   # 24×24
python scripts/test_bout_en_bout.py --k 9 --vents NW,W,S --temps 60  # générer + A/B + vérifier
```

Le pas de temps n'est plus fixé : `grid/model.mzn` le calcule comme le temps de
traversée d'une cellule à `EVAC_SPEED_KMH` (24·k chaînes ; k=9 → 27 min, k=3 → 9 min,
k=1 → 3 min à 10 km/h). L'horizon d'évacuation (`EVAC_HORIZON_H`, 12 h) est distinct
de la simulation du feu (T · PERIOD_HOURS = 24 h) : les personnes que le feu atteint
pendant la simulation doivent être à l'abri avant la fin de l'horizon. `arc_capacity`
vaut ceil(population / 40), comme en phase 1. **Ces trois valeurs sont provisoires** et
sont à justifier dans le rapport.

Ordre de grandeur (CP-SAT, 60 s) : k=9 (K = 26) est résolu par A et B ; k=3 (24×24,
K = 79) ne donne encore rien en 60 s.

## Vérifier une solution (L4)

`scripts/verificateur.py` relit l'instance et la solution JSON, sans rien réutiliser des
modèles ni des autres scripts, et contrôle : format, adjacence, passage dans le feu
(départ, arrivée, entrée dans l'abri), capacités d'arcs (mouvements identiques additionnés)
et d'abris, conservation (plan rejoué pas à pas) et objectif (sauves, perdus, makespan,
K, `sauves·(K+1) − makespan`). Il donne aussi une borne supérieure des sauvés (capacités
d'arcs ignorées) pour mesurer l'écart.

```bash
python scripts/resoudre.py A inst.dzn par.dzn > sol.json
python scripts/verificateur.py inst.dzn par.dzn sol.json          # code 0 si valide, 1 sinon
python scripts/resoudre.py B inst.dzn par.dzn | python scripts/verificateur.py inst.dzn par.dzn - --json
pytest scripts/test_verificateur.py -v                            # sans MiniZinc
```

Depuis Python : `verificateur.verifier_fichiers(inst, par, sol_dict)` renvoie
`{"valide", "erreurs", "avertissements", "recalcule"}`. `test_modeles.rejouer` l'appelle
pour chaque solution des tests.

## Formulation A en bref

Variables `occ[c,k]` (présents), `wait[c,k]`, `x[c,d,k]` (flot de c vers son voisin dans la
direction d pendant le pas k), `s[j,k]` (entrées dans l'abri j) et `drop[c,k]` (non évacués).

- Conservation à chaque nœud (c,k), capacité des arcs et des abris.
- **Prétraitement** : `early[c]` et `late[c]` (relaxations de Bellman-Ford arrêtées au
  point fixe) donnent la fenêtre où quelqu'un peut utilement être en c. Les variables hors
  fenêtre sont fixées à 0.
- **Bornes** (v2) : `ub_occ[c,k]` = population de départ + entrées maximales par les arcs
  utilisables jusque-là ; borne des sauvés (population d'où un abri est atteignable) ;
  borne inférieure du makespan.
- **Contrainte redondante** : les sorties cumulées d'une cellule ne dépassent pas ses
  entrées cumulées. Sans elle, Chuffed ne prouve pas l'optimum de `mini_03`. En v2, elle
  passe par des variables cumulées (O(N·K) termes au lieu de O(N·K²)).
- **Renoncer** (`drop`) n'est permis qu'au pas 0 ou au dernier pas utile de la cellule. Ça
  brise une symétrie et garantit qu'une recherche gloutonne trouve toujours une solution.
- **Anti-échange** (v2) : pas de flot simultané sur un arc et son arc inverse.
- **Recherche** (v2) : glouton pas par pas (abris, arcs qui descendent vers un abri au max,
  autres arcs à 0). Tout le pas k est décidé avant le pas k+1 : la première descente est
  sans échec. Avec l'ancienne stratégie, Chuffed ne trouvait aucune solution dès le 8×8.
- **AL, deux phases** (`resoudre.py AL`) : sans le makespan, A est un flot maximal dans
  un réseau étendu dans le temps (matrice totalement unimodulaire, la relaxation linéaire
  est entière). Phase 1 : max sauvés (`objectif=1`). Phase 2 : dichotomie sur le plus
  petit T tel qu'on sauve encore S* personnes (`objectif=2`, `mk_max=T`,
  `sauves_min=S*`) ; `mk_max` raccourcit `late` des abris, donc réduit le réseau. Avec
  HiGHS (solveur PLNE fourni avec MiniZinc), c'est la méthode qui prouve l'optimum le plus
  loin : jusqu'au 12×12 et au 18×18 NW (voir `results/phase2/PHASE2.md`).

## Formulation B en bref

En Python : la population de chaque cellule est découpée en paquets de taille au plus
`arc_capacity`. Pour chaque (cellule, abri), on garde les k plus courts chemins praticables,
avec leur **dernier départ**, `min(K − L, min_i last_safe[v_i] − i)`. En v2, les tâches
(paquet, arc d'un chemin candidat) sont aussi regroupées par arc (`arc_first`, `arc_count`).

Dans MiniZinc : `route[g]` (0 = non évacué) et `dep[g]`.

- Le passage avant le feu se réduit à `dep[g] ≤ dernier_départ[route[g]]`.
- Une **cumulative par arc** gère la congestion : tâche de durée 1 qui commence à
  `dep + décalage`, avec une demande égale à la taille du paquet si ce chemin est choisi.
- Capacité des abris et bris de symétrie entre paquets identiques.
- v2 : redondantes (au plus deg·arc_capacity entrées par pas dans un abri et départs
  par pas depuis une cellule), bornes de `dep`, des sauvés et du makespan.

Différences avec A, à discuter dans le rapport : un paquet ne s'arrête pas en route, et
seuls k chemins sont permis. B vaut donc au mieux A (exemple : `mini_02` avec k = 10).

**LNS** (`scripts/lns_B.py`) : même modèle écrit avec l'API Python de CP-SAT (intervalles
optionnels + `AddCumulative`). Solution initiale gloutonne, puis sous-problèmes où l'on
fixe tous les paquets sauf un voisinage (aléatoire, zone, abri, paquets arrivés au
makespan), 3 s chacun, taille adaptative. `--mode direct` résout le même modèle d'un
bloc (référence).

## Premiers temps de calcul de la phase 1 (machine de développement, limite 60 s)

Résultats de la phase 2 (v2, passage à l'échelle, ablation) : `results/phase2/PHASE2.md`.

| Instance | A Chuffed | A CP-SAT | B Chuffed | B CP-SAT (k = 5) |
|---|---|---|---|---|
| mini_01 à mini_03 | optimum < 2 s | optimum < 1 s | optimum < 1 s | optimum < 1 s |
| `models/data.dzn` 6×6 + `params_defaut` | 401 sauvés (pas prouvé) | **470 sauvés, 6 pas, prouvé en 1 s** | 470, 6 pas (pas prouvé) | 470, 6 pas (pas prouvé) |

Pistes pour l'étape 13 : meilleure stratégie de recherche de A pour Chuffed, bornes plus
serrées dans B, bris de symétrie entre chemins.
