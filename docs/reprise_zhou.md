# Ce qu'on reprend de la thèse de Zhou (2019)

Source : Siqiong Zhou, *A Spatial Optimization Model for Resource Allocation for Wildfire Suppression
and Resident Evacuation*, mémoire de maîtrise, San José State University, 2019.
https://scholarworks.sjsu.edu/cgi/viewcontent.cgi?article=8569&context=etd_theses

Étape 1 du plan (phase 0). Lu à partir du texte extrait du PDF : les numéros de section sont fiables,
les numéros de page non. Les points marqués **(à vérifier)** viennent d'une figure ou d'une déduction,
pas d'une phrase explicite de la thèse.

---

## 0. Le constat principal

**La thèse ne contient pas de vrai modèle d'évacuation.** L'évacuation y est seulement un terme de
l'objectif : le nombre de résidents dans les cellules qui deviennent « à risque »
(`Obj1 = Σ_ω p_ω Σ_α DEN_αω · EVA_αω · Σ_t μ_αt^ω`). Il n'y a ni déplacement, ni temps de trajet,
ni capacité de route, ni abri, ni marge de sécurité, ni déclencheur d'évacuation.

Conséquences pour nous :

- Les formulations A et B (flot étendu dans le temps, affectation/ordonnancement) sont entièrement
  notre apport. On ne peut pas « reprendre » le modèle d'évacuation de Zhou, il n'existe pas.
- Tous les paramètres de mouvement (vitesse d'évacuation, capacités, abris, marge) sont à fixer par
  l'équipe (étape 3) ou à tirer d'une autre source.
- Ce qu'on reprend de Zhou : la **règle de discrétisation**, la **logique de propagation sur la grille**,
  quelques **paramètres** et des **hypothèses** de modélisation.

---

## 1. Règle de discrétisation (§ 2.4.1.3)

- **Période = 6 heures.**
- **Taille de cellule = distance parcourue par le feu en une période sans intervention.**
  Le feu avance donc d'exactement une cellule par période.
- Exemples de la thèse : 4 chains/h → cellules de 24 chains ; 36 chains/h → cellules de 216 chains
  (Fig. 8). En mètres (1 chain = 20,1168 m) : environ 483 m et 4,35 km.
- But affiché : garder **le même nombre de variables** d'un scénario à l'autre. Le nombre de cellules
  reste fixe (64), c'est la surface couverte qui change.

### Ce que ça implique pour la « grille de Zhou » chez nous

Pour une instance donnée (une seule vitesse de propagation), la grille de Zhou est **une grille
uniforme** dont le pas vaut `Δx = v × Δt`. Ce qui la distingue de nos grilles uniformes fine et
grossière, c'est le **couplage pas spatial / pas temporel** : le feu franchit exactement une cellule par
pas de temps, alors que sur une grille uniforme quelconque les temps d'arrivée viennent du Dijkstra.

À décider (étape 3) : est-ce qu'on garde ce couplage tel quel, ou est-ce qu'on prend la vitesse
**selon la direction** (vent) pour obtenir des cellules de tailles différentes ? Zhou ne le fait pas.

### Tension avec l'évacuation

Une période de 6 h est beaucoup trop grossière pour un plan d'évacuation (qui se joue en minutes ou en
heures). Mais si on applique la règle avec un pas plus fin, la cellule devient minuscule
(4 chains/h × 15 min = 1 chain ≈ 20 m). Deux options à trancher :

1. Découpler : pas spatial selon Zhou (période de référence de 6 h ou autre), pas temporel de
   l'évacuation plus fin.
2. Garder le couplage avec un pas de temps intermédiaire (ex. 1 h) et des vitesses de feu élevées.

---

## 2. Paramètres réutilisables

