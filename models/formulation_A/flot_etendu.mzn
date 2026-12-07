% =============================================================================
% Formulation A : flot dans un réseau étendu dans le temps (lot L2), version 2
%
% Usage :
%   minizinc --solver cp-sat models/formulation_A/flot_etendu.mzn \
%            <instance>.dzn <parametres>.dzn
%
% <instance>.dzn suit le format commun (models/data.dzn).
% <parametres>.dzn donne safety_margin et arc_capacity (voir data/params_defaut.dzn).
%
% Conventions (partagées avec la formulation B, voir models/README.md) :
%   - pas de temps k = 0..K, instant t_k = alert_delay + k * travel_time_step (minutes) ;
%   - un pas = un déplacement vers une cellule voisine (4-voisinage) ;
%   - la cellule c est praticable au pas k si t_k <= fire_arrival[c] - safety_margin ;
%   - une personne est sauvée quand elle entre dans un abri (la cellule de l'abri doit
%     être praticable à cet instant) ;
%   - objectif lexicographique : max personnes sauvées, puis min makespan (pas du
%     dernier abri atteint), agrégé en  sauves * (K + 1) - makespan.
%
% Changements par rapport à la v1 (flot_etendu_v1.mzn), étape 13 du plan :
%   1. Compilation : voisins indexés par direction (plus de balayage de tous les arcs),
%      relaxations early/late arrêtées au point fixe. La v1 coûtait O(N^3) à la
%      compilation (358 s pour une grille 18x18), la v2 O(N * diamètre).
%   2. Bornes serrées : occ, wait, drop, x et s bornés par ce qui peut réellement
%      arriver dans la cellule ; borne supérieure des sauvés (cellules d'où un abri est
%      atteignable) ; borne inférieure du makespan.
%   3. Contrainte redondante (sorties cumulées <= entrées cumulées) écrite avec des
%      variables cumulées : O(N K) termes au lieu de O(N K^2).
%   4. Bris de symétrie / dominance : pas d'échange simultané sur un arc et son arc
%      inverse (aller-retour au même pas = attendre).
%   5. Stratégie de recherche revue pour Chuffed : glouton pas par pas, sans échec
%      jusqu'à la première solution.
%   6. Options pour une résolution lexicographique en deux phases (modèle « AL » de
%      scripts/resoudre.py) : max sauvés seul (un problème de flot), puis recherche
%      dichotomique du makespan avec un horizon d'abri réduit (mk_max).
% =============================================================================

% ---------- Données du format commun ----------
int: rows;
int: cols;
array[1..rows, 1..cols] of int: population;
int: n_shelters;
array[1..n_shelters] of int: shelter_row;
array[1..n_shelters] of int: shelter_col;
array[1..n_shelters] of int: shelter_capacity;
array[1..rows, 1..cols] of int: fire_arrival;
int: alert_delay;
int: travel_time_step;
int: horizon;

% ---------- Paramètres hors format (fichier de paramètres) ----------
int: safety_margin;   % minutes de marge avant l'arrivée du feu
int: arc_capacity;    % personnes par pas de temps sur un arc orienté

