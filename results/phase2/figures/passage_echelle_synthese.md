# Passage à l'échelle (étape 12), 120 s, 1 fil

Cellule : sauvés / makespan en pas (temps jusqu'à la meilleure solution). **Gras** : optimum prouvé. « — » : aucune solution dans le temps limite. Borne : borne supérieure des sauvés (capacités d'arcs ignorées).

| Instance | N | K | borne | A / chuffed | A / cp-sat | A / highs | A1 / chuffed | A1 / cp-sat | AL / cp-sat | AL / highs | B / chuffed | B / cp-sat | B1 / chuffed | B1 / cp-sat | LNS / cp-sat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grille_8x8_NW_v2 | 64 | 26 | 24945 | 24945 / 10 (5 s) | **24945 / 8 (27 s)** | **24945 / 8 (39 s)** | — | **24945 / 8 (91 s)** | **24945 / 8 (4 s)** | **24945 / 8 (2 s)** | 24113 / 9 (1 s) | 24113 / 8 (11 s) | 24113 / 9 (2 s) | 24113 / 8 (12 s) | 24113 / 8 (1 s) |
| grille_8x8_S_v2 | 64 | 26 | 24957 | 24957 / 10 (7 s) | **24957 / 8 (119 s)** | 24957 / 10 (21 s) | — | **24957 / 8 (77 s)** | **24957 / 8 (6 s)** | **24957 / 8 (2 s)** | 23678 / 11 (12 s) | 24128 / 8 (17 s) | 23678 / 11 (12 s) | 24128 / 8 (13 s) | 24128 / 8 (1 s) |
| grille_9x9_NW_v2 | 81 | 29 | 20055 | 19524 / 29 (121 s) | 20055 / 11 (88 s) | 20055 / 8 (100 s) | — | **20055 / 7 (91 s)** | **20055 / 7 (24 s)** | **20055 / 7 (4 s)** | 19842 / 8 (26 s) | 19859 / 8 (13 s) | 19842 / 8 (25 s) | 19859 / 8 (11 s) | 19859 / 8 (9 s) |
| grille_9x9_S_v2 | 81 | 29 | 27093 | 25533 / 29 (119 s) | 27093 / 23 (55 s) | **27093 / 6 (104 s)** | — | 27093 / 29 (56 s) | **27093 / 6 (7 s)** | **27093 / 6 (8 s)** | 25986 / 11 (2 s) | 26865 / 6 (15 s) | 25986 / 11 (6 s) | 26865 / 6 (21 s) | 26865 / 6 (81 s) |
| grille_12x12_NW_v2 | 144 | 39 | 19500 | 19405 / 39 (121 s) | 18820 / 39 (119 s) | — | — | — | — | **19500 / 6 (16 s)** | 19056 / 10 (52 s) | 19067 / 7 (17 s) | 19056 / 10 (55 s) | 19067 / 7 (20 s) | 19067 / 7 (6 s) |
| grille_12x12_S_v2 | 144 | 39 | 17253 | 5757 / 39 (119 s) | — | — | — | — | **17253 / 7 (34 s)** | **17253 / 7 (21 s)** | 16677 / 12 (1 s) | 17241 / 8 (12 s) | 16677 / 12 (13 s) | 17241 / 8 (25 s) | 17241 / 8 (18 s) |
| grille_18x18_NW_v2 | 324 | 59 | 10257 | — | — | — | — | — | — | **10257 / 6 (88 s)** | 10057 / 11 (1 s) | 10212 / 8 (14 s) | 10057 / 11 (47 s) | 10212 / 8 (79 s) | 10212 / 8 (12 s) |
| grille_18x18_S_v2 | 324 | 59 | 9990 | — | — | — |  |  | — | 9990 / 59 (89 s) | 9937 / 19 (8 s) | 9950 / 9 (6 s) |  |  | 9950 / 9 (28 s) |
| grille_24x24_NW_v2 | 576 | 79 | 6858 | — | — | — |  |  | — | 6613 / 78 (84 s) | 6808 / 13 (1 s) | 6858 / 8 (22 s) |  |  | 6858 / 7 (82 s) |
| grille_24x24_S_v2 | 576 | 79 | 7116 | — | — | — |  |  | — | 6277 / 78 (78 s) | 7011 / 11 (1 s) | 7116 / 8 (25 s) |  |  | 7116 / 8 (80 s) |
| grille_36x36_NW_v2 | 1296 | 119 | 4308 |  | — | — |  |  | — | — | 4308 / 8 (2 s) | 4308 / 8 (86 s) |  |  | 4308 / 8 (91 s) |

## Taille de rupture

Plus grand nombre de cellules N où la méthode : trouve une solution valide sur toutes les instances de cette taille ; prouve l'optimum sur toutes ; atteint la meilleure valeur connue sur toutes. Écarts moyens à la meilleure solution connue, sur les instances où la méthode a une solution : sauvés (%) et makespan (pas, seulement quand elle sauve autant que la meilleure).

| Méthode | solution | optimum prouvé | meilleure valeur | écart sauvés | écart makespan | temps compil. max (s) |
|---|---|---|---|---|---|---|
| A / chuffed | 144 | — | — | 12.59% | +2.0 | 16.2 |
| A / cp-sat | 81 | 64 | 64 | 0.70% | +5.2 | 68.9 |
| A / highs | 81 | — | — | 0.00% | +0.8 | 114.1 |
| A1 / chuffed | — | — | — | — | — | 33.2 |
| A1 / cp-sat | 81 | 64 | 64 | 0.00% | +5.8 | 33.3 |
| AL / cp-sat | 81 | 81 | 81 | 0.00% | +0.0 | 56.1 |
| AL / highs | 576 | 144 | 324 | 1.54% | +0.0 | 113.5 |
| B / chuffed | 1296 | — | 1296 | 2.17% | +0.0 | 1.7 |
| B / cp-sat | 1296 | — | 1296 | 1.06% | +0.3 | 1.7 |
| B1 / chuffed | 324 | — | — | 3.02% | — | 46.3 |
| B1 / cp-sat | 324 | — | — | 1.60% | — | 46.2 |
| LNS / cp-sat | 1296 | — | 1296 | 1.06% | +0.0 | 0.1 |
