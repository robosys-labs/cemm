"""Run from the repository root with python3 -B evaluation/resources.py.

Synthetic workload for cost measurement only. No evaluation examples, gold
answers, training state or random seeds are needed. The timers include public
projection and proof creation. Memory is measured in a separate replay to
avoid inflating any reported duration with allocation tracking.
"""
from __future__ import annotations
import gc
import json
from math import ceil
import platform
from pathlib import Path
import string
import sys
from tempfile import TemporaryDirectory
import time
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cemm_sapiens import Sapiens, BeliefKernel, QueryPlan


REPEATS = 41
QUERY = 'Who has the red ball?'
NEW_QUERY = 'Who has the blue cup?'


def elapsed(method, *args, **kwargs):
    start = time.perf_counter_ns()
    result = method(*args, **kwargs)
    return result, round((time.perf_counter_ns() - start) / 1_000_000, 5)


def name(n):
    alphabet = string.ascii_lowercase
    return 'Liro' + alphabet[n // 676] + alphabet[n // 26 % 26] + alphabet[n % 26]


def ask(model, query):
    answer, first = elapsed(model.ask, query)
    times = sorted(elapsed(model.ask, query)[1] for _ in range(REPEATS))
    return dict(first_ask_ms=first, ask_p50_ms=times[ceil(.50 * REPEATS) - 1],
                ask_p95_ms=times[ceil(.95 * REPEATS) - 1], answer=answer.value,
                status=answer.status, candidates=len(model.alternatives(query)))


def memory(story):
    gc.collect()
    tracemalloc.start()
    model = Sapiens().read(story, source='story')
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return dict(python_live_bytes=current, python_peak_bytes=peak,
                events=len(model.nucleus.events), states=len(model.nucleus.states),
                records=model.revision)


def scale(n, path):
    story = ' '.join(['Jules has the red ball.'] +
                     [f'{name(i)} saw the bird.' for i in range(n - 1)])
    model = Sapiens()
    _, read = elapsed(model.read, story, source='story')
    query = ask(model, QUERY)
    _, add = elapsed(model.read, 'Mira has the blue cup.', source='added')
    appended = model.ask(NEW_QUERY).value
    _, save = elapsed(model.save, path)
    restored, load = elapsed(Sapiens.load, path)
    reloaded = restored.ask(NEW_QUERY).value
    _, withdraw = elapsed(restored.retract, 'added')
    removed = restored.ask(NEW_QUERY).value
    retained = restored.ask(QUERY).value
    return dict(sentences=n, read_ms=read, append_one_ms=add, save_ms=save,
                checkpoint_bytes=path.stat().st_size, load_ms=load,
                retract_append_ms=withdraw, appended=appended, reloaded=reloaded,
                removed=removed, retained=retained, **query, **memory(story))


def ambiguity(n):
    story = ' '.join(f'{name(i)} saw the bird.' for i in range(n))
    model = Sapiens()
    _, read = elapsed(model.read, story, source='witnesses')
    return dict(witnesses=n, read_ms=read, **ask(model, 'Who saw the bird?'))


def alternatives(n):
    kernel = BeliefKernel()
    a, b = kernel.new_entity(), kernel.new_entity()
    for i in range(n):
        m = kernel.mention(i, 'speaker', ((a, .5), (b, .5)))
        kernel.add_event('speak', {'actor': m})
    plan = QueryPlan(('?x',), (('role', '?v', 'actor', '?x'),), ('count', '?x'))
    rows, duration = elapsed(kernel.solve, plan)
    return dict(mentions=n, possible_assignments=2**n, limit=plan.max_assignments,
                solve_ms=duration, status=rows[0].status if rows else 'empty',
                truncated=any(r.truncated for r in rows),
                counts=[dict(count=r.value, mass=r.probability) for r in rows if not r.truncated])


def main():
    Sapiens().read('Ava saw the bird.').ask('Who saw the bird?')
    start = time.perf_counter()
    with TemporaryDirectory() as td:
        sizes = [scale(n, Path(td) / 'checkpoint.json') for n in (1, 10, 20, 100, 1000)]
    public = [ambiguity(n) for n in (1, 2, 4, 16, 32, 64, 128)]
    native = [alternatives(n) for n in (1, 4, 8, 12, 17)]
    return dict(python=platform.python_version(), machine=platform.machine(),
                system=platform.system(), elapsed_s=round(time.perf_counter()-start, 3),
                notes=[
                    'One unmeasured warm-up. Each story has one possession and distinct named distractors.',
                    'Single wall-time samples for changes, read, save and load. Model creation excluded from read.',
                    f'Ask percentiles use {REPEATS} repeated calls after the separately timed first call, nearest rank.',
                    'Append is one public read, including any full replay. Withdrawal runs on the reloaded checkpoint.',
                    'Tracemalloc uses a separate cold instance for constructor and read. Excludes native allocations, RSS and imports.',
                    'Public ambiguity uses distinct witnesses. Native ambiguity counts distinct speakers across binary references.',
                    'Synthetic, single-process measurements. No concurrency, accuracy or production throughput claims.'
                ], story_scale=sizes, public_ambiguity=public, native_ambiguity=native)


if __name__ == '__main__':
    print(json.dumps(main(), indent=2, allow_nan=False))
