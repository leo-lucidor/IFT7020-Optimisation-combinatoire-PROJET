# Phase 3 – Expériences (étapes 17 à 20)

8 déc. 2026. Protocole : `PROTOCOLE.md`. Tableaux complets : `analyse_t120/analyse.md`. Figures : `analyse_t120/*.png`. Données brutes : `campagne_t120.csv` (372 lancements) et `campagne_t120_A_chuffed_seul.csv`. Le second fichier contient 13 lancements de A avec Chuffed refaits un par un, après que le système les a tués par manque de mémoire.

Conditions : temps limite de 120 s, un fil par lancement, 3 lancements en parallèle (conteneur de 4 cœurs, 15 Go), 3 graines pour CP-SAT et la LNS. Les 357 solutions trouvées passent toutes le vérificateur indépendant. Les 15 lancements sans solution sont des cas de A en 18×18 et 24×24.

> **Mise à jour (8 déc., soir).** La méthode hybride H (section 6) prouve l'optimum sur les 33 instances de la campagne, 24×24 compris, en 32 à 94 s, et sur trois grilles 36×36 en moins de 250 s. La section 7 mesure CP-SAT sur 4 fils. La section 8 utilise H pour des questions sur l'évacuation elle-même (sensibilité, plan complet). Les sections 1 à 5 décrivent les méthodes de la phase 2 seules.

## 1. Quelle méthode gagne, et quand

| Taille | Gagnant | Pourquoi |
|---|---|---|
| 8×8 | **AL / HiGHS** et **A / CP-SAT** | Optimum prouvé sur les 6 instances, médiane de 4 s pour AL et de 6 s pour A |
| 12×12 | **A / CP-SAT** et **AL / HiGHS** | Optimum prouvé dans 83 % des lancements, médiane de 22 s pour A et de 35 s pour AL |
| 18×18 | **B / CP-SAT** et **LNS** | Les méthodes exactes ne prouvent l'optimum qu'une fois sur six. Leurs solutions sauvent au plus 0,4 % de personnes de plus, mais finissent vers 700 min, soit la fin de l'horizon. B et la LNS restent à 0,2-0,3 % des sauvés, avec un makespan de 100 à 160 min. |
| 24×24 | **B / CP-SAT**, puis la LNS | B atteint la meilleure valeur connue dans 83 % des lancements. AL ne trouve une solution qu'une fois sur deux, et elle est 11 % moins bonne. A n'a pas été lancé (400 000 variables). |

- **Chuffed.** B avec Chuffed est la méthode la plus rapide : sa meilleure solution arrive en 1 à 4 s (médiane), mais elle sauve 0,2 à 1,5 % de personnes de moins et finit plus tard. A avec Chuffed est faible à toutes les tailles. En plus, il manque de mémoire : plus de 9 Go en 12×12 quand trois lancements tournent en parallèle, et plus de 15 Go en 18×18 même lancé seul, où il est tué avant toute solution.
- **Écart entre B et A.** Sur les petites grilles, B perd environ 0,5 % de sauvés, parce qu'un paquet ne peut pas attendre en route. Au-delà, l'écart disparaît, car A ne trouve plus sa meilleure solution dans le temps limite.
- **Objectif lexicographique.** En 18×18, la « meilleure solution connue » est souvent un plan de A ou de AL qui sauve quelques dizaines de personnes de plus que B, mais avec un makespan six fois plus long. C'est correct au sens de l'objectif choisi, mais à signaler dans la discussion du rapport.

## 2. Effet de la résolution de la grille

Moyenne sur les 3 vents (`analyse_t120/resolution.png`) :

| Vitesse du feu | Grille | Évacués (%) | Makespan, meilleure solution (min) | Makespan, B / CP-SAT (min) | Optimum prouvé |
|---|---|---|---|---|---|
| 2 (12 ch/h) | 8×8 | 70,0 | 198 | 203 | 3/3 |
| | 12×12 | 70,0 | 114 | 137 | 3/3 |
| | 18×18 | 70,0 | 376* | 101 | 1/3 |
| | **24×24 (Zhou)** | 70,0 | 69 | 74 | 0/3 |
| 3 (24 ch/h) | 8×8 | 70,0 | 180 | 203 | 3/3 |
| | **12×12 (Zhou)** | 70,0 | 108 | 155 | 3/3 |
| | 18×18 | 70,0 | 300* | 149 | 1/3 |
| | 24×24 | 70,0 | 87 | 92 | 0/3 |

