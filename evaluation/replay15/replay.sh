#!/usr/bin/env bash
# Supply the root of either extracted release. All output goes to a new directory.
set -eu
root="$(cd "$1" && pwd)"
here="$(cd "$(dirname "$0")" && pwd)"
out="$(mktemp -d)"
echo "Evidence directory $out"
export PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1
cd "$out"
for test in run contrasts native revision extension diagnose controls trace isolate; do
    python3 -B "$here/$test.py" "$root" >"$test.log"
done
python3 -B "$here/../transfer_15.py" "$root" >transfer.json
python3 -B "$here/../transfer_15.py" "$root" --prose >prose.json
(cd "$root"
 python3 -B -m evaluation.age5_general_comprehension --out "$out/age.json" >"$out/age_summary.json"
 python3 -B -m evaluation.gutenberg_child >"$out/peter.json"
)
