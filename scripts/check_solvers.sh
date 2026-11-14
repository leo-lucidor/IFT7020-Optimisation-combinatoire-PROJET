#!/usr/bin/env bash
# Étape 6 du plan : vérifie que MiniZinc, Chuffed et OR-Tools CP-SAT fonctionnent.
# Usage : ./scripts/check_solvers.sh
set -u

if ! command -v minizinc >/dev/null 2>&1; then
  echo "ERREUR : minizinc introuvable dans le PATH."
  exit 1
fi

echo "== $(minizinc --version | head -n 1)"
echo
echo "== Solveurs installés :"
minizinc --solvers
echo

tmp=$(mktemp -d)
cat > "$tmp/test.mzn" <<'EOF'
include "alldifferent.mzn";
array[1..4] of var 1..4: x;
constraint alldifferent(x);
constraint x[1] < x[2];
solve minimize x[1] * 10 + x[4];
EOF

status=0
for solver in chuffed cp-sat; do
  printf "== Test %-8s : " "$solver"
  if out=$(minizinc --solver "$solver" "$tmp/test.mzn" 2>&1) && echo "$out" | grep -q "=========="; then
    echo "OK"
  else
    echo "ÉCHEC"
    echo "$out" | sed 's/^/   /'
    status=1
  fi
done

rm -rf "$tmp"
exit $status
