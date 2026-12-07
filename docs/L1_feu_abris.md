# L1 – Temps d'arrivée du feu (Dijkstra) et placement des abris

Script : `scripts/feu_abris.py` · Tests : `pytest scripts/test_feu_abris.py`

## Ce que fait le script

Il prend un `.dzn` au format de `data/data.dzn` (grille, population, paramètres d'évacuation) et :

1. **recalcule `fire_arrival`** par un Dijkstra multi-source depuis les points d'ignition. Le temps
   pour que le feu passe d'une case à sa voisine vaut `temps_base / (1 + force_vent × cos θ)`, arrondi
   à l'entier (θ = écart entre la direction du pas et celle du vent). Les diagonales (option
   `--voisinage 8`) comptent √2. Une matrice `combustible` optionnelle (0 = lac, route…) bloque le feu ;
   pour l'instant elle n'est accessible que depuis Python ;
2. **place les abris** avec un glouton : il couvre d'abord le plus de population possible, puis
   minimise la distance moyenne aux abris (type k-médiane). Les capacités valent
   `facteur × population rattachée` ;
3. **fait le bilan** : population qui peut atteindre un abri sans croiser le feu, cellules piégées, et
   **borne supérieure du nombre d'évacués** (min(population couverte, capacité totale)). Cette borne
   peut servir au vérificateur L4 ;
4. **réécrit le `.dzn` avec exactement les mêmes champs**. MiniZinc refuse les identifiants non
   déclarés dans le modèle : il ne faut donc rien ajouter au `.dzn` sans prévenir L2/L3.

Avec `--vent` absent, `--temps-base 10` et l'ignition (2,2), on retrouve exactement la matrice
`fire_arrival` du `.dzn` d'exemple (`scripts/test_data/data_exemple.dzn`, testé).

Le script accepte n'importe quel `.dzn` au même format : il se branche directement derrière le
générateur de grille.

## Exemples

```bash
# bilan des abris déjà présents dans data.dzn
python scripts/feu_abris.py scripts/test_data/data_exemple.dzn --ignition 2,2 --garder-abris

# nouvelle instance : vent d'ouest, marge 4 min, 3 abris
python scripts/feu_abris.py scripts/test_data/data_exemple.dzn --ignition 2,2 --vent O --force-vent 0.5 \
    --marge 4 --n-abris 3 --sortie data/instances/exemple_vent-O.dzn --figure results/L1/instance_vent_O.png
```

Options utiles : `--ignition` répétable (plusieurs foyers), `--bord-seulement` (abris = sorties de
la carte), `--facteur-capacite 0.9` (capacités contraignantes), `--distance-min`.

## Conventions à valider avec L2 / L3

| Point | Choix actuel |
|---|---|
| Coordonnées | 1-indexées, ligne 1 = nord |
| Temps | minutes, entiers |
| Feu jamais atteint dans l'horizon | `horizon + 1` |
| Vent | direction **d'où** il vient (« O » pousse le feu vers l'est) |
| Cellule praticable à t | `t <= fire_arrival − marge` |
| Abri | atteint avant `min(horizon, fire_arrival_abri − marge)` ⇒ personnes sauvées |
| Déplacements des évacués | 4-voisinage, `travel_time_step` par pas |

## Points relevés sur le `.dzn` d'exemple

- Les abris (6,2) et (1,6) sont atteints par le feu à 40 et 50 min, avant l'horizon (80). C'est
  cohérent seulement si un abri est une **sortie** (une fois arrivé, on est sauvé). Sinon il faut des
  abris avec `fire_arrival > horizon`.
- Population totale 540, capacité totale 470, et la case d'ignition (2,2) (30 personnes) est piégée.
  On évacue donc au plus 470 personnes, même sans congestion.
- Sur cette grille 6×6, le feu atteint toutes les cases avant 80 min : aucune case n'est sûre
  jusqu'à l'horizon. Le script prend alors les cases que le feu atteint le plus tard, et affiche un
  avertissement.

Figures des trois scénarios d'exemple : `results/L1/`.
