# Synthèse — Modélisation de l'évacuation face aux catastrophes naturelles
Référence : Zhou, S. (2019). A Spatial Optimization Model for Resource Allocation for Wildfire Suppression and Resident Evacuation.
## 1. Modélisation de la propagation du feu
Pour la première partie de notre projet, nous avons choisi de reprendre la méthode proposée par Zhou (2019) pour représenter le territoire et simuler la propagation des incendies de forêt.

Nous utiliserons donc les principes de discrétisation spatiale et de propagation du feu présentés dans sa thèse, que nous implémenterons directement. Cette simulation servira ensuite de base à notre modèle d'optimisation de l'évacuation.
## 2. Modélisation de l'évacuation par Zhou
Dans sa thèse, Zhou propose un modèle d'optimisation qui cherche à minimiser deux éléments : le nombre de personnes exposées au danger et les coûts liés à la lutte contre l'incendie ainsi qu'aux pertes matérielles.

Concernant l'évacuation, son objectif est principalement de réduire le nombre de personnes qui devront être évacuées, plutôt que d'organiser directement leur déplacement.

### Prise en compte de la population
Chaque cellule du territoire possède une population estimée à partir de données géographiques et démographiques. Zhou associe également à chaque cellule un pourcentage d'évacuation qui dépend de la vitesse de propagation du feu.

Dans son étude de cas, les pourcentages sont de 82 %, 86 %, 90 % et 94 %, allant respectivement d'un feu à propagation lente à un feu extrêmement rapide.

Le nombre de personnes concernées par une évacuation est alors calculé de la manière suivante :
Personnes à évacuer = Population de la cellule × Pourcentage d'évacuation

Par exemple, si une cellule contient 200 habitants et que le pourcentage d'évacuation est de 90 %, le modèle considère que 180 personnes doivent être évacuées si cette cellule devient dangereuse.

### Fonctionnement de l'optimisation
Le modèle suit la propagation du feu afin d'identifier les cellules qui deviennent dangereuses au cours du temps.

Il cherche ensuite à répartir les ressources de lutte contre l'incendie de manière à protéger certaines cellules et ainsi limiter le nombre de personnes exposées.

### L'objectif concernant l'évacuation peut donc être résumé par :
Minimiser le nombre de personnes exposées au danger dans l'ensemble des scénarios d'incendie, en tenant compte de leur probabilité.

Ainsi, le modèle peut privilégier la protection d'une cellule fortement peuplée, puisque cela permet de réduire davantage le nombre de personnes à évacuer.

Zhou suppose également qu'une personne évacuée ne revient pas avant la fin de l'incendie, ce qui évite qu'elle soit comptabilisée plusieurs fois.
## 3. Limites du modèle de Zhou concernant l'évacuation
Bien que Zhou prenne en compte les populations menacées, son modèle ne cherche pas directement à organiser leur évacuation. Il présente donc plusieurs limites sur cet aspect.

**Absence de planification des déplacements**. Le modèle ne détermine pas les itinéraires que les habitants doivent emprunter, les destinations qu'ils doivent rejoindre ou les horaires auxquels ils doivent partir. Il ne permet donc pas de savoir comment les populations peuvent réellement être évacuées.

**Absence de contraintes de circulation**. La capacité des routes et les problèmes de congestion ne sont pas pris en compte. Pourtant, plusieurs populations peuvent être amenées à emprunter les mêmes routes, ce qui risque de ralentir fortement l'évacuation.

**Prise en compte limitée du temps**. Même si le modèle représente l'évolution du feu, il ne vérifie pas si les personnes disposent de suffisamment de temps pour quitter une zone avant que celle-ci devienne dangereuse.

**Représentation simplifiée des populations**. La population est répartie de manière uniforme à l'intérieur des cellules. Cette approximation peut entraîner une perte de précision, notamment lorsque certaines zones sont beaucoup plus peuplées que d'autres.

