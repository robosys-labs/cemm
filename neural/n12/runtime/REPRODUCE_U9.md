# U9 replay

## Package verification

From an unmodified extraction, run `python -B evaluation/check9.py` and the three test commands in README.md. The checker validates SHA-256 files, both runtime locks, the first comparison receipts, control totals and post-lock differences. The package excludes private journals, datasets, Git history and virtual environments.

## Setup

Evaluation used Python 3.12.9, NumPy 2.3.5, PyArrow 26.0.1 for conversion and scikit-learn 1.8.0 for fitting. Use disposable copies for scoring. Raw runs use exclusive file creation and summary files are overwritten.

The base U8 SHA256SUMS file had SHA-256 `59e100c5ca64fb39523d69f49a56e763872074a3c270e173bad7134862101185`. Recreate U7 and U8 data as described in U8's REPRODUCE.md. Keep u7run and u8run under the same private directory, including the final U8 open responses in u8run/final8.jsonl. The original input hashes are in [frozen9.json](evaluation/frozen9.json). Sources include SQuAD, MCTest and the [HotpotQA validation data](https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/main/distractor/validation-00000-of-00001.parquet). See the [dataset project](https://hotpotqa.github.io/) for attribution and license.

Set `$root` to that private directory. Set `$u8`, `$repo`, `$v150` and `$lab` to the original U8 source, the current Ember source, the extracted 1.50 root with sparse112.py and the U5 lab directory with u5lab. Set `$locked` to a new, unused directory for the first version and `$release` to a disposable extraction of U9.

```powershell
$env:PYTHONUTF8 = '1'
Set-Location $release
$out = Join-Path $root 'u9run'
New-Item -ItemType Directory -Path $out
python -B evaluation/freeze9.py "$root/u7run" "$root/u8run" $out
if ((Get-FileHash "$out/frozen9.json").Hash -ne (Get-FileHash "evaluation/frozen9.json").Hash) {throw 'Manifest mismatch'}
Copy-Item -LiteralPath $release -Destination $locked -Recurse
foreach ($name in 'activation.py','observations.py','derivation.py') {
    Copy-Item -LiteralPath "$locked/evidence/locked/$name.txt" -Destination "$locked/$name" -Force
}
Set-Location $locked
python -B evaluation/run9.py $u8 $out u8 pairs links
python -B evaluation/prior9.py ember $repo $out
python -B evaluation/prior9.py 150 $v150 $out
python -B evaluation/run9.py . $out u9 inspect prior7 mc500 blind practice practiceB compare bridge order2 bridge2 pairs links
foreach ($mode in 'no-activation','no-analogies','no-mentions','no-descriptions') {
    python -B evaluation/run9.py . $out $mode pairs links
}
python -B evaluation/compare9.py $out
python -B evaluation/effect9.py $out
Set-Location $release
python -B evaluation/run9.py . $out release9 inspect prior7 mc500 blind practice practiceB compare bridge order2 bridge2 pairs links
python -B evaluation/post9.py $out
python -B evaluation/trace9.py $u8 $root evidence/trace8.json
python -B evaluation/trace9.py . $root evidence/trace9.json
python -B evaluation/capture9.py
python -B evaluation/atlas9.py
python -B evaluation/controls.py $lab
```

The first lock predates test_u9_roles.py. Its 362-test total excludes those eleven later tests. The delivery includes 373. Training is unnecessary for replay. To regenerate the packaged contextual selector, run `python -B evaluation/fit9.py "$root/u7run"` from the first lock in a separate working copy. Fitting uses the same 1,800 fit7 and 2,300 mix7 examples as U7. It keeps 3,433 queries with a reachable reference among the top 80 candidates, producing 247,026 candidate rows, 373 features and 5,699 positive rows. The export's largest tested logit difference was below 1e-14. Evaluation includes every question, even when the reference is unreachable.

The first comparison combines the frozen U8 development receipts with a new U8 run on the 1,090 unseen cases. Exact and token F1 use the project's normalization. Paired intervals resample 5,000 times at the full supplied text block level. The three intervals in results.json correspond to exact, F1 and availability. Conditional support uses overlap with annotated evidence positions, which can differ from the local sentence splitter. Source addresses and answer hashes remain available for auditing. No benchmark label is supplied to open inference.

The activated selector was developed on the old sources. The registered 90 comparisons and 1,000 bridges were scored after freezing. The two narrow ranking interventions and the football correction followed inspection. The 1.50 adapter catches a reader KeyError and retains the affected row as an unanswered question. The final retrospective run altered 101 receipts. One hundred changed evidence metadata only. The one changed answer used the subject, marked club and founding date, and lost exactness when either article was removed. The independently scored 269/1,090 remains separate from the 270/1,090 replay.