% ---------- Options de modélisation (pour les expériences d'ablation) ----------
% Paramètres optionnels : absents = modèle complet. Ex. -D "redondante=false;".
opt bool: redondante;      % contrainte cumulée sorties <= entrées (défaut true)
opt bool: anti_echange;    % pas d'aller-retour simultané sur un arc (défaut true)
opt int: recherche;        % 0 = annotations v1, 1 = annotations v2 (défaut), 2 = aucune
bool: opt_redondante = if occurs(redondante) then deopt(redondante) else true endif;
bool: opt_anti_echange = if occurs(anti_echange) then deopt(anti_echange) else true endif;
int: opt_recherche = if occurs(recherche) then deopt(recherche) else 1 endif;
% Décomposition lexicographique (pilotée par scripts/resoudre.py, modèle « AL ») :
opt int: objectif;         % 0 = sauves * (K + 1) - makespan (défaut), 1 = sauvés seulement,
                           % 2 = aucune (première solution réalisable)
opt int: mk_max;           % personne n'entre dans un abri après ce pas (réduit le réseau)
opt int: sauves_min;       % au moins ce nombre de sauvés
int: opt_objectif = if occurs(objectif) then deopt(objectif) else 0 endif;

% ---------- Indices dérivés ----------
int: N = rows * cols;
set of int: CELL = 1..N;
function int: cid(int: r, int: c) = (r - 1) * cols + c;
array[CELL] of int: row_of = [r | r in 1..rows, c in 1..cols];
array[CELL] of int: col_of = [c | r in 1..rows, c in 1..cols];
array[CELL] of int: pop   = [population[r, c] | r in 1..rows, c in 1..cols];
array[CELL] of int: fire  = [fire_arrival[r, c] | r in 1..rows, c in 1..cols];
int: total_pop = sum(pop);

set of int: SH = 1..n_shelters;
array[SH] of int: shelter_cell = [cid(shelter_row[j], shelter_col[j]) | j in SH];
array[CELL] of bool: is_shelter = [exists(j in SH)(shelter_cell[j] = c) | c in CELL];

int: K = (horizon - alert_delay) div travel_time_step;
set of int: STEP = 0..K;
% Dernier pas d'entrée dans un abri (K sauf si mk_max le réduit)
int: K_abri = if occurs(mk_max) then max(-1, min(K, deopt(mk_max))) else K endif;
function int: instant(int: k) = alert_delay + k * travel_time_step;

% Directions : nord, sud, ouest, est (même ordre que la v1 et que chemins_B.py)
set of int: DIR = 1..4;
array[DIR] of int: DR = [-1, 1, 0, 0];
array[DIR] of int: DC = [0, 0, -1, 1];
array[DIR] of int: OPP = [2, 1, 4, 3];
% nbr[c, d] : voisin de c dans la direction d (0 s'il n'existe pas)
array[CELL, DIR] of int: nbr = array2d(CELL, DIR,
  [ if row_of[c] + DR[d] in 1..rows /\ col_of[c] + DC[d] in 1..cols
    then cid(row_of[c] + DR[d], col_of[c] + DC[d]) else 0 endif
  | c in CELL, d in DIR ]);
array[CELL] of int: deg = [ sum(d in DIR)(nbr[c, d] > 0) | c in CELL ];

% Dernier pas où la cellule est praticable (-1 si jamais)
array[CELL] of int: last_safe =
  [ if fire[c] - safety_margin - alert_delay < 0 then -1
    else min(K, (fire[c] - safety_margin - alert_delay) div travel_time_step) endif
  | c in CELL ];

% Réduction du réseau (prétraitement, mêmes définitions que la v1) :
%   early[c] = premier pas où quelqu'un peut être en c (depuis une cellule peuplée) ;
%   late[c]  = dernier pas où l'on peut être en c et encore atteindre un abri à temps.
% Relaxations de Bellman-Ford sur la grille, arrêtées au point fixe.
int: INF = K + 1;
function array[CELL] of int: relax_early(array[CELL] of int: e) =
  let { array[CELL] of int: e2 =
          [ min([e[c]] ++ [ e[nbr[c, d]] + 1 | d in DIR
                            where nbr[c, d] > 0 /\ e[nbr[c, d]] < INF
                               /\ e[nbr[c, d]] + 1 <= last_safe[c] ])
          | c in CELL ] }
  in if e2 = e then e else relax_early(e2) endif;
function array[CELL] of int: relax_late(array[CELL] of int: l) =
  let { array[CELL] of int: l2 =
          [ max([l[c]] ++ [ min(last_safe[c], l[nbr[c, d]] - 1) | d in DIR where nbr[c, d] > 0 ])
          | c in CELL ] }
  in if l2 = l then l else relax_late(l2) endif;
array[CELL] of int: early = relax_early(
  [ if pop[c] > 0 /\ last_safe[c] >= 0 then 0 else INF endif | c in CELL ]);
array[CELL] of int: late = relax_late(
  [ if is_shelter[c] then min(last_safe[c], K_abri) else -1 endif | c in CELL ]);

% live[c,k] : des personnes peuvent utilement se trouver en c au pas k
function bool: live(int: c, int: k) = early[c] <= k /\ k <= late[c];
% arc (c, d) utilisable pendant le pas k
function bool: arc_ok(int: c, int: d, int: k) =
  nbr[c, d] > 0 /\ live(c, k) /\ live(nbr[c, d], k + 1);

% Bornes : ce qui peut se trouver en c au pas k (population de départ + entrées
% maximales par les arcs vivants jusque-là), et la population qui peut être sauvée.
% Nombre de pas kk < k où l'arc n -> c est utilisable : live(n, kk) /\ live(c, kk + 1),
% c.-à-d. kk dans [max(early[n], early[c] - 1), min(late[n], late[c] - 1, k - 1)].
function int: nb_pas_entree(int: n, int: c, int: k) =
  max(0, min([late[n], late[c] - 1, k - 1]) - max([early[n], early[c] - 1, 0]) + 1);
array[CELL, STEP] of int: ub_occ = array2d(CELL, STEP,
  [ if k = 0 then pop[c]
    elseif not live(c, k) then 0
    else min(total_pop,
             (if live(c, 0) then pop[c] else 0 endif)
             + arc_capacity * sum(d in DIR where nbr[c, d] > 0)(nb_pas_entree(nbr[c, d], c, k)))
    endif
  | c in CELL, k in STEP ]);
int: pop_sauvable = sum(c in CELL where live(c, 0))(pop[c]);
int: ub_sauves = min(pop_sauvable, sum(shelter_capacity));
% Personne ne peut entrer dans un abri avant d'y être arrivé
int: lb_makespan = if ub_sauves = 0 then 0
                   else min([early[shelter_cell[j]] | j in SH where early[shelter_cell[j]] < INF] ++ [K])
                   endif;

% ---------- Variables ----------
array[CELL, STEP] of var 0..total_pop: occ;            % présents en c au pas k
array[CELL, STEP] of var 0..total_pop: drop;           % renoncent (non évacués) en c au pas k
array[CELL, 0..K-1] of var 0..total_pop: wait;         % restent en c de k à k+1
array[CELL, DIR, 0..K-1] of var 0..arc_capacity: x;    % flot de c vers nbr[c,d] pendant le pas k
array[SH, STEP] of var 0..total_pop: s;                % entrent dans l'abri j au pas k

% ---------- Bornes et réduction du réseau ----------
constraint forall(c in CELL, k in STEP)(occ[c, k] <= ub_occ[c, k]);
constraint forall(c in CELL, k in STEP)(drop[c, k] <= ub_occ[c, k]);
constraint forall(c in CELL, k in 0..K-1)(wait[c, k] <= min(ub_occ[c, k], ub_occ[c, k + 1]));
constraint forall(c in CELL, d in DIR, k in 0..K-1)(
  if arc_ok(c, d, k) then x[c, d, k] <= ub_occ[c, k] else x[c, d, k] = 0 endif);
constraint forall(j in SH, k in STEP)(
  if live(shelter_cell[j], k) /\ k <= K_abri then
    s[j, k] <= min(shelter_capacity[j], ub_occ[shelter_cell[j], k])
  else s[j, k] = 0 endif);
% On ne reste en c que si c est encore utile au pas suivant
constraint forall(c in CELL, k in 0..K-1 where not live(c, k + 1))(wait[c, k] = 0);
% Renoncer n'a de sens qu'au départ ou au dernier pas utile de la cellule (bris de
% symétrie : attendre puis renoncer revient au même que renoncer plus tôt).
constraint forall(c in CELL, k in STEP where k > 0 /\ k != late[c])(drop[c, k] = 0);

% ---------- Flot ----------
function var int: sortie(int: c, int: k) =       % arcs sortants de c pendant le pas k
  sum(d in DIR where arc_ok(c, d, k))(x[c, d, k]);
function var int: entree(int: c, int: k) =       % arcs entrants dans c pendant le pas k
  sum(d in DIR where nbr[c, d] > 0 /\ arc_ok(nbr[c, d], OPP[d], k))(x[nbr[c, d], OPP[d], k]);
function var int: abri(int: c, int: k) =
  sum(j in SH where shelter_cell[j] = c)(s[j, k]);

% Population initiale
constraint forall(c in CELL)(occ[c, 0] = pop[c]);

% Conservation : ce qui est en c au pas k part, attend, entre dans un abri ou renonce
constraint forall(c in CELL, k in 0..K-1)(
  occ[c, k] = wait[c, k] + drop[c, k] + sortie(c, k) + abri(c, k));
% Au dernier pas, on entre dans un abri ou on renonce
constraint forall(c in CELL)(occ[c, K] = drop[c, K] + abri(c, K));
% Arrivées
constraint forall(c in CELL, k in 0..K-1)(occ[c, k + 1] = wait[c, k] + entree(c, k));

% Capacité des abris
array[SH] of var 0..total_pop: sauves_abri;
constraint forall(j in SH)(
  sauves_abri[j] = sum(k in STEP)(s[j, k]) /\ sauves_abri[j] <= shelter_capacity[j]);

% ---------- Objectif ----------
var 0..ub_sauves: sauves = sum(sauves_abri);
constraint occurs(sauves_min) -> sauves >= deopt(sauves_min);
var lb_makespan..max(lb_makespan, K_abri): makespan;
constraint forall(j in SH, k in STEP where live(shelter_cell[j], k) /\ k > lb_makespan)(
  s[j, k] > 0 -> makespan >= k);
% makespan est exactement le pas de la dernière entrée (ou lb_makespan si elle est plus
% tôt) : le maximiser n'aurait pas de sens, l'objectif le pousse vers le bas.

% Redondante : tout le monde est soit sauvé, soit perdu
constraint sauves + sum(drop) = total_pop;

% Redondante (renforce beaucoup la propagation, surtout pour Chuffed) : on ne peut pas
% faire sortir d'une cellule, jusqu'au pas k, plus de personnes qu'il n'y en a eu.
% Écrite avec des sommes cumulées (O(N K) termes au lieu de O(N K^2) dans la v1).
array[CELL, STEP] of var 0..total_pop: cum_sortie;  % sorties cumulées jusqu'au pas k inclus
array[CELL, STEP] of var 0..total_pop: cum_entree;  % entrées cumulées jusqu'au pas k inclus
constraint opt_redondante -> forall(c in CELL, k in STEP)(
  cum_sortie[c, k] = (if k > 0 then cum_sortie[c, k - 1] else 0 endif)
                     + drop[c, k] + abri(c, k) + (if k < K then sortie(c, k) else 0 endif)
  /\ cum_entree[c, k] = (if k > 0 then cum_entree[c, k - 1] else 0 endif)
                        + (if k < K then entree(c, k) else 0 endif)
  /\ cum_sortie[c, k] <= pop[c] + (if k > 0 then cum_entree[c, k - 1] else 0 endif));
constraint opt_redondante -> forall(c in CELL)(cum_sortie[c, K] = pop[c] + cum_entree[c, K - 1]);
constraint (not opt_redondante) -> forall(c in CELL, k in STEP)(cum_sortie[c, k] = 0 /\ cum_entree[c, k] = 0);

% Dominance : un aller-retour au même pas sur un arc équivaut à attendre des deux côtés.
constraint opt_anti_echange -> forall(c in CELL, d in {2, 4}, k in 0..K-1
                                  where arc_ok(c, d, k) /\ arc_ok(nbr[c, d], OPP[d], k))(
  x[c, d, k] = 0 \/ x[nbr[c, d], OPP[d], k] = 0);

% ---------- Stratégie de recherche ----------
% Distance (en pas) à l'abri le plus proche, pour repérer les arcs qui « descendent ».
function array[CELL] of int: relax_dist(array[CELL] of int: h) =
  let { array[CELL] of int: h2 =
          [ min([h[c]] ++ [ h[nbr[c, d]] + 1 | d in DIR where nbr[c, d] > 0 ]) | c in CELL ] }
  in if h2 = h then h else relax_dist(h2) endif;
array[CELL] of int: dist_abri = relax_dist([ if is_shelter[c] then 0 else N endif | c in CELL ]);
function bool: descente(int: c, int: d) = dist_abri[nbr[c, d]] < dist_abri[c];

% v1 : dans l'ordre du temps, le plus de monde possible sur les arcs qui descendent,
%      puis les abris, puis les autres arcs, puis les renoncements. Les arcs qui ne
%      descendent pas ne sont décidés qu'à la fin : tant qu'ils sont libres, la
%      population des cellules aux pas suivants n'est pas fixée et la descente gloutonne
%      échoue (Chuffed ne trouve aucune solution en 60 s dès la grille 8x8).
% v2 : glouton « pas par pas » : au pas k, on remplit les abris, puis on pousse le plus
%      de monde possible sur les arcs qui descendent, puis on met les autres arcs à 0.
%      Quand le pas k est entièrement décidé, la population de chaque cellule au pas
%      k + 1 est fixée ; chaque valeur max est alors réalisable (attendre puis renoncer
%      est toujours permis), donc la première descente se fait sans aucun échec.
ann: strategie =
  if opt_recherche = 0 then
    seq_search([
      int_search([x[c, d, k] | k in 0..K-1, c in CELL, d in DIR where arc_ok(c, d, k) /\ descente(c, d)],
                 input_order, indomain_max),
      int_search([s[j, k] | k in STEP, j in SH], input_order, indomain_max),
      int_search([x[c, d, k] | k in 0..K-1, c in CELL, d in DIR where arc_ok(c, d, k) /\ not descente(c, d)],
                 input_order, indomain_min),
      int_search([drop[c, k] | k in STEP, c in CELL], input_order, indomain_min)])
  elseif opt_recherche = 1 then
    seq_search(
      [ seq_search([
          int_search([s[j, k] | j in SH where live(shelter_cell[j], k)], input_order, indomain_max),
          int_search([x[c, d, k] | c in CELL, d in DIR where k < K /\ arc_ok(c, d, k) /\ descente(c, d)],
                     input_order, indomain_max),
          int_search([x[c, d, k] | c in CELL, d in DIR where k < K /\ arc_ok(c, d, k) /\ not descente(c, d)],
                     input_order, indomain_min)])
      | k in STEP ] ++
      [ int_search([drop[c, k] | k in STEP, c in CELL], input_order, indomain_min),
        int_search([makespan], input_order, indomain_min)])
  else
    seq_search([])
  endif;

solve :: strategie maximize
  if opt_objectif = 1 then sauves
  elseif opt_objectif = 2 then 0
  else sauves * (K + 1) - makespan endif;

% ---------- Sortie (JSON sur une ligne, lu par scripts/resoudre.py) ----------
function string: rc(int: c) = "[" ++ show(row_of[c]) ++ "," ++ show(col_of[c]) ++ "]";

output [
  "{\"modele\":\"A\"",
  ",\"sauves\":", show(sauves),
  ",\"perdus\":", show(total_pop - fix(sauves)),
  ",\"population\":", show(total_pop),
  ",\"makespan_pas\":", show(max([0] ++ [k | j in SH, k in STEP where fix(s[j, k]) > 0])),
  ",\"makespan_min\":", show(alert_delay
                             + max([0] ++ [k | j in SH, k in STEP where fix(s[j, k]) > 0]) * travel_time_step),
  ",\"K\":", show(K),
  ",\"mouvements\":[",
  join(",", [ "[" ++ show(k) ++ "," ++ rc(c) ++ "," ++ rc(nbr[c, d])
              ++ "," ++ show(x[c, d, k]) ++ "]"
            | k in 0..K-1, c in CELL, d in DIR where arc_ok(c, d, k) /\ fix(x[c, d, k]) > 0 ]),
  "],\"arrivees\":[",
  join(",", [ "[" ++ show(k) ++ "," ++ show(j) ++ "," ++ show(s[j, k]) ++ "]"
            | k in STEP, j in SH where fix(s[j, k]) > 0 ]),
  "]}\n"
];
