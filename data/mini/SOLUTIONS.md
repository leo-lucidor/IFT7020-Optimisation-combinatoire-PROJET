# Mini-instances et solutions attendues (étape 10)

Trois grilles 2 × 5 (10 cellules) résolues à la main. Chaque instance suit le format commun
(`models/data.dzn`). Ses deux paramètres hors format sont dans `<nom>.params.dzn`.
Les valeurs ci-dessous sont vérifiées par `pytest scripts/test_modeles.py`.

Rappels (voir `models/README.md`) : pas k à l'instant `alert_delay + k·τ`, une case par pas,
cellule praticable si `t_k ≤ fire_arrival − safety_margin`, objectif lexicographique
(sauvés, puis makespan en pas).

Coordonnées (ligne, colonne), ligne 1 en haut.

---

## mini_01_libre : pas de congestion

```
population            feu (min)              abri : (2,5), capacité 100
 0 10  0  5  0         0 10 20 30 40          τ = 1 min, alerte 0, horizon 20 (K = 20)
 8  0  7  0  0        10 20 30 40 50          marge 0, capacité d'arc 100
```

- Distances à l'abri : (1,2) → 4, (1,4) → 2, (2,1) → 4, (2,3) → 2.
- Le feu avance de 10 min par case et les évacués d'1 min par case : personne n'est rattrapé.
- La capacité ne contraint rien. **Tout le monde est sauvé (30)**. Le makespan est la plus
  grande distance, soit **4 pas = 4 min**.

## mini_02_goulot : goulot d'étranglement

```
population            feu : jamais (13 = horizon + 1)
20  0  0  0  0         abri : (1,5), capacité 100
 0  0  0  0  0         τ = 1, alerte 0, horizon 12 (K = 12), marge 0, capacité d'arc 5
```

- 20 personnes doivent passer à 5 par pas et par arc.
- La grille est bipartie : tout chemin de (1,1) à (1,5) a une longueur paire. Le seul de
  longueur 4 est la rangée du haut. Tous les autres font au moins 6.
- Au pas 5, seul l'arc (1,4)→(1,5) a pu livrer des personnes (aux pas 4 et 5), donc au plus
  10. Le makespan est d'au moins 6.
- 6 est atteint : 5 personnes partent par le haut aux pas 0, 1 et 2 (arrivées 4, 5, 6).
  5 autres descendent tout de suite et suivent la rangée du bas jusqu'à (2,5)→(1,5)
  (arrivée 6). Ce chemin n'a aucun arc en commun avec la rangée du haut.
- **20 sauvés, makespan 6 pas = 6 min.**
- Formulation B : il faut que ce chemin par le bas fasse partie des candidats. Avec `-k 20`,
  B trouve 6. Avec 10 candidats, il n'y est pas et B trouve 7. C'est un bon exemple de l'effet
  de k à montrer dans le rapport.

## mini_03_piege : cellule piégée, abri trop petit, marge et pas de 4 min

```
population            feu (min)              abri : (2,5), capacité 25
 6  0 12  0  0         0 10 20 30 40          τ = 4 min, alerte 5 min, horizon 60 (K = 13)
 0 15  0  4  0        10 20 30 40 50          marge 2 min, capacité d'arc 10
```

- Dernier pas praticable (`5 + 4k ≤ feu − 2`) : feu 0 → aucun, feu 10 → 0, feu 20 → 3,
  feu 30 → 5, feu 40 → 8, feu 50 → 10.
- (1,1) n'est jamais praticable : **6 personnes piégées**.
- Les 31 autres peuvent toutes atteindre l'abri à temps, mais l'abri n'en prend que 25 :
  **25 sauvés, 12 non évacués**.
- Makespan : il faut 3 pas depuis (2,2) et (1,3). Au pas 3, l'abri peut avoir reçu au plus
  4 personnes (celles de (2,4), arrivées au pas 1), plus 10 par (2,4)→(2,5), plus 10 par
  (1,5)→(2,5), soit 24 < 25. Le makespan vaut donc au moins 4.
- 4 est atteint : 10 personnes de (1,3) passent par le haut (départ 0, arrivée 3) et 10 de
  (2,2) par le bas (départ 0, arrivée 3). Il reste alors 1 place : une personne de plus de (2,2) part au pas 1 (arrivée 4).
  (2,2) est encore praticable au pas 1.
- **25 sauvés, makespan 4 pas = 5 + 4 × 4 = 21 min.**
