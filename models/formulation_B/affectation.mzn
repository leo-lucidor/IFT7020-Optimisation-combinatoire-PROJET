% =============================================================================
% Formulation B : affectation et ordonnancement (lot L3), version 2
%
% Usage :
%   python scripts/chemins_B.py <instance>.dzn <parametres>.dzn -o <chemins>.dzn
%   minizinc --solver cp-sat models/formulation_B/affectation.mzn \
%            <instance>.dzn <parametres>.dzn <chemins>.dzn
%
% Chaque paquet de personnes (précalculé) choisit un chemin candidat vers un abri
% (ou 0 = non évacué) et un pas de départ. Une fois parti, il avance d'une cellule par
% pas sans s'arrêter. Le passage avant le feu se réduit à  dep <= dernier départ du
% chemin  (calculé en Python). La congestion est une contrainte cumulative par arc.
%
% Conventions et objectif identiques à la formulation A (voir models/README.md).
% Différence à garder en tête : pas d'attente en route, et chemins limités aux k
% candidats, donc la valeur de B est au mieux celle de A.
%
% Changements par rapport à la v1 (affectation_v1.mzn), étape 13 du plan :
%   1. Compilation : les tâches (paquet, arc d'un chemin candidat) sont regroupées par
%      arc en Python ; la v1 les cherchait en balayant ARC x PACK x USE (47 s de
%      compilation sur la grille 8x8).
%   2. Bornes serrées : domaine de route = chemins de la cellule ; dep borné par le
%      dernier départ du meilleur chemin ; sauvés bornés par la population évacuable et
%      la capacité des abris ; makespan borné par la plus courte arrivée possible.
%   3. Contraintes redondantes : par abri, une cumulative sur les entrées (au plus
%      deg(abri) * arc_capacity personnes par pas), et par cellule d'origine une
%      cumulative sur les départs.
%   4. Stratégies de recherche alternatives (paquets urgents d'abord, paquets proches
%      d'abord) pour l'ablation. Sur les grilles 8x8 et 12x12, l'ordre des cellules de
%      la v1 reste le meilleur pour Chuffed ; il est gardé par défaut.
% =============================================================================

include "cumulative.mzn";
include "lex_lesseq.mzn";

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

% ---------- Paramètres hors format ----------
int: safety_margin;   % utilisé par chemins_B.py (déjà intégré dans path_latest)
int: arc_capacity;

% ---------- Options de modélisation (pour les expériences d'ablation) ----------
% Paramètres optionnels : absents = modèle complet. Ex. -D "redondante=false;".
opt bool: redondante;   % cumulatives redondantes (abris, départs) (défaut true)
opt int: recherche;     % 0 = ordre des cellules (défaut, comme la v1), 1 = paquets urgents
                        % d'abord, 3 = paquets proches d'un abri d'abord, 2 = aucune
bool: opt_redondante = if occurs(redondante) then deopt(redondante) else true endif;
int: opt_recherche = if occurs(recherche) then deopt(recherche) else 0 endif;

% ---------- Données générées par scripts/chemins_B.py ----------
int: n_packets;
set of int: PACK = 1..n_packets;
array[PACK] of int: packet_cell;      % cellule d'origine (indice ligne par ligne)
array[PACK] of int: packet_size;

int: n_paths;
set of int: PATH = 1..n_paths;
array[PATH] of int: path_origin;      % cellule de départ
array[PATH] of int: path_shelter;     % abri d'arrivée
array[PATH] of int: path_len;         % nombre d'arcs (= de pas)
array[PATH] of int: path_latest;      % dernier pas de départ praticable

int: n_uses;
set of int: USE = 1..n_uses;
array[USE] of int: use_path;
array[USE] of int: use_arc;           % indice dans arc_from / arc_to ci-dessous
array[USE] of int: use_offset;        % le paquet est sur l'arc au pas dep + offset

% Tâches (paquet, utilisation d'arc d'un chemin de sa cellule), triées par arc
int: n_tasks;
set of int: TASK = 1..n_tasks;
array[TASK] of int: task_packet;
array[TASK] of int: task_use;
array[int] of int: arc_first;         % tâches de l'arc a : arc_first[a] .. + arc_count[a] - 1
array[int] of int: arc_count;

% ---------- Indices dérivés ----------
int: N = rows * cols;
set of int: CELL = 1..N;
function int: cid(int: r, int: c) = (r - 1) * cols + c;
array[CELL] of int: row_of = [r | r in 1..rows, c in 1..cols];
array[CELL] of int: col_of = [c | r in 1..rows, c in 1..cols];
int: total_pop = sum(r in 1..rows, c in 1..cols)(population[r, c]);
set of int: SH = 1..n_shelters;

int: K = (horizon - alert_delay) div travel_time_step;

array[1..4] of int: DR = [-1, 1, 0, 0];
array[1..4] of int: DC = [0, 0, -1, 1];
array[int] of int: arc_from = [cid(r, c) | r in 1..rows, c in 1..cols, d in 1..4
                                where r + DR[d] in 1..rows /\ c + DC[d] in 1..cols];
array[int] of int: arc_to   = [cid(r + DR[d], c + DC[d]) | r in 1..rows, c in 1..cols, d in 1..4
                                where r + DR[d] in 1..rows /\ c + DC[d] in 1..cols];
set of int: ARC = index_set(arc_from);
constraint assert(index_set(arc_first) = ARC /\ index_set(arc_count) = ARC,
                  "chemins .dzn : arc_first/arc_count ne correspondent pas à la grille " ++
                  "(régénérer avec scripts/chemins_B.py)");

% Tableaux indexés à partir de 0 : le « chemin 0 » = non évacué (départ 0, longueur 0)
array[0..n_paths] of int: lat0 = array1d(0..n_paths, [0] ++ path_latest);
array[0..n_paths] of int: len0 = array1d(0..n_paths, [0] ++ path_len);
array[0..n_paths] of int: sh0  = array1d(0..n_paths, [0] ++ path_shelter);

% Chemins permis pour chaque cellule et chaque paquet
array[CELL] of set of int: paths_of = [ {p | p in PATH where path_origin[p] = c} | c in CELL ];
array[PACK] of set of int: options = [ {0} union paths_of[packet_cell[g]] | g in PACK ];
% Dernier départ utile et arrivée au plus tôt de chaque paquet
array[PACK] of int: lat_max = [ max([0] ++ [path_latest[p] | p in paths_of[packet_cell[g]]]) | g in PACK ];
array[PACK] of int: len_min = [ min([K] ++ [path_len[p] | p in paths_of[packet_cell[g]]]) | g in PACK ];

int: pop_sauvable = sum(g in PACK where card(paths_of[packet_cell[g]]) > 0)(packet_size[g]);
int: ub_sauves = min(pop_sauvable, sum(shelter_capacity));
int: lb_makespan = if ub_sauves = 0 then 0
                   else min([len_min[g] | g in PACK where card(paths_of[packet_cell[g]]) > 0] ++ [K])
                   endif;

% ---------- Variables ----------
array[PACK] of var 0..n_paths: route;
array[PACK] of var 0..K: dep;
array[PACK] of var bool: evac = [route[g] > 0 | g in PACK];
array[PACK] of var 0..K: arrivee = [dep[g] + len0[route[g]] | g in PACK];

% ---------- Contraintes ----------
constraint forall(g in PACK)(route[g] in options[g] /\ dep[g] <= lat_max[g]);

% Passage avant le feu (et départ 0 pour un paquet non évacué : bris de symétrie)
constraint forall(g in PACK)(dep[g] <= lat0[route[g]]);

% Capacité des abris
array[SH] of var 0..total_pop: sauves_abri =
  [ sum(g in PACK)(packet_size[g] * (sh0[route[g]] = j)) | j in SH ];
constraint forall(j in SH)(sauves_abri[j] <= shelter_capacity[j]);

% Congestion : une cumulative par arc. Tâche = (paquet, utilisation de l'arc par l'un
% de ses chemins), de durée 1, qui consomme la taille du paquet si ce chemin est choisi.
constraint forall(a in ARC where arc_count[a] > 0)(
  let { set of int: T = arc_first[a] .. arc_first[a] + arc_count[a] - 1 } in
  cumulative([dep[task_packet[t]] + use_offset[task_use[t]] | t in T],
             [1 | t in T],
             [packet_size[task_packet[t]] * (route[task_packet[t]] = use_path[task_use[t]]) | t in T],
             arc_capacity));

% Redondante : au plus deg(abri) * arc_capacity entrées par pas dans un abri.
array[SH] of int: deg_abri = [ sum(a in ARC)(arc_to[a] = cid(shelter_row[j], shelter_col[j])) | j in SH ];
constraint opt_redondante -> forall(j in SH)(
  cumulative([arrivee[g] | g in PACK], [1 | g in PACK],
             [packet_size[g] * (sh0[route[g]] = j) | g in PACK],
             deg_abri[j] * arc_capacity));

% Redondante : au plus deg(c) * arc_capacity départs par pas depuis une cellule.
array[CELL] of int: deg_cell = [ sum(a in ARC)(arc_from[a] = c) | c in CELL ];
constraint opt_redondante -> forall(c in CELL where exists(g in PACK)(packet_cell[g] = c)
                                       /\ sum(g in PACK where packet_cell[g] = c)(packet_size[g])
                                          > deg_cell[c] * arc_capacity)(
  let { array[int] of int: G = [g | g in PACK where packet_cell[g] = c] } in
  cumulative([dep[g] | g in G], [1 | g in G], [packet_size[g] * evac[g] | g in G],
             deg_cell[c] * arc_capacity));

% Bris de symétrie : deux paquets identiques (même cellule, même taille) sont
% interchangeables, on impose un ordre lexicographique sur (route, départ).
constraint forall(g in 1..n_packets-1
                  where packet_cell[g] = packet_cell[g + 1] /\ packet_size[g] = packet_size[g + 1])(
  lex_lesseq([route[g], dep[g]], [route[g + 1], dep[g + 1]]));

% ---------- Objectif ----------
var 0..ub_sauves: sauves = sum(sauves_abri);
var lb_makespan..K: makespan = max([lb_makespan] ++ [arrivee[g] | g in PACK]);

% ---------- Stratégie de recherche ----------
% Paquet par paquet : on tente de l'évacuer, par le chemin candidat le plus court
% (les chemins sont triés par longueur), le plus tôt possible. Ordre des paquets :
% 0 = ordre des cellules (v1) ; 1 = plus petit dernier départ d'abord, puis les plus
% gros ; 3 = plus courte distance à un abri d'abord.
array[int] of int: ordre =
  if opt_recherche = 1 then arg_sort([ lat_max[g] * (total_pop + 1) - packet_size[g] | g in PACK ])
  elseif opt_recherche = 3 then arg_sort([ len_min[g] * (total_pop + 1) - packet_size[g] | g in PACK ])
  else [g | g in PACK]
  endif;
ann: strategie =
  if opt_recherche = 2 then seq_search([])
  else seq_search([
    seq_search([bool_search([evac[g]], input_order, indomain_max),
                int_search([route[g]], input_order, indomain_min),
                int_search([dep[g]], input_order, indomain_min)])
    | g in ordre ])
  endif;

solve :: strategie maximize sauves * (K + 1) - makespan;

% ---------- Sortie (même forme que la formulation A) ----------
function string: rc(int: c) = "[" ++ show(row_of[c]) ++ "," ++ show(col_of[c]) ++ "]";
function int: mk_reel() = max([0] ++ [fix(arrivee[g]) | g in PACK where fix(route[g]) > 0]);

output [
  "{\"modele\":\"B\"",
  ",\"sauves\":", show(sauves),
  ",\"perdus\":", show(total_pop - fix(sauves)),
  ",\"population\":", show(total_pop),
  ",\"makespan_pas\":", show(mk_reel()),
  ",\"makespan_min\":", show(alert_delay + mk_reel() * travel_time_step),
  ",\"K\":", show(K),
  ",\"mouvements\":[",
  join(",", [ "[" ++ show(fix(dep[task_packet[t]]) + use_offset[task_use[t]]) ++ ","
              ++ rc(arc_from[use_arc[task_use[t]]]) ++ "," ++ rc(arc_to[use_arc[task_use[t]]])
              ++ "," ++ show(packet_size[task_packet[t]]) ++ "]"
            | t in TASK where fix(route[task_packet[t]]) = use_path[task_use[t]] ]),
  "],\"arrivees\":[",
  join(",", [ "[" ++ show(arrivee[g]) ++ "," ++ show(sh0[fix(route[g])]) ++ ","
              ++ show(packet_size[g]) ++ "]"
            | g in PACK where fix(route[g]) > 0 ]),
  "],\"paquets\":[",
  join(",", [ "[" ++ rc(packet_cell[g]) ++ "," ++ show(packet_size[g]) ++ ","
              ++ show(route[g]) ++ "," ++ show(dep[g]) ++ "]"
            | g in PACK ]),
  "]}\n"
];
