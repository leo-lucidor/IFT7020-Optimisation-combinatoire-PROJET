# Analyse de la campagne de la phase 3 (campagne_t120.csv)

372 lancements, 33 instances, 357 solutions validées par le vérificateur, 15 sans solution, 0 refusées.

## 1. Méthodes par taille (plan principal, médiane sur vents et graines)

| taille | methode | lancements | avec solution (%) | optimum prouvé (%) | meilleure valeur atteinte (%) | évacués (%) méd. | écart sauvés (%) méd. | makespan (min) méd. | temps meilleure sol. (s) méd. |
|---|---|---|---|---|---|---|---|---|---|
| 8×8 | A / chuffed | 6 | 100.0 | 0.0 | 0.0 | 69.4 | 0.9 | 491.0 | 104.0 |
| 8×8 | A / cp-sat | 18 | 100.0 | 100.0 | 100.0 | 70.0 | 0.0 | 194.0 | 6.4 |
| 8×8 | AL / highs | 6 | 100.0 | 100.0 | 100.0 | 70.0 | 0.0 | 194.0 | 3.9 |
| 8×8 | B / chuffed | 6 | 100.0 | 0.0 | 0.0 | 69.0 | 1.5 | 275.0 | 1.2 |
| 8×8 | B / cp-sat | 18 | 100.0 | 0.0 | 0.0 | 69.7 | 0.5 | 207.5 | 17.4 |
| 8×8 | LNS / cp-sat | 18 | 100.0 | 0.0 | 0.0 | 69.7 | 0.5 | 207.5 | 23.6 |
| 12×12 | A / chuffed | 6 | 100.0 | 0.0 | 0.0 | 69.1 | 1.3 | 707.0 | 108.7 |
| 12×12 | A / cp-sat | 18 | 100.0 | 83.3 | 83.3 | 70.0 | 0.0 | 113.0 | 22.3 |
| 12×12 | AL / highs | 6 | 100.0 | 83.3 | 83.3 | 70.0 | 0.0 | 113.0 | 35.5 |
| 12×12 | B / chuffed | 6 | 100.0 | 0.0 | 0.0 | 69.2 | 1.2 | 221.0 | 0.8 |
| 12×12 | B / cp-sat | 18 | 100.0 | 0.0 | 0.0 | 70.0 | 0.0 | 131.0 | 40.0 |
| 12×12 | LNS / cp-sat | 18 | 100.0 | 0.0 | 0.0 | 70.0 | 0.0 | 149.0 | 52.0 |
| 18×18 | A / chuffed | 6 | 0.0 | 0.0 | 0.0 | — | — | — | — |
| 18×18 | A / cp-sat | 18 | 66.7 | 16.7 | 33.3 | 68.3 | 2.4 | 713.0 | 104.4 |
| 18×18 | AL / highs | 6 | 100.0 | 16.7 | 50.0 | 70.0 | 0.0 | 701.0 | 70.3 |
| 18×18 | B / chuffed | 6 | 100.0 | 0.0 | 0.0 | 69.6 | 0.6 | 161.0 | 4.1 |
| 18×18 | B / cp-sat | 18 | 100.0 | 0.0 | 16.7 | 69.8 | 0.3 | 119.0 | 53.3 |
| 18×18 | LNS / cp-sat | 18 | 100.0 | 0.0 | 11.1 | 69.8 | 0.2 | 125.0 | 23.9 |
| 24×24 | AL / highs | 6 | 50.0 | 0.0 | 0.0 | 62.4 | 10.9 | 707.0 | 96.7 |
| 24×24 | B / chuffed | 6 | 100.0 | 0.0 | 0.0 | 69.9 | 0.2 | 135.5 | 1.6 |
| 24×24 | B / cp-sat | 18 | 100.0 | 0.0 | 83.3 | 70.0 | 0.0 | 81.5 | 75.8 |
| 24×24 | LNS / cp-sat | 18 | 100.0 | 0.0 | 33.3 | 70.0 | 0.0 | 90.5 | 52.6 |

## 2. Effet de la résolution (meilleure solution connue par instance)

