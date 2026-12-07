% =====================================================================
% grid_model.mzn -- evacuation grid builder inspired by Zhou (2019)
%
% Le territoire, la population et le feu sont definis sur un raster de base
% (B x B blocs) et ne dependent PAS de la resolution. Seul k (blocs par cote
% de cellule) change la grille : GRID_SIZE = B div k.
%
% Run:
%   minizinc grid_model.mzn scenario.dzn -D "k=9;" > instance_k9.dzn   (grossiere)
%   minizinc grid_model.mzn scenario.dzn -D "k=3;" > instance_k3.dzn
%   minizinc grid_model.mzn scenario.dzn -D "k=1;" > instance_k1.dzn   (fine)
% k is NOT in scenario.dzn: a value given there cannot be overridden with -D.
% (if several solution blocks are printed, keep the last one, the optimum,
%  and strip the "----------" / "==========" separator lines)
% =====================================================================
include "globals.mzn";

% ---------- Inputs (values live in scenario.dzn) ----------
enum WIND = {NW, W, SW, S, SE, E, NE, N};       % direction the wind comes FROM
WIND: wind;
int: speed_idx;
array[int] of int: SPEED;                       % chains/h
array[int] of int: EVAC;                        % % of residents who evacuate
int: T;                                         % periods simulated
int: PERIOD_HOURS;                              % hours per period
int: B;                                         % base raster is B x B blocks
int: BLOCK_CHAINS;                              % side of one block (chains)
int: ign_row_lo; int: ign_row_hi;               % ignition rectangle (BLOCKS)
int: ign_col_lo; int: ign_col_hi;
int: UR; int: UC; int: PEAK; int: SLOPE;        % population distribution (blocks)
int: k;                                         % blocks per cell side (resolution)
int: NS;                                        % number of shelters
int: CAP_PCT;                                   % total capacity, % of total_at_risk
int: R_COVER_BLOCKS;                            % coverage radius (Manhattan, blocks)
int: ALERT_DELAY;
int: EVAC_SPEED_KMH;                            % evacuation speed (km/h, congested traffic)
int: EVAC_HORIZON_H;                            % evacuation horizon (hours)

constraint assert(speed_idx in index_set(SPEED) /\ speed_idx in index_set(EVAC),
                  "speed_idx out of range");
constraint assert(k >= 1 /\ B mod k = 0, "k must divide B");
constraint assert(EVAC_SPEED_KMH >= 1 /\ EVAC_HORIZON_H >= 1, "evacuation speed/horizon must be >= 1");
constraint assert((BLOCK_CHAINS * 60) mod SPEED[speed_idx] = 0,
                  "block crossing time must be a whole number of minutes");
constraint assert(ign_row_lo in 1..B /\ ign_row_hi in ign_row_lo..B /\
                  ign_col_lo in 1..B /\ ign_col_hi in ign_col_lo..B,
                  "ignition rectangle must lie inside the raster");

% ---------- Derived scalars ----------
int: GRID_SIZE = B div k;                        % grid is GRID_SIZE x GRID_SIZE
int: cell_size_chains = BLOCK_CHAINS * k;
int: evac_pct = EVAC[speed_idx];
int: block_min = BLOCK_CHAINS * 60 div SPEED[speed_idx];   % minutes to cross one block
int: horizon_min = T * PERIOD_HOURS * 60;       % minutes simulated
int: never_min   = (T + 1) * PERIOD_HOURS * 60; % fire_arrival value for cells never reached

% Evacuation time step = time to cross one cell, so it follows the resolution k
% (1 chain = 20.1168 m). Rounded up to whole minutes.
int: cell_m = cell_size_chains * 20117 div 1000;
int: TRAVEL_TIME_STEP = (cell_m * 60 + EVAC_SPEED_KMH * 1000 - 1) div (EVAC_SPEED_KMH * 1000);
% Evacuation horizon, distinct from the fire simulation (T * PERIOD_HOURS).
int: evac_horizon_min = EVAC_HORIZON_H * 60;

% ---------- Synthetic base raster (B x B blocks) ----------
function int: blk_pop(int: r, int: c) =
  let { int: u = PEAK - SLOPE * (abs(r - UR) + abs(c - UC)) } in
  if u > 0 then u
  elseif (7*r + 13*c) mod 5 = 0 then 1
  else 0 endif;

function int: blk_val(int: r, int: c) = 300 + 120 * blk_pop(r, c);   % k$

% ---------- Fire at block level (independent of k) ----------
% Direction the fire travels (row, col); rows go down, cols go right.
% Order follows WIND: NW W SW S SE E NE N
array[WIND] of int: FIRE_DR = [ 1, 0,-1,-1,-1, 0, 1, 1];
array[WIND] of int: FIRE_DC = [ 1, 1, 1, 0,-1,-1,-1, 0];

int: BIG = 1000000;   % "unreachable"

% Number of block-steps for the fire to go from an ignition block to a block at
% offset (a,b). The fire moves to the 3 downwind neighbours at each step, which
% gives a closed form (no need to iterate the propagation).
function int: dist_steps(int: a, int: b) =
  let { int: ur = FIRE_DR[wind];
        int: uc = FIRE_DC[wind];
        int: p = a * ur;
        int: q = b * uc } in
  if ur != 0 /\ uc != 0 then                 % diagonal wind
    if p >= 0 /\ q >= 0 then max(p, q) else BIG endif
  elseif ur != 0 then                        % fire travels along rows
    if p >= 0 /\ abs(b) <= p then p else BIG endif
  else                                       % fire travels along columns
    if q >= 0 /\ abs(a) <= q then q else BIG endif
  endif;

