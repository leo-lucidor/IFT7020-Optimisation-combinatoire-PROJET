% =====================================================================
% grid_model.mzn -- evacuation grid builder inspired by Zhou (2019)
%
% Run:
%   minizinc grid_model.mzn -D "wind=NW; speed_idx=4;" > instance.dzn
% (if several solution blocks are printed, keep the last one, the optimum,
%  and strip the "----------" / "==========" separator lines)
% =====================================================================
include "globals.mzn";

% ---------- Scenario (no default: pass it with -D) ----------
enum WIND = {NW, W, SW, S, SE, E, NE, North};   % direction the wind comes FROM
WIND: wind = NW;
int: speed_idx = 2;                                 % 1..4 -> 4, 12, 24, 36 chains/h

array[1..4] of int: SPEED = [4, 12, 24, 36];
array[1..4] of int: EVAC  = [82, 86, 90, 94];   % % of residents who evacuate

% ---------- Grid ----------
int: N = 8;
int: T = 4;                  % periods simulated (one period = 6 h)
int: PERIOD_HOURS = 6;
int: INF = T + 1;            % "fire never arrives"

int: cell_size_chains = SPEED[speed_idx] * PERIOD_HOURS;
int: k = SPEED[speed_idx] div 4;                % raster blocks per cell side
int: evac_pct = EVAC[speed_idx];

% Fire moves to these 3 downwind neighbours (dr, dc); rows go down, cols go right
array[WIND, 1..3] of int: DR = array2d(WIND, 1..3, [
   0, 1, 1,    % NW    -> fire to SE
  -1, 0, 1,    % W     -> E
  -1,-1, 0,    % SW    -> NE
  -1,-1,-1,    % S     -> N
  -1,-1, 0,    % SE    -> NW
  -1, 0, 1,    % E     -> W
   0, 1, 1,    % NE    -> SW
   1, 1, 1 ]); % North -> S
array[WIND, 1..3] of int: DC = array2d(WIND, 1..3, [
   1, 0, 1,    % NW
   1, 1, 1,    % W
   0, 1, 1,    % SW
  -1, 0, 1,    % S
  -1, 0,-1,    % SE
  -1,-1,-1,    % E
  -1,-1, 0,    % NE
  -1, 0, 1 ]); % North

% ---------- Ignition: central 2x2 block (cells 27, 28, 35, 36) ----------
int: IR = N div 2;
int: IC = N div 2;
function bool: in_block(int: r, int: c) =
  r >= IR /\ r <= IR + 1 /\ c >= IC /\ c <= IC + 1;

% ---------- Synthetic base raster (72 x 72 blocks of 24 chains) ----------
% The urban centre is placed so that it lies in the fire path for a NW wind.
int: B = 72;
int: UR = 32;  int: UC = 60;
int: PEAK = 600;  int: SLOPE = 25;

function int: blk_pop(int: r, int: c) =
  let { int: u = PEAK - SLOPE * (abs(r - UR) + abs(c - UC)) } in
  if u > 0 then u
  elseif (7*r + 13*c) mod 5 = 0 then 1
  else 0 endif;

function int: blk_val(int: r, int: c) = 300 + 120 * blk_pop(r, c);   % k$

% Aggregate k x k blocks per cell, centred on the raster
int: off = B div 2 - (N div 2) * k;
array[1..N,1..N] of int: population = array2d(1..N, 1..N,
  [ sum(i in 1..k, j in 1..k)(blk_pop(off + (r-1)*k + i, off + (c-1)*k + j))
  | r in 1..N, c in 1..N ]);
array[1..N,1..N] of int: land_value_k = array2d(1..N, 1..N,
  [ sum(i in 1..k, j in 1..k)(blk_val(off + (r-1)*k + i, off + (c-1)*k + j))
  | r in 1..N, c in 1..N ]);
array[1..N,1..N] of int: to_evacuate = array2d(1..N, 1..N,
  [ (population[r,c] * evac_pct) div 100 | r in 1..N, c in 1..N ]);