| vitesse | grille | k | évacués (%) moy. | makespan (min) moy. | temps (s) méd. | B cp-sat : évacués (%) moy. | B cp-sat : makespan (min) moy. | instances avec optimum prouvé |
|---|---|---|---|---|---|---|---|---|
| 2 | 8×8 | 9 | 70.0 | 198.0 | 3.3 | 68.4 | 203.0 | 3/3 |
| 2 | 12×12 | 6 | 70.0 | 114.0 | 19.7 | 69.4 | 137.0 | 3/3 |
| 2 | 18×18 | 4 | 70.0 | 376.0 | 111.3 | 69.7 | 101.0 | 1/3 |
| 2 | 24×24 (Zhou) | 3 | 70.0 | 69.0 | 17.9 | 70.0 | 74.0 | 0/3 |
| 3 | 8×8 | 9 | 70.0 | 180.0 | 3.9 | 69.7 | 203.0 | 3/3 |
| 3 | 12×12 (Zhou) | 6 | 70.0 | 108.0 | 11.0 | 70.0 | 155.0 | 3/3 |
| 3 | 18×18 | 4 | 70.0 | 300.0 | 101.9 | 69.9 | 149.0 | 1/3 |
| 3 | 24×24 | 3 | 70.0 | 87.0 | 69.5 | 70.0 | 92.0 | 0/3 |

Détail par instance :

| vitesse | k | n | vent | pop | évacués (%) | makespan (min) | méthode la plus rapide | temps (s) | optimum prouvé | B cp-sat : évacués (%) | B cp-sat : makespan (min) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 9 | 8 | NW | 35637 | 70.0 | 216.0 | AL / highs | 2.8 | oui | 67.7 | 221.0 |
| 2 | 9 | 8 | S | 35654 | 70.0 | 216.0 | AL / highs | 3.3 | oui | 67.7 | 221.0 |
| 2 | 9 | 8 | W | 44990 | 70.0 | 162.0 | A / cp-sat | 4.7 | oui | 69.7 | 167.0 |
| 2 | 6 | 12 | NW | 27858 | 70.0 | 108.0 | AL / highs | 19.7 | oui | 68.4 | 131.0 |
| 2 | 6 | 12 | S | 24648 | 70.0 | 126.0 | AL / highs | 27.0 | oui | 69.9 | 149.0 |
| 2 | 6 | 12 | W | 44962 | 70.0 | 108.0 | A / cp-sat | 10.6 | oui | 69.8 | 131.0 |
| 2 | 4 | 18 | NW | 14655 | 70.0 | 72.0 | AL / highs | 61.5 | oui | 69.7 | 101.0 |
| 2 | 4 | 18 | S | 14275 | 70.0 | 708.0 | AL / highs | 111.3 | non | 69.7 | 113.0 |
| 2 | 4 | 18 | W | 31757 | 70.0 | 348.0 | AL / highs | 119.4 | non | 69.8 | 89.0 |
| 2 | 3 | 24 | NW | 9799 | 70.0 | 72.0 | LNS / cp-sat | 11.2 | non | 70.0 | 77.0 |
| 2 | 3 | 24 | S | 10169 | 70.0 | 72.0 | LNS / cp-sat | 17.9 | non | 70.0 | 77.0 |
| 2 | 3 | 24 | W | 26170 | 70.0 | 63.0 | B / cp-sat | 98.6 | non | 70.0 | 68.0 |
| 3 | 9 | 8 | NW | 102825 | 70.0 | 162.0 | AL / highs | 3.9 | oui | 69.7 | 194.0 |
| 3 | 9 | 8 | S | 67862 | 70.0 | 216.0 | A / cp-sat | 5.4 | oui | 69.7 | 221.0 |
| 3 | 9 | 8 | W | 143062 | 70.0 | 162.0 | AL / highs | 3.9 | oui | 69.7 | 194.0 |
| 3 | 6 | 12 | NW | 97425 | 70.0 | 108.0 | A / cp-sat | 10.9 | oui | 70.0 | 131.0 |
| 3 | 6 | 12 | S | 43253 | 70.0 | 108.0 | A / cp-sat | 11.0 | oui | 70.0 | 203.0 |
| 3 | 6 | 12 | W | 167471 | 70.0 | 108.0 | A / cp-sat | 32.6 | oui | 70.0 | 131.0 |
| 3 | 4 | 18 | NW | 71727 | 70.0 | 708.0 | A / cp-sat | 101.9 | non | 69.8 | 161.0 |
| 3 | 4 | 18 | S | 28106 | 70.0 | 72.0 | A / cp-sat | 105.0 | oui | 70.0 | 161.0 |
| 3 | 4 | 18 | W | 152008 | 70.0 | 120.0 | LNS / cp-sat | 76.5 | non | 70.0 | 125.0 |
| 3 | 3 | 24 | NW | 59777 | 70.0 | 81.0 | B / cp-sat | 78.5 | non | 70.0 | 86.0 |
| 3 | 3 | 24 | S | 21327 | 70.0 | 81.0 | B / cp-sat | 69.5 | non | 70.0 | 86.0 |
| 3 | 3 | 24 | W | 142785 | 70.0 | 99.0 | LNS / cp-sat | 15.2 | non | 70.0 | 104.0 |

