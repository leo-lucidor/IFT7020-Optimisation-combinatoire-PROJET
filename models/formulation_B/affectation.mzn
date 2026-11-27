% =============================================================================
% Formulation B : affectation et ordonnancement (lot L3)
%
% Usage :
%   python scripts/chemins_B.py <instance>.dzn <parametres>.dzn -o <chemins>.dzn
%   minizinc --solver chuffed models/formulation_B/affectation.mzn \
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

% Tableaux indexés à partir de 0 : le « chemin 0 » = non évacué (départ 0, longueur 0)
array[0..n_paths] of int: lat0 = array1d(0..n_paths, [0] ++ path_latest);
array[0..n_paths] of int: len0 = array1d(0..n_paths, [0] ++ path_len);
array[0..n_paths] of int: sh0  = array1d(0..n_paths, [0] ++ path_shelter);

% Chemins permis pour chaque paquet
array[PACK] of set of int: options =
  [ {0} union {p | p in PATH where path_origin[p] = packet_cell[g]} | g in PACK ];

% ---------- Variables ----------
array[PACK] of var 0..n_paths: route;
array[PACK] of var 0..K: dep;
array[PACK] of var bool: evac = [route[g] > 0 | g in PACK];
array[PACK] of var 0..K: arrivee = [dep[g] + len0[route[g]] | g in PACK];

% ---------- Contraintes ----------
constraint forall(g in PACK)(route[g] in options[g]);

% Passage avant le feu (et départ 0 pour un paquet non évacué : bris de symétrie)
constraint forall(g in PACK)(dep[g] <= lat0[route[g]]);

% Capacité des abris
array[SH] of var 0..total_pop: sauves_abri =
  [ sum(g in PACK)(packet_size[g] * (sh0[route[g]] = j)) | j in SH ];
constraint forall(j in SH)(sauves_abri[j] <= shelter_capacity[j]);

% Congestion : une cumulative par arc. Tâche = (paquet, utilisation de l'arc par l'un
% de ses chemins), de durée 1, qui consomme la taille du paquet si ce chemin est choisi.
constraint forall(a in ARC)(
  let {
    array[int] of int: T_g = [g | g in PACK, u in USE
                               where use_arc[u] = a /\ path_origin[use_path[u]] = packet_cell[g]];
    array[int] of int: T_u = [u | g in PACK, u in USE
                               where use_arc[u] = a /\ path_origin[use_path[u]] = packet_cell[g]];
  } in
  if length(T_g) = 0 then true else
    cumulative([dep[T_g[i]] + use_offset[T_u[i]] | i in index_set(T_g)],
               [1 | i in index_set(T_g)],
               [packet_size[T_g[i]] * (route[T_g[i]] = use_path[T_u[i]]) | i in index_set(T_g)],
               arc_capacity)
  endif);

% Bris de symétrie : deux paquets identiques (même cellule, même taille) sont
% interchangeables, on impose un ordre lexicographique sur (route, départ).
constraint forall(g in 1..n_packets-1
                  where packet_cell[g] = packet_cell[g + 1] /\ packet_size[g] = packet_size[g + 1])(
  lex_lesseq([route[g], dep[g]], [route[g + 1], dep[g + 1]]));

% ---------- Objectif ----------
var 0..min(total_pop, sum(shelter_capacity)): sauves = sum(sauves_abri);
var 0..K: makespan = max([0] ++ arrivee);

% Stratégie de recherche (suivie par Chuffed ; CP-SAT est lancé en recherche libre) :
% paquet par paquet, on tente de l'évacuer, par le chemin candidat le plus court
% (les chemins sont triés par longueur), le plus tôt possible. Décider d'abord
% « évacuer » pour tous les paquets mène à des impasses (abris pleins) dont Chuffed
% ne sort pas sur le 6×6 d'exemple.
solve :: seq_search([
    seq_search([bool_search([evac[g]], input_order, indomain_max),
                int_search([route[g]], input_order, indomain_min),
                int_search([dep[g]], input_order, indomain_min)])
  | g in PACK ])
  maximize sauves * (K + 1) - makespan;

% ---------- Sortie (même forme que la formulation A) ----------
function string: rc(int: c) = "[" ++ show(row_of[c]) ++ "," ++ show(col_of[c]) ++ "]";

output [
  "{\"modele\":\"B\"",
  ",\"sauves\":", show(sauves),
  ",\"perdus\":", show(total_pop - fix(sauves)),
  ",\"population\":", show(total_pop),
  ",\"makespan_pas\":", show(makespan),
  ",\"makespan_min\":", show(alert_delay + fix(makespan) * travel_time_step),
  ",\"K\":", show(K),
  ",\"mouvements\":[",
  join(",", [ "[" ++ show(fix(dep[g]) + use_offset[u]) ++ "," ++ rc(arc_from[use_arc[u]]) ++ ","
              ++ rc(arc_to[use_arc[u]]) ++ "," ++ show(packet_size[g]) ++ "]"
            | g in PACK, u in USE where fix(route[g]) = use_path[u] ]),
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