| Paramètre | Valeur chez Zhou | Source | Usage possible chez nous |
|---|---|---|---|
| Durée d'une période | 6 h | § 2.4.1.3 | Base de la règle de discrétisation |
| Vitesses de propagation | 4, 12, 24, 36 chains/h | Tableau 1 | Familles d'instances (vitesse du feu) |
| Directions de vent | 8 (N, NE, E, …) | Tableau 1 | Paramètre du générateur |
| Scénarios | 32 (8 directions × 4 vitesses), probabilités tirées des vents d'octobre 2008–2017 (KSJC) | § 2.4.1.2, Éq. 35 | Choisir des scénarios réalistes ; pas de stochastique chez nous |
| Grille du cas d'étude | 64 cellules (8 × 8), indexées 0–63 | § 2.4.1.7, Fig. 8 | Taille de référence pour la grille de Zhou |
| Point d'ignition | jonction des cellules 27, 28, 35, 36 (centre de la grille), début de la période 1 | § 2.4.1.7 | Instance de référence |
| Pourcentage d'évacuation EVA | 82 %, 86 %, 90 %, 94 % pour feux lents, moyens, rapides, extrêmes (d'après Paveglio et al., 2014) | § 2.4.1.6 | Population à évacuer = `round(pop × EVA)` |
| Correspondance EVA ↔ vitesse | 4→82 %, 12→86 %, 24→90 %, 36→94 % **(à vérifier : déduite, non écrite)** | — | Idem |
| Population par cellule | « estimée selon la taille de cellule et les données de recensement », pas de formule | § 2.4.1.6 | Nous : densité × aire, ou distribution générée |
| Mini-démo | grille 4 × 4, 3 périodes de 1 h, 20 chains/h | § 2.3.3 | Inspiration pour notre mini-instance (~10 cellules) |
| Résultat de référence | 1 408 résidents à risque à l'optimum de Obj1 | § 2.4.2 | Ordre de grandeur pour le rapport |
| Taille / résolution | Gurobi 7.5.1, ~2,4 M variables, ~2,7 M contraintes, 114–176 s | § 2.4.2, Tableau 12 | Point de comparaison (autre problème, autre solveur) |

---

## 3. Hypothèses à reprendre

- **Cellules homogènes** : population et valeurs réparties uniformément dans la cellule (§ 3.2).
- **Propagation aux cellules adjacentes seulement**, depuis les cellules « au vent » vers celles
  « sous le vent » (§ 2.3.1).
- **Voisinage à 8** : la Fig. 4 montre trois cellules sous le vent pour un vent d'ouest et de
  nord-ouest, donc les diagonales comptent **(à vérifier : déduit de la figure)**.
- **Vent constant** (direction et vitesse) après l'ignition (§ 3.2).
- **Une cellule à risque non traitée brûle à la période suivante** (contrainte 13). La fenêtre pour
  évacuer est donc d'une période. Chez nous, sans lutte, ça revient à : temps d'arrivée du feu
  = temps où la cellule devient à risque + 1 période.
- **Chaque cellule devient à risque au plus une fois** (contraintes 17–22) : les résidents sont
  comptés une seule fois.
- **Les évacués ne reviennent pas** avant la fin du feu (§ 2.3.1).
- **Vies humaines ≫ biens** : programmation par objectifs avec P1 ≫ P2. Ça justifie notre objectif
  lexicographique (personnes évacuées d'abord, puis temps total).

---

## 4. Ce qu'on ne reprend pas

- L'allocation des ressources de lutte : stations, engins, équipes, taux de suppression, coûts,
  budget (hors périmètre, ou extension optionnelle après le 1er déc.).
- L'objectif 2 (coûts et pertes matérielles) et la programmation par objectifs.
- L'aspect stochastique (moyenne sur 32 scénarios) : chez nous, une instance = un scénario.
- La logique « au vent / sous le vent » codée en big-M dans le modèle : on la remplace par des temps
  d'arrivée précalculés (Dijkstra) donnés en entrée.

---

## 5. Ce que Zhou ne fournit pas (à fixer à l'étape 3)

- Temps de trajet entre cellules et vitesse de déplacement des évacués.
- Capacité des arcs (personnes par pas de temps).
- Emplacement et capacité des abris / zones sûres.
- Marge de sécurité avant l'arrivée du feu.
- Horizon de temps et granularité temporelle de l'évacuation.
- Correspondance vitesse du vent → vitesse de propagation (Zhou renvoie au *NWCG Fireline Handbook*
  sans donner les valeurs).

Limites citées par Zhou (§ 3.2), utiles pour la discussion du rapport : le trafic et le moment du feu
influencent fortement l'évacuation et ne sont pas modélisés ; les effets de la fumée ne sont pas pris en
compte ; le vent est supposé constant.

---

## 6. Incohérences relevées dans la thèse

- § 2.4.1.2 donne des taux de suppression requis de 4, 36, 144 et 324 chains/h, alors que le
  Tableau 1 donne des vitesses de 4, 12, 24 et 36 chains/h. Le lien entre les deux n'est pas expliqué.
- L'optimum de Obj2 vaut « 90,2785 M$ » dans le texte et « 9,02805 × 10⁷ » dans le Tableau 11.

Sans impact sur l'évacuation, mais à ne pas citer sans vérifier.