**Absence de mesure de la réussite des évacuations**. Le modèle cherche à limiter le nombre de personnes exposées, mais ne permet pas de déterminer combien d'entre elles pourraient réellement atteindre une zone sûre.

Ces limites s'expliquent notamment par le fait que le modèle de Zhou est principalement orienté vers l'allocation des ressources de lutte contre l'incendie, et non vers la planification des déplacements des populations.
## 4. Pistes d'amélioration pour notre projet

Notre projet pourrait prolonger le travail de Zhou en développant un modèle d'optimisation directement consacré à l'évacuation des populations.

### Plusieurs améliorations pourraient être envisagées.

**Planification des itinéraires**. Déterminer les chemins que les habitants doivent emprunter pour rejoindre des zones sûres, en tenant compte de leur position et des différentes destinations disponibles.

**Prise en compte de la propagation du feu**. Adapter les possibilités de déplacement à l'évolution de l'incendie, afin d'éviter que les habitants empruntent des routes ou traversent des cellules devenues dangereuses.

**Gestion des contraintes temporelles**. Prendre en compte le temps nécessaire pour effectuer les déplacements ainsi que le temps restant avant l'arrivée du feu, afin de déterminer quelles évacuations sont réalisables.

**Gestion de la congestion**. Tenir compte de la capacité limitée des routes pour éviter que trop de personnes soient dirigées vers les mêmes passages au même moment.

**Répartition des populations entre plusieurs zones sûres.** Considérer différentes destinations ainsi que leurs capacités d'accueil, afin de mieux répartir les personnes évacuées.

**Optimisation des évacuations**. Contrairement à Zhou, qui cherche à minimiser le nombre de personnes exposées, notre objectif pourrait être de maximiser le nombre de personnes effectivement évacuées en sécurité, tout en réduisant le temps nécessaire à leur évacuation.

### Vers un modèle indépendant du type de catastrophe
Une autre extension intéressante serait de développer un modèle d'évacuation qui ne dépend pas directement du type de catastrophe considéré.

L'idée serait de séparer complètement la simulation de la catastrophe et le calcul du plan d'évacuation.

Dans un premier temps, un simulateur fournirait les informations concernant l'évolution du danger, notamment les cellules touchées, le moment où elles deviennent dangereuses et éventuellement leur niveau de risque.

Notre modèle utiliserait ensuite ces informations pour proposer un plan d'évacuation, sans avoir besoin de connaître les mécanismes physiques responsables de la catastrophe.

Ainsi, le même modèle pourrait être utilisé pour différents types de catastrophes, comme un incendie de forêt, un tsunami, une éruption volcanique, une menace chimique ou encore une rupture de barrage, à condition que les informations nécessaires soient disponibles.

Cette séparation permettrait également de remplacer ou d'améliorer le simulateur sans avoir à modifier le modèle d'optimisation de l'évacuation.

Dans le cadre de notre projet, nous pourrions commencer avec la simulation des feux de forêt basée sur Zhou, tout en concevant notre modèle d'évacuation pour qu'il puisse recevoir les résultats d'autres simulateurs par la suite.

Enfin, nous pourrions comparer différentes représentations spatiales afin d'étudier leur influence sur la qualité des plans d'évacuation et les performances des solveurs.
## 5. Conclusion
Le modèle de Zhou permet de représenter la propagation d'un incendie et d'estimer les populations exposées au danger. Cependant, il ne propose pas de véritable planification de leur évacuation.
Notre projet viserait donc à reprendre sa méthode de simulation et à développer un modèle d'optimisation combinatoire permettant d'organiser les déplacements des populations en tenant compte de l'évolution du danger et des différentes contraintes liées à l'évacuation.
À plus long terme, l'objectif serait de rendre ce modèle indépendant du type de catastrophe, afin qu'il puisse utiliser les prédictions de différents simulateurs sans nécessiter de modification de son fonctionnement principal.

