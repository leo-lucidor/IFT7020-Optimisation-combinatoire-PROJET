# Phase 3 – Protocole expérimental (étape 17)

Proposé le 8 déc. 2026. Les choix marqués **[à valider]** sont ceux que l'équipe doit confirmer. La campagne tourne déjà avec les valeurs recommandées : si un choix change, on relance seulement la partie concernée, car `lancer_lot.py` reprend là où il s'est arrêté.

## Question à laquelle la campagne répond

Quelle formulation (A : flot étendu, B : affectation et ordonnancement) et quel solveur donnent le meilleur plan, dans quelles conditions ? Et quel est l'effet de la résolution de la grille (uniforme fine, uniforme grossière, Zhou) sur le temps de calcul et la qualité du plan ?

## 1. Familles d'instances

Toutes les instances sont générées par `models/grid/model.mzn` (raster 72×72), via `scripts/generer_instance.py`.

**Plan principal** : 24 instances (`instances/base/`).

| Facteur | Valeurs | Pourquoi |
|---|---|---|
| Résolution k | 9 (8×8), 6 (12×12), 4 (18×18), 3 (24×24) | Grossière vers fine, sur le même territoire et avec le même feu |
| Vitesse du feu | 2 (12 chaînes/h), 3 (24 chaînes/h) | Avec la règle de Zhou, la cellule mesure vitesse × 6 h. La grille de Zhou correspond donc à k = 3 pour la vitesse 2 et à k = 6 pour la vitesse 3. Ainsi, chaque vitesse a une grille plus grossière, une grille plus fine et sa grille de Zhou. |
| Scénario (vent) | NW, S, W | Remplacent les graines d'instance : le générateur n'a pas de hasard |

**Variantes** (une seule chose change à la fois) : 12×12, vitesse 2, 3 vents, soit 9 instances (`instances/variantes/`).

| Variante | Changement | Ce qu'elle mesure |
|---|---|---|
| `densite_faible` | PEAK 600 → 300, SLOPE 25 → 12 | Population environ deux fois plus faible |
| `abris_5` | 3 → 5 abris (même capacité totale) | Nombre d'abris |
| `capacite_100` | Abris à 100 % de la population menacée au lieu de 70 % | Le 1er critère n'est plus limité par les abris : la difficulté passe des abris aux routes |

Paramètres fixes, ceux du générateur de Léo **[à valider]** :
- `alert_delay` = 5 min ;
- vitesse d'évacuation 10 km/h (`travel_time_step` vaut 27, 18, 12 et 9 min selon k) ;
- horizon d'évacuation 12 h ;
- marge 4 min ;
- `arc_capacity` = population / 40.

La grille 36×36 est exclue : seule B y passe, et elle était déjà mesurée en phase 2.

## 2. Méthodes

| Méthode | Solveur | Graines | Instances |
|---|---|---|---|
| A (flot étendu) | Chuffed (annotations) | 1 | jusqu'à 18×18 |
| A sans contrainte redondante ni anti-échange **[à valider]** | CP-SAT (recherche libre) | 3 | jusqu'à 18×18 |
| AL (A en deux phases) | HiGHS **[à valider]** | 1 (déterministe) | toutes |
| B (affectation, k = 5 chemins) | Chuffed | 1 | toutes |
| B | CP-SAT | 3 | toutes |
| LNS sur B | CP-SAT (API OR-Tools) | 3 | toutes |

- A est arrêté à 18×18 : en 24×24, il y a 400 000 variables, et la phase 2 n'a rien obtenu.
- Les versions de la phase 1 (A1, B1) ne sont pas relancées : leur comparaison est déjà dans `results/phase2/ablation.csv`.

## 3. Conditions de mesure

- **Temps limite** **[à valider]** : 120 s par lancement (environ 4 h de campagne), ou 300 s comme le prévoyait le plan (environ 10 h).
- **Un fil par lancement**, 3 lancements en parallèle sur 4 cœurs **[à valider]**. Cela compare les solveurs à ressources égales. CP-SAT est fait pour plusieurs fils, et cette limite sera signalée dans le rapport.
- **Graines** : 3 pour CP-SAT et la LNS (`-r` du solveur), 1 pour Chuffed et HiGHS. Le rapport donnera la médiane et l'écart entre les graines.
- Chaque solution est contrôlée par `scripts/verificateur.py`.

## 4. Mesures (étape 19)

Pour chaque lancement, dans le CSV produit par `lancer_lot.py` :
- statut (optimum prouvé ou non) ;
- temps total, temps de compilation, temps de la première et de la dernière solution ;
- sauvés, pourcentage évacué, écart à la borne supérieure ;
- makespan (en pas et en minutes) ;
- borne de l'objectif (quand le solveur en donne une) ;
- nombre de variables et de contraintes.

## 5. Analyse (étape 20)

1. Qui gagne : pour chaque taille, la meilleure méthode et le solveur qui gagne, en qualité (sauvés, puis makespan) et en temps.
2. Effet de la résolution : à vitesse fixe, sauvés, makespan et temps en fonction de k, avec la grille de Zhou mise en évidence. Attention : la population menacée change avec k, parce qu'une cellule est touchée dès que le feu atteint son premier bloc. On compare donc les pourcentages évacués, pas les nombres bruts.
3. Effet des variantes : densité, nombre d'abris, capacité des abris.
4. Robustesse : dispersion entre les graines (CP-SAT, LNS).

## Relancer

```bash
bash results/phase3/lancer_campagne.sh 120 3     # temps limite, processus en parallèle
python scripts/analyser_lot.py results/phase3/campagne_t120.csv -o results/phase3/figures_t120
```
