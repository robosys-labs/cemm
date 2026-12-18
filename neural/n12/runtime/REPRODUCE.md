# U10 replay

From a clean extraction, run Python 3.12 with NumPy. Verification uses the packed cases and paired outcomes. No private journal, training corpus, benchmark corpus or virtual environment is bundled. Use a separate copy for measurements.

~~~powershell
python -B evaluation/check10.py
python -B -m unittest -q
python -B evaluation/chat_test.py
python -B evaluation/effect_gate.py
python -B debug_nucleus.py --demo
python -B evaluation/capture10.py
~~~

The optional UI test requires Playwright with Chromium. Run python -B evaluation/ui_debug_test.py. The U9 comparison remains in TRACES_U9.html. The original U9 debugger test for empty ENTITY and a VALUE filler remains in the separate U9 release. The U10 test checks a provisional ENTITY and a bound ENTITY filler. No old reader assertions were relaxed.

## Recreate external measurements

Follow [U9 data preparation](REPRODUCE_U9.md) in the U9 source to obtain the u7run, u8run and u9run directories, including the delivered release9.jsonl. The original HotpotQA validation input and split hashes are in evaluation/frozen10.json. The fresh group consists of all 702 available disjoint items after the deterministic filter. Its JSONL has no published answers in the model features. Use the original Python 3.12.9 environment with NumPy 2.3.5, PyArrow 26.0.1 for freezing and scikit-learn 1.8.0 for optional fitting.

Set $root to the private data directory, $u9 to the delivered U9 reader, $repo to the current Ember source and $v150 to the 1.50 directory containing sparse112.py. The output directory must be new. Run from a disposable copy of U10. The evaluation script imports the selected reader from the first path argument.

~~~powershell
$env:PYTHONUTF8 = '1'
$d = Join-Path $root 'u10run'
New-Item -ItemType Directory -Path $d
python -B evaluation/freeze10.py "$root/u7run" "$root/u8run" $d
if ((Get-FileHash "$d/frozen10.json").Hash -ne (Get-FileHash evaluation/frozen10.json).Hash) {throw 'Manifest mismatch'}
python -B evaluation/run10.py $u9 $d u9 fresh
python -B evaluation/prior10.py ember $repo $d
python -B evaluation/prior10.py 150 $v150 $d
python -B evaluation/run10.py . $d final10 fresh inspect prior7 mc500 blind practice practiceB compare bridge order2 bridge2 pairs links
foreach ($mode in 'old-selector','masked','no-joins') {
    python -B evaluation/run10.py . $d $mode fresh
}
python -B evaluation/compare10.py $d
python -B evaluation/profile10.py . $d final10
python -B evaluation/profile10.py $u9 $d u9
python -B debug_nucleus.py --demo
~~~

Reproduction of the optional refit in a disposable copy uses python -B evaluation/fit10.py "$root/u7run". It overwrites nucleus/context10.npz. The 4,100 existing training questions yielded 3,433 groups with an eligible reference and 247,026 candidate rows. No new open-answer labels entered fitting. The exported logits matched the fitted model on the sampled rows within 9e-15. The pre-score lock covers the shipped weights. No refit is required for inference.

The first 702 receipts are the new group. The next 5,251 cover the original 1,846 passages, followed by other prior groups. The split name fresh also appears in older data. Identify the new group by its position and manifest. The score script compares IDs and source fingerprints. Paired fields are named in evidence10/results.json. For the historical baseline, fields absent from the U9 raw file such as handle counts are unavailable. No structural inference should be drawn from zero-filled historical counters. The 702 new U9 captures measured handles directly.

The initial development harness stopped on an input that returned before opening a view. Its partial output was discarded. The locked harness retains such responses and separately checks the unchanged replay for effects. The new U9 group opened a view in every case. Profiling is a post-lock diagnostic. Both profiled answer streams matched their scored runs. Times and arena numbers are process-specific. The runtime locks retain the pre-score debugger under evidence10/debug_nucleus.py.txt because offline presentation changed after scoring. The package hash manifest also covers the current renderer.

