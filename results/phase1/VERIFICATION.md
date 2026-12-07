# Vérification et test de bout en bout de la phase 1

4 décembre 2026. Branche de test : `claude/project-thread-awke89` (PR #2 + branche `l1-feu-abris` de Léo fusionnées, plus `scripts/test_bout_en_bout.py`). Rien n'a été modifié dans le Drive.

## 1. Inventaire

**Drive « projet optimisation combinatoire »**
- `Plan_projet_evacuation_IFT7020` (Google Doc, plan de référence)
- `Projet de recherche IFT-7020.pdf` (énoncé), `Synthèse thèse Zhou - Noah`
- `Projet de recherche - Rapport final` (Google Doc, Samuel, 3 déc.) : page de titre, introduction, description du problème. Les sections « Approches proposées » et suivantes sont vides.
- Dossier `projets Minizinc` (Samuel) : `wildFireGrid.mzn` (2 déc., générateur de grille à la Zhou) et `data.dzn` (identique à `models/data.dzn` du repo).

**GitHub**
- `main` : squelette, format `.dzn`, gabarit LaTeX du rapport. Rien n'est fusionné depuis le 21 nov.
- `l1-feu-abris` (Léo, étape 9) : Dijkstra du feu, placement des abris, 6 tests. **Pas de PR ouverte.**
- PR #2 (Noah, étape 10) : modèles A et B, mini-instances, 15 tests. **Toujours ouverte, non relue.**

## 2. Livrables de la phase 1

| Étape | Qui | État |
|---|---|---|
| 7. Générateur paramétrable | Samuel | **Partiel.** `wildFireGrid.mzn` est sur le Drive seulement. Paramètres : vent (8 directions) et vitesse (4 niveaux). Taille de grille (8×8), ignition (bloc central) et distribution de population sont figées. |
| 8. Grilles uniformes fine/grossière + Zhou | Samuel | **Manque l'uniforme.** Seule la grille de Zhou (taille de cellule = vitesse × 6 h) existe. |
| 9. Feu (Dijkstra) + abris | Léo | Fait, branche `l1-feu-abris`, non fusionnée. |
| 10. Modèles A et B + mini-instance | Noah | Fait, PR #2, non fusionnée. |
| 11. Vérificateur indépendant | Léo | **Absent** (ni Drive ni repo). Le test utilise le contrôle minimal de `test_modeles.rejouer`. |

Jalon du 23 nov. : les deux modèles résolvent la mini-instance (oui), le vérificateur valide (non, il n'existe pas).

## 3. Problèmes trouvés dans le générateur de Samuel

1. **Champs manquants.** La sortie n'a ni `alert_delay` ni `travel_time_step`, alors qu'ils font partie du format figé. Les modèles A et B refusent l'instance telle quelle (« variable `alert_delay` must be defined »). Le test les ajoute (60 min et 30 min, valeurs à choisir en équipe).
2. **Commande de l'en-tête cassée.** `-D "wind=NW; speed_idx=4;"` donne « multiple assignment », car `wind` et `speed_idx` ont des valeurs par défaut dans le fichier. Le test retire ces deux valeurs par défaut dans une copie temporaire.
3. **Population non menacée qui remplit les abris (le plus important).** `population` contient tous les habitants, y compris ceux des cellules que le feu n'atteint jamais, alors que la capacité des abris est calculée sur 70 % de la population menacée seulement. Les abris sont placés sur des cellules sûres et très peuplées. Résultat : les modèles « sauvent » les habitants de la cellule de l'abri au pas 0 et la capacité est pleine sans évacuer personne de menacé. Exemple NW, vitesse 2 : 3 318 sauvés, tous arrivés au pas 0 dans les 3 abris. Il faut trancher : soit le générateur écrit seulement la population à évacuer (`to_evacuate` des cellules menacées, 0 ailleurs), soit les modèles comptent comme sauvée toute personne dans une cellule jamais atteinte.
4. Mineurs : la commande de l'en-tête dit `grid_model.mzn` ; il faut Chuffed ou CP-SAT (Gecode marche aussi sur une installation normale) ; `land_value_k` et `initial_high_risk` sont calculés mais pas écrits.

## 4. Résultats

**Tests unitaires** : 21 sur 21 passent (15 de la PR #2, 6 de Léo), MiniZinc 2.9.3, Chuffed 0.13.2, CP-SAT 9.12.

**Bout en bout** (générateur → A et B → contrôle), 120 s par lancement, `arc_capacity` = population / 40. Chaque solution trouvée passe le contrôle (feu, capacités, conservation, objectif).

| Instance | Pop. | Menacée | Cap. abris | A Chuffed | A CP-SAT | B Chuffed | B CP-SAT |
|---|---|---|---|---|---|---|---|
| NW v1 | 261 | 5 | 3 | 3, opt. | 3, opt. | 3, opt. | 3, opt. |
| NW v2 | 15 834 | 5 530 | 3 318 | 3 318 | 3 318, opt. (pas 0) | 3 318 (pas 10) | 3 318, opt. (pas 4) |
| NW v3 | 122 339 | 72 006 | 45 357 | rien | 45 357, opt. | 44 802 | 45 357 |
| NW v4 | 218 779 | 157 867 | 103 872 | rien | 103 872, opt. | 103 538 | 103 869 |
| W v2 | 15 834 | 15 719 | 9 453 | rien | 9 453 (pas 45) | 9 427 | 9 453 |
| S v2 | 15 834 | 8 433 | 5 064 | rien | 5 064, opt. | 4 984 | 5 064 |

À cause du point 3, ces valeurs mesurent surtout la capacité des abris. Avec seulement la population menacée (NW v2, 5 530 personnes), A + CP-SAT trouve 3 318 sauvés mais finit au pas 46 sans prouver l'optimum en 120 s : c'est là que le problème devient réellement combinatoire.

Autres constats : B prend environ 47 s rien qu'à compiler sur le 8×8 (96 paquets, 888 chemins) ; A + Chuffed ne trouve rien en 120 s dès la vitesse 3.

## 5. À faire

- Samuel : ajouter `alert_delay` et `travel_time_step` à la sortie, corriger la population (point 3), ajouter la grille uniforme et mettre le générateur dans le repo.
- Léo : ouvrir une PR pour `l1-feu-abris` et livrer le vérificateur (étape 11).
- Équipe : relire et fusionner la PR #2 ; choisir `alert_delay`, `travel_time_step`, `safety_margin` et `arc_capacity` pour les instances générées.

Relancer : `python scripts/test_bout_en_bout.py <wildFireGrid.mzn> --temps 120`
