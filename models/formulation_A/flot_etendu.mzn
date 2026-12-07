% =============================================================================
% Formulation A : flot dans un réseau étendu dans le temps (lot L2)
%
% Usage :
%   minizinc --solver chuffed models/formulation_A/flot_etendu.mzn \
%            <instance>.dzn <parametres>.dzn
%
% <instance>.dzn suit le format commun (models/data.dzn).
% <parametres>.dzn donne safety_margin et arc_capacity (voir data/params_defaut.dzn),
% deux valeurs absentes du format commun.
%
% Conventions (partagées avec la formulation B, voir models/README.md) :
%   - pas de temps k = 0..K, instant t_k = alert_delay + k * travel_time_step (minutes) ;
%   - un pas = un déplacement vers une cellule voisine (4-voisinage) ;
%   - la cellule c est praticable au pas k si t_k <= fire_arrival[c] - safety_margin ;
%   - une personne est sauvée quand elle entre dans un abri (la cellule de l'abri doit
%     être praticable à cet instant) ;
%   - objectif lexicographique : max personnes sauvées, puis min makespan (pas du
%     dernier abri atteint), agrégé en  sauves * (K + 1) - makespan.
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

int: K = (horizon - alert_delay) div travel_time_step;
set of int: STEP = 0..K;
function int: instant(int: k) = alert_delay + k * travel_time_step;

% Arcs orientés du 4-voisinage
array[1..4] of int: DR = [-1, 1, 0, 0];
array[1..4] of int: DC = [0, 0, -1, 1];
array[int] of int: arc_from = [cid(r, c) | r in 1..rows, c in 1..cols, d in 1..4
                                where r + DR[d] in 1..rows /\ c + DC[d] in 1..cols];
array[int] of int: arc_to   = [cid(r + DR[d], c + DC[d]) | r in 1..rows, c in 1..cols, d in 1..4
                                where r + DR[d] in 1..rows /\ c + DC[d] in 1..cols];
set of int: ARC = index_set(arc_from);

