# Planification de l'évacuation face aux feux de forêt

Projet de session IFT-7020 – Optimisation combinatoire (Université Laval, automne 2026).

Équipe : Noah Baptiste Émile Gounet, Kokou Joël Agbogan, Léo Lucidor, Samuel Lavoie.
Remise du rapport : 13 décembre 2026 (10 pages max).

## Question de recherche (provisoire)

Quelle formulation et quel solveur permettent de calculer un plan d'évacuation optimal ou quasi optimal
face à un feu qui se propage, et comment la résolution de la grille influe-t-elle sur le temps de
résolution et la qualité du plan ?

Deux formulations MiniZinc sont comparées, avec Chuffed et OR-Tools CP-SAT :

- **A – Flot dans un réseau étendu dans le temps** (`models/formulation_A/`)
- **B – Affectation et ordonnancement** avec chemins précalculés et contrainte cumulative (`models/formulation_B/`)

Objectif lexicographique : maximiser le nombre de personnes évacuées à temps, puis minimiser le temps
total d'évacuation. Tout est en entiers.

## Arborescence

```
data/        Instances .dzn (générées et mini-instances faites à la main)
  mini/        Mini-instances (~10 cellules) dont on connaît la solution
  instances/   Instances générées par scripts/ (non versionnées si trop lourdes)
models/      Modèles MiniZinc
  formulation_A/   Flot étendu dans le temps (L2)
  formulation_B/   Affectation / ordonnancement (L3)
scripts/     Python : générateur, discrétisations, propagation du feu, vérificateur, lancement en lot
results/     Sorties brutes et CSV des campagnes d'expériences
report/      Rapport LaTeX (sections/, figures/)
docs/        Notes internes (reprise de la thèse de Zhou, décisions d'équipe)
```

## Lots de travail

| Lot | Contenu | Dossiers |
|-----|---------|----------|
| L1 – Données et instances | Générateur, grilles uniforme et de Zhou, temps d'arrivée du feu (Dijkstra), export .dzn | `scripts/`, `data/` |
| L2 – Formulation A | Modèle « flot étendu dans le temps » | `models/formulation_A/` |
| L3 – Formulation B | Chemins précalculés + modèle « affectation / ordonnancement » | `models/formulation_B/`, `scripts/` |
| L4 – Validation, expériences | Vérificateur indépendant, lancement en lot, graphes | `scripts/`, `results/` |
| Rédaction | Chaque lot rédige sa section | `report/sections/` |

## Installation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

MiniZinc ≥ 2.8 avec les solveurs Chuffed et OR-Tools CP-SAT. Pour vérifier son installation
(étape 6 du plan) :

```bash
./scripts/check_solvers.sh
```

## Conventions

- **Entiers partout** dans les modèles (Chuffed gère mal les flottants) : temps en pas de temps entiers,
  populations en personnes.
- **Nommage des instances** : `<grille>_<taille>_<graine>.dzn`, par exemple `uniforme-fine_20x20_s01.dzn`,
  `zhou_8x8_s03.dzn`.
- **Format de données** : figé par l'exemple commenté `data/mini/exemple_commente.dzn` (étape 4 du plan).
  Toute modification du format passe par une discussion d'équipe.
- **Résultats** : un CSV par campagne dans `results/`, une ligne par (instance, modèle, solveur, graine).

## Flux Git

- `main` reste toujours fonctionnelle : on n'y pousse pas directement.
- Une branche par lot ou par tâche : `l1-generateur`, `l2-modele-A`, `l3-modele-B`, `l4-verificateur`,
  `rapport-intro`, etc.
- Pull request vers `main`, relue par au moins une autre personne.
- Messages de commit courts au présent : « Ajoute la propagation Dijkstra », « Corrige la capacité des arcs ».

## Jalons

| Date | Jalon |
|------|-------|
| 16 nov. | Cadrage terminé, format de données figé, dépôt en place |
| 23 nov. | Les deux modèles résolvent la mini-instance, le vérificateur valide les solutions |
| 1er déc. | Gel des modèles |
| 6 déc. | Campagnes d'expériences terminées |
| 10 déc. | Brouillon complet du rapport |
| 13 déc. | Remise |
