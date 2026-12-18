# Reproducing CEMM Neural N12

## Independent checks

Extract the evidence archive and run python -B verify12.py from its root. The verifier uses the standard library. It checks package digests, the two inference manifests, per-item predictions against paired scores, novel retrieval hashes, modifier outcomes, chapter predictions and transfer controls. Full regrading from references requires the datasets. Hashes check consistency within the release.

The experiment ran locally on Windows x64 with Python 3.13.4, NumPy 2.3.1, ONNX Runtime 1.20.1, PyTorch 2.6.0, pyarrow 24.0.0, safetensors 0.5.3, psutil 7.2.2 and tokenizers 0.21.1. Follow START.md in the build for local use.

## Data and training

Start in a scratch copy of the evidence. Copy the build's runtime directory to N12. The development archive includes data11/sq.npz, the original pair features, training targets and development mask. fit12.py fits a 16-unit comparison network with two outputs and a structural frequency table. Run it in an isolated copy. It overwrites weights/pair12.npz and trial12/fit.json. Regenerating a compressed array may change the binary hash. The shipped weights were frozen before scoring.

N11 predictions were authenticated against the N11 evidence archive with SHA-256 b2960af0c4c196b823dc069d32dee5cf8899339963508032a83a238474daa056. trial12/lock.json pins the benchmark reader and weights. trial12/runtime.json also pins the separately developed long-document code. The earlier book revision is documented under trial12/pilot. Only narrative12.py and semantic_math/archive12.py changed between these book revisions. The short-reader manifest excludes the four book-only modules. Tests and research scripts are covered by package checksums.

## Full validation

Supply comprehension/sq.jsonl, mc.jsonl, middle_test, n8final/extra-panel.json and n8final/high-panel.json. Original hashes are checked by check_panels.py and release9/lock.json. Fresh speed and mini probes require the original N2 and N11 source trees and MiniLM model files under comprehension per n8final/lock.json. Start without any trial12/round directories for new timing, as complete trials are reused. The original datasets, novel, private archives and baseline models are excluded.

~~~powershell
python -B N12/research/run12.py sq mc race extra high
python -B N12/research/analyze12.py
python -B N12/research/timing12.py
foreach ($m in "short","book","mini") { python -B N12/research/probes12.py N12 $m }
foreach ($m in "short","book") { python -B N12/research/probes12.py N11 $m }
foreach ($m in "n12","n12short","mini") { python -B N12/research/temporal12.py $m }
python -B N12/research/transfer12.py
~~~

The CSV model columns are binary normalized exact match or forced rank correctness. _ordinary grades actual answers and _guess counts attempts. Action is the recommendation at comparison time. Path is the final route. The untrained column disables the contextual preference decision only. It leaves underlying trained models in place. Detailed native modifier probes and their source roots are described in MODALS.md.

## Novel and autonomous role prediction

The [Project Gutenberg text](https://www.gutenberg.org/ebooks/1342) was read from data10/novel.txt with SHA-256 3f6bb9d6f78e0293b56acd4714dd68cb7d6d1d293402031ce9d5a216bcaf9d75. Chapter headers separate 61 sections. The initial front matter and ending license are excluded. Edition artifacts within chapters remain. Each source address contains chapter, sequence, character offset, length and UTF-8 SHA-256. Start with a fresh data12 directory and an existing ../outputs directory for the optional HTML report.

~~~powershell
python -B N12/research/novel12.py
python -B N12/research/sequence12.py
python -B N12/research/atlas12.py
~~~

The index retains source text in plaintext and is omitted from the distribution. The novel script verifies the same excerpt hashes used by N11 and MiniLM. The forecast script compares two instances initialized from the same frozen model. For each chapter, both predict all later-role labels before the adaptive instance receives that chapter's observations. An observation is a repeat of an entity within six records, deduplicated by operator, role and next role within the chapter. The labels come from recorded participant roles. No reference answers are involved.