% Praticabilité (calculée à l'avance, donc gratuite pour le solveur)
array[CELL, STEP] of bool: safe =
  array2d(CELL, STEP, [instant(k) <= fire[c] - safety_margin | c in CELL, k in STEP]);

% Dernier pas où la cellule est praticable (-1 si jamais)
array[CELL] of int: last_safe =
  [ if fire[c] - safety_margin - alert_delay < 0 then -1
    else min(K, (fire[c] - safety_margin - alert_delay) div travel_time_step) endif
  | c in CELL ];

% Réduction du réseau (prétraitement, valable aussi pour le vérificateur) :
%   early[c] = premier pas où quelqu'un peut être en c (depuis une cellule peuplée) ;
%   late[c]  = dernier pas où l'on peut être en c et encore atteindre un abri à temps.
% Les deux se calculent par relaxations successives (Bellman-Ford sur la grille).
int: INF = K + 1;
function array[CELL] of int: relax_early(array[CELL] of int: e, int: it) =
  if it = 0 then e else relax_early(
    [ min([e[c]] ++ [ e[arc_from[a]] + 1 | a in ARC where arc_to[a] = c
                      /\ e[arc_from[a]] < INF /\ e[arc_from[a]] + 1 <= last_safe[c] ])
    | c in CELL ], it - 1) endif;
function array[CELL] of int: relax_late(array[CELL] of int: l, int: it) =
  if it = 0 then l else relax_late(
    [ max([l[c]] ++ [ min(last_safe[c], l[arc_to[a]] - 1) | a in ARC where arc_from[a] = c ])
    | c in CELL ], it - 1) endif;
array[CELL] of int: early = relax_early(
  [ if pop[c] > 0 /\ last_safe[c] >= 0 then 0 else INF endif | c in CELL ], N);
array[CELL] of int: late = relax_late(
  [ if exists(j in SH)(shelter_cell[j] = c) then last_safe[c] else -1 endif | c in CELL ], N);

% live[c,k] : des personnes peuvent utilement se trouver en c au pas k
array[CELL, STEP] of bool: live =
  array2d(CELL, STEP, [ early[c] <= k /\ k <= late[c] | c in CELL, k in STEP ]);

% ---------- Variables ----------
array[CELL, STEP] of var 0..total_pop: occ;            % présents en c au pas k
array[CELL, STEP] of var 0..total_pop: drop;           % renoncent (non évacués) en c au pas k
array[CELL, 0..K-1] of var 0..total_pop: wait;         % restent en c de k à k+1
array[ARC, 0..K-1] of var 0..arc_capacity: x;          % flot sur l'arc pendant le pas k
array[SH, STEP] of var 0..total_pop: s;                % entrent dans l'abri j au pas k

% ---------- Contraintes ----------
% Population initiale
constraint forall(c in CELL)(occ[c, 0] = pop[c]);

% On ne reste, ne passe ou n'entre dans un abri que là où c'est praticable et utile
% (live implique safe). Les personnes qui ne peuvent plus avancer « renoncent » (drop).
constraint forall(c in CELL, k in 0..K-1 where not live[c, k + 1])(wait[c, k] = 0);
constraint forall(a in ARC, k in 0..K-1 where not (live[arc_from[a], k] /\ live[arc_to[a], k + 1]))(
  x[a, k] = 0);
constraint forall(j in SH, k in STEP where not live[shelter_cell[j], k])(s[j, k] = 0);

% Renoncer n'a de sens qu'au départ ou au dernier pas utile de la cellule (bris de
% symétrie : attendre puis renoncer revient au même que renoncer plus tôt).
constraint forall(c in CELL, k in STEP where k > 0 /\ k != late[c])(drop[c, k] = 0);

% Conservation : ce qui est en c au pas k part, attend, entre dans un abri ou renonce
constraint forall(c in CELL, k in 0..K-1)(
  occ[c, k] = wait[c, k] + drop[c, k]
            + sum(a in ARC where arc_from[a] = c)(x[a, k])
            + sum(j in SH where shelter_cell[j] = c)(s[j, k]));

% Au dernier pas, on entre dans un abri ou on renonce
constraint forall(c in CELL)(
  occ[c, K] = drop[c, K] + sum(j in SH where shelter_cell[j] = c)(s[j, K]));

% Arrivées
constraint forall(c in CELL, k in 0..K-1)(
  occ[c, k + 1] = wait[c, k] + sum(a in ARC where arc_to[a] = c)(x[a, k]));

% Capacité des abris (portée par le domaine de sauves_abri)
array[SH] of var 0..total_pop: sauves_abri;
constraint forall(j in SH)(
  sauves_abri[j] = sum(k in STEP)(s[j, k]) /\ sauves_abri[j] <= shelter_capacity[j]);

% ---------- Objectif ----------
var 0..min(total_pop, sum(shelter_capacity)): sauves = sum(sauves_abri);
var 0..K: makespan = max([0] ++ [k * (s[j, k] > 0) | j in SH, k in STEP]);

% Redondante (renforce beaucoup la propagation, surtout pour Chuffed) : on ne peut pas
% faire sortir d'une cellule, jusqu'au pas k, plus de personnes qu'il n'y en a eu.
% Contrairement aux bornes pas par pas, ces sommes cumulées ne comptent pas deux fois
% les mêmes personnes.
constraint forall(c in CELL, k in 0..K-1)(
  sum(kk in 0..k)(sum(a in ARC where arc_from[a] = c)(x[a, kk]) + drop[c, kk]
                  + sum(j in SH where shelter_cell[j] = c)(s[j, kk]))
  <= pop[c] + sum(kk in 0..k-1, a in ARC where arc_to[a] = c)(x[a, kk]));

% Redondante : tout le monde est soit sauvé, soit perdu
constraint sauves + sum(drop) = total_pop;

% Stratégie de recherche (utile surtout pour Chuffed ; CP-SAT s'en passe) :
% on pousse d'abord, dans l'ordre du temps, le plus de monde possible sur les arcs qui
% rapprochent d'un abri (« descente »), on remplit les abris, et on n'utilise les autres
% arcs qu'en dernier. Sans annotation, Chuffed ne trouve même pas de première solution en
% 30 s sur les mini-instances.
function array[CELL] of int: relax_dist(array[CELL] of int: h, int: it) =
  if it = 0 then h else relax_dist(
    [ min([h[c]] ++ [ h[arc_to[a]] + 1 | a in ARC where arc_from[a] = c ]) | c in CELL ],
    it - 1) endif;
array[CELL] of int: dist_abri = relax_dist(
  [ if exists(j in SH)(shelter_cell[j] = c) then 0 else N endif | c in CELL ], N);
array[ARC] of bool: descente = [ dist_abri[arc_to[a]] < dist_abri[arc_from[a]] | a in ARC ];

solve :: seq_search([
    int_search([x[a, k] | k in 0..K-1, a in ARC where descente[a]], input_order, indomain_max),
    int_search([s[j, k] | k in STEP, j in SH], input_order, indomain_max),
    int_search([x[a, k] | k in 0..K-1, a in ARC where not descente[a]], input_order, indomain_min),
    int_search([drop[c, k] | k in STEP, c in CELL], input_order, indomain_min)])
  maximize sauves * (K + 1) - makespan;

% ---------- Sortie (JSON sur une ligne, lu par scripts/resoudre.py) ----------
function string: rc(int: c) = "[" ++ show(row_of[c]) ++ "," ++ show(col_of[c]) ++ "]";

output [
  "{\"modele\":\"A\"",
  ",\"sauves\":", show(sauves),
  ",\"perdus\":", show(total_pop - fix(sauves)),
  ",\"population\":", show(total_pop),
  ",\"makespan_pas\":", show(makespan),
  ",\"makespan_min\":", show(alert_delay + fix(makespan) * travel_time_step),
  ",\"K\":", show(K),
  ",\"mouvements\":[",
  join(",", [ "[" ++ show(k) ++ "," ++ rc(arc_from[a]) ++ "," ++ rc(arc_to[a])
              ++ "," ++ show(x[a, k]) ++ "]"
            | k in 0..K-1, a in ARC where fix(x[a, k]) > 0 ]),
  "],\"arrivees\":[",
  join(",", [ "[" ++ show(k) ++ "," ++ show(j) ++ "," ++ show(s[j, k]) ++ "]"
            | k in STEP, j in SH where fix(s[j, k]) > 0 ]),
  "]}\n"
];