## 3. Variantes (12×12, vitesse 2)

| variante | methode | évacués (%) méd. | écart sauvés (%) méd. | makespan (min) méd. | optimum prouvé (%) | temps meilleure sol. (s) méd. |
|---|---|---|---|---|---|---|
| abris_5 | A / chuffed | 51.6 | 26.3 | 707.0 | 0.0 | 117.2 |
| abris_5 | A / cp-sat | 70.0 | 0.0 | 113.0 | 100.0 | 31.6 |
| abris_5 | AL / highs | 70.0 | 0.0 | 113.0 | 100.0 | 37.0 |
| abris_5 | B / chuffed | 67.2 | 4.0 | 203.0 | 0.0 | 2.1 |
| abris_5 | B / cp-sat | 67.2 | 4.0 | 131.0 | 0.0 | 19.9 |
| abris_5 | LNS / cp-sat | 67.2 | 4.0 | 113.0 | 11.1 | 17.9 |
| base | A / chuffed | 68.5 | 2.2 | 707.0 | 0.0 | 112.3 |
| base | A / cp-sat | 70.0 | 0.0 | 113.0 | 66.7 | 32.8 |
| base | AL / highs | 70.0 | 0.0 | 113.0 | 100.0 | 27.0 |
| base | B / chuffed | 68.4 | 2.3 | 221.0 | 0.0 | 1.0 |
| base | B / cp-sat | 69.8 | 0.3 | 131.0 | 0.0 | 24.6 |
| base | LNS / cp-sat | 69.8 | 0.3 | 131.0 | 0.0 | 18.0 |
| capacite_100 | A / chuffed | 88.5 | 8.4 | 707.0 | 0.0 | 112.4 |
| capacite_100 | A / cp-sat | 94.5 | 0.0 | 707.0 | 33.3 | 114.2 |
| capacite_100 | AL / highs | 93.7 | 0.0 | 167.0 | 66.7 | 26.6 |
| capacite_100 | B / chuffed | 94.5 | 0.0 | 167.0 | 0.0 | 1.3 |
| capacite_100 | B / cp-sat | 94.5 | 0.0 | 167.0 | 0.0 | 15.5 |
| capacite_100 | LNS / cp-sat | 94.5 | 0.0 | 167.0 | 0.0 | 0.9 |
| densite_faible | A / chuffed | 69.3 | 1.0 | 707.0 | 0.0 | 120.4 |
| densite_faible | A / cp-sat | 70.0 | 0.0 | 113.0 | 66.7 | 41.0 |
| densite_faible | AL / highs | 70.0 | 0.0 | 113.0 | 66.7 | 21.1 |
| densite_faible | B / chuffed | 69.1 | 1.3 | 203.0 | 0.0 | 4.2 |
| densite_faible | B / cp-sat | 69.1 | 1.3 | 131.0 | 0.0 | 72.8 |
| densite_faible | LNS / cp-sat | 69.1 | 1.3 | 131.0 | 0.0 | 31.8 |

## 4. Dispersion entre graines (CP-SAT, LNS)

| methode | instances | objectif différent entre graines | sauvés différents entre graines | écart d'objectif max (%) | écart de temps max-min / médiane (%), médiane |
|---|---|---|---|---|---|
| A / cp-sat | 25 | 3 | 3 | 9.27 | 4.52 |
| B / cp-sat | 33 | 0 | 0 | 0.00 | 7.96 |
| LNS / cp-sat | 33 | 13 | 2 | 0.00 | 91.05 |