\* Solutions non prouvées de A ou de AL qui finissent en fin d'horizon (voir la section 1). Pour comparer les résolutions, la colonne B / CP-SAT est plus fiable.

- **Premier critère.** Il ne dépend pas de la résolution : 70 % d'évacués partout, ce qui correspond exactement à la capacité des abris (70 % de la population menacée).
- **Temps d'évacuation.** Une grille grossière le **surestime** : environ 200 min en 8×8, contre 70 à 90 min en 24×24. En 8×8, traverser une cellule prend 27 min, contre 9 min en 24×24. Les trajets réels sont donc arrondis vers le haut, d'autant plus que les cellules sont grandes.
- **Difficulté.** La preuve de l'optimum n'est possible que jusqu'à 12×12. Au-delà, il ne reste que les heuristiques (B, LNS).
- **Grille de Zhou.** Avec la règle de Zhou, la difficulté dépend de la vitesse du feu. Un feu rapide (vitesse 3) donne une grille de 12×12, résolue de façon optimale en 11 s environ. Un feu lent (vitesse 2) donne une grille de 24×24, où seule B trouve un plan, en 18 s environ, sans preuve. Autrement dit, c'est pour les feux lents que la règle de Zhou produit les grilles les plus fines, donc les plus coûteuses.

## 3. Variantes (12×12, vitesse 2)

| Variante | Constat |
|---|---|
| `capacite_100` (abris à 100 %) | 94,5 % d'évacués : ce sont maintenant le feu et les routes qui limitent. B et la LNS atteignent la meilleure valeur connue en 1 à 15 s. A / CP-SAT ne prouve l'optimum qu'une fois sur trois et finit en fin d'horizon. AL prouve l'optimum deux fois sur trois. C'est le seul cas où B fait aussi bien que A sur les sauvés. |
| `abris_5` | A et AL prouvent l'optimum (70 %). B et la LNS perdent 4 % : avec plus d'abris, les 5 chemins candidats par paquet restreignent trop le choix. |
| `densite_faible` | Mêmes conclusions que l'instance de base. B perd 1,3 %. |

## 4. Graines

À un fil, CP-SAT est presque déterministe :
- **B / CP-SAT** donne le même résultat avec les 3 graines sur les 33 instances. Seul le temps varie, d'environ 8 %.
- **A / CP-SAT** change de résultat sur 3 instances sur 25, avec un écart allant jusqu'à 9 %. Ce sont des instances où la recherche s'arrête au temps limite.
- **LNS** : l'objectif change sur 13 instances sur 33, mais presque uniquement par le makespan. Les sauvés ne changent que sur 2 instances. En revanche, le temps pour atteindre la meilleure solution varie beaucoup, d'environ 90 %.

## 5. Limites

