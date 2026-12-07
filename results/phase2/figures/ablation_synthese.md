# Ablation (étape 13), 60 s, 1 fil

Cellule : sauvés / makespan en pas (temps jusqu'à la meilleure solution). **Gras** : optimum prouvé. « — » : aucune solution dans le temps limite. Borne : borne supérieure des sauvés (capacités d'arcs ignorées).

| Instance | N | K | borne | A / chuffed | A / cp-sat | A+anti_echange=false / chuffed | A+anti_echange=false / cp-sat | A+recherche=0 / chuffed | A+redondante=false / chuffed | A+redondante=false / cp-sat | A1 / chuffed | A1 / cp-sat | B / chuffed | B / cp-sat | B+recherche=1 / chuffed | B+recherche=3 / chuffed | B+redondante=false / chuffed | B+redondante=false / cp-sat | B1 / chuffed | B1 / cp-sat | B:k=10 / cp-sat | LNS / cp-sat | LNS+mode=direct / cp-sat | LNS:k=10 / cp-sat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grille_8x8_NW_v2 | 64 | 26 | 24945 | 24945 / 10 (5 s) | **24945 / 8 (27 s)** | 24945 / 10 (5 s) | **24945 / 8 (9 s)** | — | 24945 / 10 (5 s) | **24945 / 8 (7 s)** | — | 24945 / 22 (51 s) | 24113 / 9 (1 s) | 24113 / 8 (11 s) | 23663 / 9 (1 s) | 24113 / 9 (1 s) | 24113 / 9 (1 s) | 24113 / 8 (13 s) | 24113 / 9 (2 s) | 24113 / 8 (12 s) | 24113 / 8 (24 s) | 24113 / 8 (1 s) | 24113 / 8 (60 s) | 24113 / 8 (5 s) |
| grille_8x8_S_v2 | 64 | 26 | 24957 | 24957 / 10 (7 s) | 24957 / 10 (5 s) | 24957 / 10 (6 s) | **24957 / 8 (9 s)** | — | 24957 / 10 (5 s) | **24957 / 8 (7 s)** | — | 24957 / 25 (52 s) | 23678 / 11 (13 s) | 24128 / 8 (17 s) | 23678 / 12 (9 s) | 24128 / 9 (10 s) | 23678 / 11 (10 s) | 24128 / 8 (13 s) | 23678 / 11 (12 s) | 24128 / 8 (13 s) | 24128 / 8 (22 s) | 24128 / 8 (1 s) | 24128 / 8 (60 s) | 24128 / 8 (3 s) |
| grille_12x12_NW_v2 | 144 | 39 | 19500 | 19399 / 39 (55 s) | 17463 / 39 (59 s) | 19400 / 39 (61 s) | 19500 / 28 (40 s) | — | — | 19500 / 9 (50 s) | — | — | 19056 / 10 (53 s) | 19067 / 7 (17 s) | 18728 / 9 (33 s) | 18986 / 9 (5 s) | 19056 / 10 (43 s) | 19067 / 7 (11 s) | 19056 / 16 (10 s) | 19067 / 7 (20 s) | 19067 / 7 (24 s) | 19067 / 7 (6 s) | 19067 / 7 (60 s) | 19067 / 7 (17 s) |
| grille_12x12_S_v2 | 144 | 39 | 17253 | 5751 / 5 (25 s) | — | 5753 / 39 (55 s) | **17253 / 7 (36 s)** | — | 5751 / 5 (26 s) | 17253 / 31 (52 s) | — | — | 16677 / 12 (1 s) | 17241 / 8 (12 s) | 17170 / 12 (29 s) | 17241 / 9 (55 s) | 16677 / 12 (1 s) | 17241 / 8 (13 s) | 16677 / 12 (13 s) | 17241 / 8 (25 s) | 17241 / 8 (33 s) | 17241 / 8 (18 s) | 17241 / 8 (60 s) | 17241 / 9 (13 s) |

## Taille de rupture

Plus grand nombre de cellules N où la méthode : trouve une solution valide sur toutes les instances de cette taille ; prouve l'optimum sur toutes ; atteint la meilleure valeur connue sur toutes. Écarts moyens à la meilleure solution connue, sur les instances où la méthode a une solution : sauvés (%) et makespan (pas, seulement quand elle sauve autant que la meilleure).

| Méthode | solution | optimum prouvé | meilleure valeur | écart sauvés | écart makespan | temps compil. max (s) |
|---|---|---|---|---|---|---|
| A / chuffed | 144 | — | — | 16.80% | +2.0 | 1.6 |
| A / cp-sat | 64 | — | — | 3.48% | +1.0 | 1.7 |
| A+anti_echange=false / chuffed | 144 | — | — | 16.79% | +2.0 | 1.4 |
| A+anti_echange=false / cp-sat | 144 | 64 | 64 | 0.00% | +4.8 | 1.4 |
| A+recherche=0 / chuffed | — | — | — | — | — | 1.7 |
| A+redondante=false / chuffed | 64 | — | — | 22.22% | +2.0 | 1.2 |
| A+redondante=false / cp-sat | 144 | 64 | 64 | 0.00% | +6.0 | 1.2 |
| A1 / chuffed | — | — | — | — | — | 47.5 |
| A1 / cp-sat | 64 | — | — | 0.00% | +15.5 | 33.2 |
| B / chuffed | 144 | — | — | 3.52% | — | 0.2 |
| B / cp-sat | 144 | — | — | 2.24% | — | 0.2 |
| B+recherche=1 / chuffed | 144 | — | — | 3.68% | — | 0.2 |
| B+recherche=3 / chuffed | 144 | — | — | 2.34% | — | 0.2 |
| B+redondante=false / chuffed | 144 | — | — | 3.52% | — | 0.2 |
| B+redondante=false / cp-sat | 144 | — | — | 2.24% | — | 0.2 |
| B1 / chuffed | 144 | — | — | 3.52% | — | 12.2 |
| B1 / cp-sat | 144 | — | — | 2.24% | — | 12.2 |
| B:k=10 / cp-sat | 144 | — | — | 2.24% | — | 0.2 |
| LNS / cp-sat | 144 | — | — | 2.24% | — | 0.0 |
| LNS+mode=direct / cp-sat | 144 | — | — | 2.24% | — | 0.0 |
| LNS:k=10 / cp-sat | 144 | — | — | 2.24% | — | 0.1 |