function int: block_steps(int: r, int: c) =
  min([ dist_steps(r - rs, c - cs)
      | rs in ign_row_lo..ign_row_hi, cs in ign_col_lo..ign_col_hi ]);

% ---------- Aggregation k x k blocks -> cell ----------
array[1..GRID_SIZE,1..GRID_SIZE] of int: population = array2d(1..GRID_SIZE, 1..GRID_SIZE,
  [ sum(i in 1..k, j in 1..k)(blk_pop((r-1)*k + i, (c-1)*k + j))
  | r in 1..GRID_SIZE, c in 1..GRID_SIZE ]);
array[1..GRID_SIZE,1..GRID_SIZE] of int: land_value_k = array2d(1..GRID_SIZE, 1..GRID_SIZE,
  [ sum(i in 1..k, j in 1..k)(blk_val((r-1)*k + i, (c-1)*k + j))
  | r in 1..GRID_SIZE, c in 1..GRID_SIZE ]);
array[1..GRID_SIZE,1..GRID_SIZE] of int: to_evacuate = array2d(1..GRID_SIZE, 1..GRID_SIZE,
  [ (population[r,c] * evac_pct) div 100 | r in 1..GRID_SIZE, c in 1..GRID_SIZE ]);

% A cell is hit when the fire reaches its FIRST block (conservative).
% Arrival in minutes; never_min if the fire does not arrive within the horizon.
array[1..GRID_SIZE,1..GRID_SIZE] of int: fire_arrival = array2d(1..GRID_SIZE, 1..GRID_SIZE,
  [ let { int: m = min([ block_steps((r-1)*k + i, (c-1)*k + j)
                       | i in 1..k, j in 1..k ]) * block_min } in
    if m <= horizon_min then m else never_min endif
  | r in 1..GRID_SIZE, c in 1..GRID_SIZE ]);

% ---------- Population actually threatened ----------
% per cell: people who evacuate AND live in a cell the fire reaches (0 elsewhere)
array[1..GRID_SIZE,1..GRID_SIZE] of int: at_risk = array2d(1..GRID_SIZE, 1..GRID_SIZE,
  [ if fire_arrival[r,c] < never_min then to_evacuate[r,c] else 0 endif
  | r in 1..GRID_SIZE, c in 1..GRID_SIZE ]);
int: total_at_risk = sum(r in 1..GRID_SIZE, c in 1..GRID_SIZE)(at_risk[r,c]);

% ---------- Shelters ----------
array[1..NS] of int: shelter_capacity =
  [ max(1, (total_at_risk * CAP_PCT) div (100 * NS)) | s in 1..NS ];

array[1..NS] of var 1..GRID_SIZE: shelter_row;
array[1..NS] of var 1..GRID_SIZE: shelter_col;

% shelters only on cells the fire never reaches
constraint forall(s in 1..NS)(
  fire_arrival[shelter_row[s], shelter_col[s]] = never_min);
constraint alldifferent([ (shelter_row[s]-1)*GRID_SIZE + shelter_col[s] | s in 1..NS ]);

% maximise threatened evacuees within R_COVER_BLOCKS of a shelter
% (distance between cell indices times k = distance in blocks; overlaps counted twice)
var int: coverage = sum(s in 1..NS, r in 1..GRID_SIZE, c in 1..GRID_SIZE)(
  at_risk[r,c] *
  bool2int(k * (abs(shelter_row[s] - r) + abs(shelter_col[s] - c)) <= R_COVER_BLOCKS));

solve maximize coverage;

% ---------- .dzn output ----------
function string: mat(array[int,int] of int: a) =
  "[|\n" ++
  concat([ "  " ++ join(", ", [ show(a[r,c]) | c in 1..GRID_SIZE ])
           ++ if r < GRID_SIZE then " |\n" else " |];\n" endif
         | r in 1..GRID_SIZE ]);

output [
  "% --- Grid ---\n",
  "% cell = \(k)x\(k) blocks = \(cell_size_chains) chains\n",
  "rows = \(GRID_SIZE);\n",
  "cols = \(GRID_SIZE);\n\n",
  "% --- People to move per cell: evacuate (\(evac_pct)%) AND in a cell the fire reaches ---\n",
  "% (= at_risk ; the format field is called population. Residents: \(sum(population)),",
  " evacuating: \(sum(to_evacuate)))\n",
  "population = ", mat(at_risk), "\n",
  "% --- Shelters ---\n",
  "n_shelters = \(NS);\n",
  "shelter_row      = \(shelter_row);\n",
  "shelter_col      = \(shelter_col);\n",
  "shelter_capacity = \(shelter_capacity);\n\n",
  "% --- Fire arrival time per cell (minutes) ---\n",
  "% First block of the cell reached; \(never_min) = never reached\n",
  "fire_arrival = ", mat(fire_arrival), "\n",
  "% --- Evacuation parameters ---\n",
  "alert_delay = \(ALERT_DELAY);\n",
  "travel_time_step = \(TRAVEL_TIME_STEP);   % cell of \(cell_m) m at \(EVAC_SPEED_KMH) km/h\n",
  "horizon = \(evac_horizon_min);   % evacuation horizon (minutes); fire simulated over \(horizon_min)\n"
];
