# Modèles MiniZinc (lots L2 et L3)

| Fichier | Formulation |
|---|---|
| `formulation_A/flot_etendu.mzn` | A : flot dans un réseau étendu dans le temps |
| `formulation_B/affectation.mzn` | B : affectation (chemin précalculé) et ordonnancement (cumulative par arc) |
| `../scripts/chemins_B.py` | Prétraitement de B : paquets, k chemins candidats, dernier départ |
| `../scripts/resoudre.py` | Lance A ou B et affiche le résultat en JSON |
| `../scripts/test_modeles.py` | Tests sur les mini-instances (`data/mini/`) |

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
modèles. Sur le 6×6 d'exemple, CP-SAT avec nos annotations ne trouve pas mieux que 407
sauvés en 60 s, alors qu'en recherche libre il prouve l'optimum en 1 s.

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

B ajoute `"paquets":[[[l,c], taille, chemin, départ], ...]`. Le vérificateur (L4) peut
rejouer `mouvements` et `arrivees`. `scripts/test_modeles.py` (fonction `rejouer`) en fait
déjà un contrôle minimal.

## Formulation A en bref

Variables `occ[c,k]` (présents), `wait[c,k]`, `x[a,k]` (flot sur l'arc a pendant le pas k),
`s[j,k]` (entrées dans l'abri j) et `drop[c,k]` (non évacués).

- Conservation à chaque nœud (c,k), capacité des arcs et des abris.
- **Prétraitement** : `early[c]` et `late[c]` (relaxations de Bellman-Ford dans le modèle)
  donnent la fenêtre où quelqu'un peut utilement être en c. Les variables hors fenêtre
  sont fixées à 0.
- **Contrainte redondante** : les sorties cumulées d'une cellule ne dépassent pas ses
  entrées cumulées. Sans elle, Chuffed ne prouve pas l'optimum de `mini_03`.
- **Renoncer** (`drop`) n'est permis qu'au pas 0 ou au dernier pas utile de la cellule. Ça
  brise une symétrie et garantit qu'une recherche gloutonne trouve toujours une solution.

## Formulation B en bref

En Python : la population de chaque cellule est découpée en paquets de taille au plus
`arc_capacity`. Pour chaque (cellule, abri), on garde les k plus courts chemins praticables,
avec leur **dernier départ**, `min(K − L, min_i last_safe[v_i] − i)`.

Dans MiniZinc : `route[g]` (0 = non évacué) et `dep[g]`.

- Le passage avant le feu se réduit à `dep[g] ≤ dernier_départ[route[g]]`.
- Une **cumulative par arc** gère la congestion : tâche de durée 1 qui commence à
  `dep + décalage`, avec une demande égale à la taille du paquet si ce chemin est choisi.
- Capacité des abris et bris de symétrie entre paquets identiques.

Différences avec A, à discuter dans le rapport : un paquet ne s'arrête pas en route, et
seuls k chemins sont permis. B vaut donc au mieux A (exemple : `mini_02` avec k = 10).

## Premiers temps de calcul (machine de développement, limite 60 s)

| Instance | A Chuffed | A CP-SAT | B Chuffed | B CP-SAT (k = 5) |
|---|---|---|---|---|
| mini_01 à mini_03 | optimum < 2 s | optimum < 1 s | optimum < 1 s | optimum < 1 s |
| `models/data.dzn` 6×6 + `params_defaut` | 401 sauvés (pas prouvé) | **470 sauvés, 6 pas, prouvé en 1 s** | 470, 6 pas (pas prouvé) | 470, 6 pas (pas prouvé) |

Pistes pour l'étape 13 : meilleure stratégie de recherche de A pour Chuffed, bornes plus
serrées dans B, bris de symétrie entre chemins.