- 120 s par lancement au lieu des 300 s du plan, et un seul fil. CP-SAT est conçu pour plusieurs fils, et ce choix le désavantage par rapport à Chuffed. Voir la section 7 pour l'effet de 4 fils.
- Dans le plan principal, les abris sont toujours dimensionnés à 70 % : le premier critère y est donc toujours la capacité des abris. La variante `capacite_100` montre que les conclusions changent quand ce n'est plus le cas.
- A n'a pas été lancé en 24×24. A avec Chuffed manque de mémoire dès le 18×18 (15 Go).
- La population menacée change avec la résolution : une cellule est touchée dès son premier bloc. On compare donc des pourcentages, pas des nombres bruts.
- Les paramètres du générateur (10 km/h, horizon de 12 h, capacité d'arc = population / 40) sont ceux de Léo, validés le 8 déc.

## 6. Méthode hybride H (amélioration)

**Idée.** AL commence par un flot maximal sur tout l'horizon (K = 59 pas en 18×18, 79 en 24×24), alors que le makespan optimal ne dépasse jamais 9 pas. C'est ce premier appel qui épuise le temps. H utilise le plan de B pour ne jamais résoudre A sur tout l'horizon :
1. LNS sur B pendant 25 % du temps (au plus 30 s) : S_B sauvés, makespan mk_B ;
2. borne supérieure U des sauvés, calculée par le vérificateur (capacités des abris et accessibilité, sans les capacités d'arcs) ;
3. si S_B < U : flot maximal de A avec un horizon d'abri réduit, `mk_max` = mk_B, mk_B + 1, mk_B + 3, … jusqu'à atteindre U. Atteindre U prouve le premier critère ;
4. dichotomie sur `mk_max` (`objectif=2`, `sauves_min` = S*) pour le plus petit makespan.

Chaque appel porte sur un réseau de quelques pas seulement, donc il est rapide. Le résultat est OPTIMAL quand U est atteint et que la dichotomie va jusqu'au bout. Code : `resoudre.resoudre_hybride`, configuration `H` de `lancer_lot.py`.

**Résultats** (HiGHS, 120 s, un fil, `hybride_t120.csv`) : **33 optimums prouvés sur 33**, toutes validées par le vérificateur.

| Taille | Temps de H (min–max) | Avant H |
|---|---|---|
| 8×8 | 32–33 s | AL prouve aussi l'optimum (médiane 4 s) |
| 12×12 et variantes | 34–46 s | Déjà prouvé presque partout, sauf `densite_faible` S (293 min → **131 min**) et `capacite_100` W |
| 18×18 | 51–67 s | 1 optimum prouvé sur 6. Makespan ramené de 713 à **77 min** (S v2), de 353 à 77 min (W v2), de 125 à 77 min (W v3) |
| 24×24 | 66–94 s | Aucune preuve. Makespan de B / CP-SAT amélioré de 10 à 40 % (ex. 86 → **50 min** en NW v3) |

La LNS fixe occupe 30 s sur ces temps : le reste (les appels à A) prend de 2 s (8×8) à 60 s (24×24).

**Conséquences pour les sections précédentes.**
- Le compromis « sauvés contre makespan » de la section 1 (A sauve un peu plus, mais finit en fin d'horizon) disparaît : H donne à la fois le maximum de sauvés et le plus petit makespan.
- L'effet de la résolution (section 2) devient net, car toutes les valeurs sont maintenant des optimums : makespan optimal moyen de 203, 119, 77 et 65 min (8×8 à 24×24) pour la vitesse 2, et de 185, 113, 73 et 59 min pour la vitesse 3. La surestimation des grilles grossières est confirmée, sans bruit dû aux solveurs.
- La perte de B sur `abris_5` (4 %) est une limite des chemins candidats, pas de l'instance : H trouve l'optimum en 36 s.

**Plus loin : 36×36** (k = 2, vitesse 2, K = 119 pas, environ 160 000 variables pour A sur tout l'horizon ; `grand_t120.csv`).

| Instance | H / HiGHS | H / CP-SAT | B / CP-SAT | LNS |
|---|---|---|---|---|
| NW v2 | 4308 = U, 53 min | 4308 = U, **41 min** | 4308, 53 min | 4308, 53 min |
| S v2 | **4791 = U**, 77 min | 4791 = U, 77 min | 4696 (−2 %), 71 min | 4696, 77 min |
| W v2 | **14676 = U**, 59 min | 14676 = U, 59 min | 14675, 59 min | 14669, 59 min |

H atteint la borne des sauvés sur les 3 instances (premier critère prouvé), mais n'a pas le temps de prouver le makespan en 120 s : chaque appel à A recompile un modèle plus gros. B avec HiGHS ne trouve rien.

Avec **300 s** (`grand_t300.csv`), H **prouve les 3 optimums** en 185 à 250 s, avec HiGHS comme avec CP-SAT : 41 min (NW), 65 min (S) et 47 min (W). En 120 s, B et la LNS finissaient de 9 à 29 % plus tard (53, 71 et 59 min), et sauvaient 2 % de moins en S.

**Limites de H.** La preuve dépend de la borne U : si les capacités d'arcs empêchent de l'atteindre, le galop monte jusqu'à K et H retombe sur AL (cela n'arrive sur aucune de nos instances). La part de la LNS (30 s) pourrait être réduite sur les petites grilles.

## 7. CP-SAT sur 4 fils

Pour lever la limite « un seul fil » de la section 5, B et A (options CP-SAT) ont été relancés avec 4 fils, un lancement à la fois, sur les 18×18 et 24×24 de vitesse 2 (120 s, `fils4_t120.csv`, option `--fils` de `lancer_lot.py`). Comparaison avec la graine 0 à un fil :

| Instance | B, 1 fil | B, 4 fils | A, 1 fil | A, 4 fils | H (1 fil) |
|---|---|---|---|---|---|
| 18×18 NW | 10212, 101 min | 10212, 101 min (optimum de B en 10 s) | 9772, 713 min | **10257, 77 min, prouvé en 38 s** | 10257, 77 min, prouvé |
| 18×18 S | 9950, 113 min | 9950, 113 min | 6502, 713 min | **9990, 77 min, prouvé en 26 s** | 9990, 77 min, prouvé |
| 18×18 W | 22172, 89 min | 22166, 89 min | aucune solution | 22227, 233 min | 22227, 77 min, prouvé |
| 24×24 NW | 6858, 77 min | 6858, 68 min | — | — | 6858, 59 min, prouvé |
| 24×24 S | 7116, 77 min | 7116, 68 min | — | — | 7116, 68 min, prouvé |
| 24×24 W | 18318, 68 min | 18318, 68 min | — | — | 18318, 68 min, prouvé |

- **A profite beaucoup du parallélisme** : il prouve 2 optimums sur 3 en 18×18, contre aucun à un fil. La section 1 sous-estimait donc A / CP-SAT.
- **B change peu** : même nombre de sauvés, meilleure solution trouvée 2 à 10 fois plus tôt, et makespan un peu meilleur en 24×24. Sa limite vient des chemins candidats, pas du solveur.
- **H à un fil reste devant**, avec 4 fois moins de puissance de calcul : c'est la seule méthode qui prouve tout.

## 8. Ce que H permet d'étudier (nuit du 8 au 9 déc.)

H prouve l'optimum en une minute environ jusqu'à 24×24. On peut donc comparer des **optimums**, sans bruit dû aux solveurs. Tout est dans `nuit/` : instances (`nuit/preparer_instances.py`), lancements (`nuit/lancer_nuit.sh`, `nuit/lancer_nuit2.sh`), tableaux (`nuit/analyse.md`) et figures. H y utilise l'amorce B / Chuffed (`H+amorce=chuffed+lns_max=10`), plus rapide que la LNS (voir 8.4). **269 lancements sur 270 prouvent l'optimum**, et toutes les solutions passent le vérificateur ; l'exception est le 72×72.

### 8.1 Sensibilité (18×18, vents NW, S, W, vitesses 2 et 3 ; `nuit/sensibilite.png`)

Un paramètre à la fois autour du scénario de base (78 lancements, temps médian 38 s) :

| Paramètre | Valeurs | Évacués | Makespan optimal |
|---|---|---|---|
| Capacité des abris | 50, **70**, 85, 100 % | suit exactement la capacité : 50, 70, 85 %, puis 98,5 à 99,4 % | 59 → 105 à 153 min |
| Délai d'alerte | **5**, 30, 60, 120 min | 70 % partout | augmente exactement du délai ajouté |
| Vitesse d'évacuation | 5, **10**, 20 km/h | 70 % partout | 145 → 75 → 40 min |
| Nombre d'abris | 2, **3**, 5 | 70 % partout | 87 → 75 → 65 min |
| Capacité des routes | ½, **1**, 2 × | 70 % partout | 125 → 75 → 51 min |

**Conclusion.** Dans le scénario de base, le nombre de personnes sauvées ne dépend **que de la capacité des abris**. Les autres leviers (routes, vitesse, nombre d'abris, alerte) ne changent que la durée de l'évacuation. Pour sauver plus de monde, il faut d'abord plus de places dans les abris.

### 8.2 Quand l'alerte coûte des vies (abris à 100 %, vitesses 3 et 4)

Avec des abris assez grands pour tout le monde (30 lancements) :

| Délai d'alerte | 5 à 120 min | 240 min |
|---|---|---|
| Évacués | 99,2 à 99,9 % | 97,3 à 97,9 % (NW, W), **86 %** (S) |

Le makespan augmente exactement du délai ajouté. Dans ces scénarios, le feu laisse une marge de plus de 2 h : **un délai d'alerte inférieur à 2 h ne coûte aucune vie**, au-delà, jusqu'à 13 % des menacés sont perdus.

### 8.3 Plan complet (8 vents × 4 vitesses × 4 résolutions ; `nuit/factoriel.png`)

128 instances, **128 optimums prouvés** (médiane 25 s, max 301 s). Avec la vitesse 1, personne n'est menacé en 8×8 et 12×12 (16 instances exclues des moyennes).

- **Makespan** : il diminue avec la résolution pour toutes les vitesses, par exemple de 177 à 66 min pour la vitesse 2, et de 224 à 93 min pour la vitesse 4. C'est le résultat de la section 2, confirmé sur les 8 vents.
- **Vents N, NW, W, SW, S** (le feu va vers la ville, à l'est) : 70 % d'évacués à toutes les résolutions, c'est la capacité des abris.
- **Vents E, NE, SE** (le feu s'éloigne de la ville) : les évacués passent de 4 à 7 % en 8×8 à 57 à 69 % en 24×24. Le nombre de personnes sauvées change peu (par exemple, vent E, vitesse 3 : 199 en 8×8, 72 en 24×24). C'est la **population menacée** qui est gonflée par la grille grossière : 6203 personnes en 8×8 contre 107 en 24×24, parce qu'une cellule est menacée dès que le feu touche un de ses blocs. Ces personnes sont comptées comme perdues alors que la grille fine dit qu'elles ne sont pas menacées.
- Dans tous les cas, l'optimum égale la borne du vérificateur : la limite est la capacité des abris, ou l'accessibilité avant l'arrivée du feu, jamais les routes.

**Conclusion pour le rapport.** Une grille grossière surestime la durée de l'évacuation (×2 à ×3) et, quand le feu s'éloigne des zones peuplées, la population menacée (jusqu'à ×50). Il faut au moins 18×18 pour des chiffres fiables.

### 8.4 Amorce de H

B / Chuffed (au plus 10 s) au lieu de la LNS (30 s), sur les 33 instances de la campagne, 120 s : mêmes 33 optimums, temps médian **22 s au lieu de 38 s** (8×8 : 14 s contre 32 s ; 24×24 : 75 s contre 85 s).

### 8.5 Limite : 72×72

Grille la plus fine du générateur (k = 1, N = 5184, K = 238 pas). La compilation par MiniZinc d'un seul appel à A (`mk_max` = 21) dépasse 12 Go et elle est tuée. H garde alors le plan de B / Chuffed : 2464 sauvés pour une borne de 2472 (99,7 %), makespan de 21 pas, sans preuve. Pour aller plus loin, il faudrait que le modèle A ne crée les variables que jusqu'à `mk_max` au lieu de K.

## Relancer

```bash
bash results/phase3/lancer_campagne.sh 120 3
python scripts/analyser_phase3.py results/phase3/campagne_t120.csv \
    --remplacer results/phase3/campagne_t120_A_chuffed_seul.csv -o results/phase3/analyse_t120
# méthode hybride H (section 6)
python scripts/lancer_lot.py --instances "results/phase3/instances/base/*.dzn,results/phase3/instances/variantes/*.dzn" \
    --configs H --solveurs highs --temps 120 -j 3 --csv results/phase3/hybride_t120.csv --brut results/raw/phase3
python scripts/lancer_lot.py --instances "results/phase3/instances/grand/*.dzn" \
    --configs H,LNS,B --solveurs highs,cp-sat --temps 120 -j 3 --csv results/phase3/grand_t120.csv --brut results/raw/phase3
python scripts/lancer_lot.py --instances "results/phase3/instances/grand/*.dzn" \
    --configs H --solveurs highs,cp-sat --temps 300 -j 3 --csv results/phase3/grand_t300.csv --brut results/raw/phase3
# section 8 (environ 2 h 30)
sh results/phase3/nuit/lancer_nuit.sh && sh results/phase3/nuit/lancer_nuit2.sh
python results/phase3/nuit/analyser_nuit.py
# CP-SAT sur 4 fils (section 7)
python scripts/lancer_lot.py --instances "results/phase3/instances/base/grille_18x18_*_v2.dzn,results/phase3/instances/base/grille_24x24_*_v2.dzn" \
    --configs B --solveurs cp-sat --temps 120 -j 1 --fils 4 --csv results/phase3/fils4_t120.csv --brut results/raw/phase3_fils4
python scripts/lancer_lot.py --instances "results/phase3/instances/base/grille_18x18_*_v2.dzn" \
    --configs A+redondante=false+anti_echange=false --solveurs cp-sat --temps 120 -j 1 --fils 4 \
    --csv results/phase3/fils4_t120.csv --brut results/raw/phase3_fils4
```