% ---------- Fire arrival period (computed parameter) ----------
% 0 in the ignition block; a cell catches fire at period t if it has an
% upwind neighbour that was burning at t-1; otherwise INF.
function array[int,int] of int: arrival(int: t) =
  if t = 0 then
    array2d(1..N, 1..N,
      [ if in_block(r, c) then 0 else INF endif | r in 1..N, c in 1..N ])
  else
    let { array[1..N,1..N] of int: p = arrival(t - 1) } in
    array2d(1..N, 1..N,
      [ if p[r,c] < INF then p[r,c]
        elseif exists(d in 1..3)(
                 let { int: pr = r - DR[wind,d];
                       int: pc = c - DC[wind,d] } in
                 if pr in 1..N /\ pc in 1..N then p[pr,pc] < INF else false endif)
        then t
        else INF endif
      | r in 1..N, c in 1..N ])
  endif;

array[1..N,1..N] of int: fire_arrival_period = arrival(T);

% Initially high-risk: in the block AND with an upwind neighbour in the block
array[1..N,1..N] of bool: initial_high_risk = array2d(1..N, 1..N,
  [ in_block(r, c) /\ exists(d in 1..3)(
        in_block(r - DR[wind,d], c - DC[wind,d]))
  | r in 1..N, c in 1..N ]);

% ---------- Population actually threatened ----------
int: at_risk = sum(r in 1..N, c in 1..N where fire_arrival_period[r,c] < INF)
                  (to_evacuate[r,c]);

% ---------- Shelters ----------
int: NS = 3;
int: CAP_PCT = 70;           % total shelter capacity = 70 % of at_risk (so it binds)
array[1..NS] of int: shelter_capacity =
  [ max(1, (at_risk * CAP_PCT) div (100 * NS)) | s in 1..NS ];
int: R_COVER = 2;            % coverage radius (Manhattan)

array[1..NS] of var 1..N: shelter_row;
array[1..NS] of var 1..N: shelter_col;

% shelters only on cells the fire never reaches
constraint forall(s in 1..NS)(
  fire_arrival_period[shelter_row[s], shelter_col[s]] = INF);
constraint alldifferent([ (shelter_row[s]-1)*N + shelter_col[s] | s in 1..NS ]);

% maximise threatened evacuees within R_COVER of a shelter (overlaps counted twice)
var int: coverage = sum(s in 1..NS, r in 1..N, c in 1..N
                        where fire_arrival_period[r,c] < INF)(
  to_evacuate[r,c] *
  bool2int(abs(shelter_row[s] - r) + abs(shelter_col[s] - c) <= R_COVER));

solve maximize coverage;

% ---------- Derived values for the .dzn ----------
int: horizon_min = T * PERIOD_HOURS * 60;      % minutes simulated
int: never_min   = INF * PERIOD_HOURS * 60;    % fire_arrival value for cells never reached

function string: mat(array[int,int] of int: a) =
  "[|\n" ++
  concat([ "  " ++ join(", ", [ show(a[r,c]) | c in 1..N ])
           ++ if r < N then " |\n" else " |];\n" endif
         | r in 1..N ]);

% fire arrival in minutes (start of the period in which the fire reaches the cell)
array[1..N,1..N] of int: fire_arrival = array2d(1..N, 1..N,
  [ if fire_arrival_period[r,c] < INF
    then fire_arrival_period[r,c] * PERIOD_HOURS * 60
    else never_min endif
  | r in 1..N, c in 1..N ]);

% ---------- .dzn output ----------
output [
  "% --- Grid ---\n",
  "rows = \(N);\n",
  "cols = \(N);\n\n",
  "% --- Population per cell (people living in each cell) ---\n",
  "population = ", mat(population), "\n",
  "% --- Shelters ---\n",
  "n_shelters = \(NS);\n",
  "shelter_row      = \(shelter_row);\n",
  "shelter_col      = \(shelter_col);\n",
  "shelter_capacity = \(shelter_capacity);\n\n",
  "% --- Fire arrival time per cell (minutes) ---\n",
  "% Precomputed with the paper's downwind propagation; \(never_min) = never reached\n",
  "fire_arrival = ", mat(fire_arrival), "\n",
  "% --- Evacuation parameters ---\n",
  "horizon = \(horizon_min);   % planning horizon (minutes)\n"
];