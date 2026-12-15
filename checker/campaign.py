"""Reproducible stress tests with an independent transition interpreter.

Run in bounded batches. A JSON checkpoint contains the next seed and aggregate
counts. Unexpected differences stop the campaign and write a reproducer.
"""
import argparse
import json
import random
import time
from dataclasses import asdict
from pathlib import Path

from .certificate import verify
from .model import Model
from .reference import exhaustive, transitions, ReferenceLimit
from .replay import check_step
from .search import solve, Verdict


def generated(seed):
    rng = random.Random(seed)
    nodes = rng.randint(4, 6)
    parts = rng.randint(1, 3)
    arms = rng.randint(1, 3)
    inspection, rework = nodes - 2, 1
    routes = []
    for _ in range(parts):
        middle = rng.sample(range(1, nodes - 2), rng.randint(0, nodes - 3))
        if rng.choice((False, True)):
            middle.append(inspection)
        route = [0] + middle + [nodes - 1]
        if inspection in route and rng.choice((False, True)):
            index = route.index(inspection)
            route[index + 1:index + 1] = [rework, inspection]
        routes.append(tuple(route))
    reach = []
    for arm in range(arms):
        if rng.randrange(3):
            reach.append(tuple(range(nodes)))
        else:
            reach.append(tuple(sorted(rng.sample(range(nodes), rng.randint(2, nodes)))))
    capacity = (parts,) + tuple(rng.randint(1, 2) for _ in range(nodes - 2)) + (parts,)
    return Model(capacity, tuple(routes), tuple(reach),
                 tuple(rng.randint(1, 3) for _ in reach),
                 inspection, rework, rng.randint(0, 2), rng.randint(0, 2),
                 rng.randint(1, 3), rng.randint(2, 20),
                 tuple(rng.choice((-1, -1, -1, 2, 5, 9)) for _ in reach))


def check_seed(seed):
    model = generated(seed)
    initial = model.initial()
    rng = random.Random(seed)
    pending, seen = [initial], set()
    edges = 0
    # Reachable-state differential testing also covers losing states which
    # an optimal policy would never enter.
    while pending and len(seen) < 120:
        state = pending.pop(rng.randrange(len(pending)))
        if state in seen:
            continue
        seen.add(state)
        expected = transitions(model, state)
        assert set(model.moves(state)) == set(expected), "legal move mismatch"
        for action, reference_children in expected.items():
            actual = model.outcomes(state, action)
            assert set(actual) == set(reference_children), "world outcome mismatch"
            for child in actual:
                model.validate(child)
                check_step(model, state, action, child)
                edges += 1
                if child not in seen:
                    pending.append(child)
    result = solve(model, max_states=3000, seconds=0.3, max_outcomes=25000)
    certificate_edges = 0
    if result.verdict == Verdict.SAFE:
        certificate_edges = verify(model, initial, result.policy, result.ranks)["edges"]
    reference = "limited"
    calls = 0
    try:
        brute = exhaustive(model, max_calls=15000)
        reference = "safe" if brute.safe else "unsafe"
        calls = brute.calls
        if result.verdict != Verdict.UNPROVEN:
            assert result.verdict.value == reference, "AND/OR verdict mismatch"
    except ReferenceLimit:
        pass
    # For every proved result, partial search must never prove the opposite.
    small = solve(model, max_states=rng.randint(0, 12), seconds=0.1, max_outcomes=50)
    if result.verdict != Verdict.UNPROVEN and small.verdict != Verdict.UNPROVEN:
        assert small.verdict == result.verdict, "partial search contradiction"
    return dict(edges=edges, states=len(seen), verdict=result.verdict.value,
                reference=reference, calls=calls, certificate_edges=certificate_edges)


def save(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if not 0 < args.seconds <= 1200:
        parser.error("batch duration must be between 0 and 1200 seconds")
    totals = dict(next_seed=args.seed, cases=0, edges=0, states=0, calls=0,
                  certificate_edges=0, safe=0, unsafe=0, unproven=0,
                  reference_safe=0, reference_unsafe=0, reference_limited=0,
                  wall_seconds=0, cpu_seconds=0, failures=0)
    if args.checkpoint.exists():
        totals = json.loads(args.checkpoint.read_text())
    started, cpu = time.monotonic(), time.process_time()
    deadline = started + args.seconds
    last_save = started
    while time.monotonic() < deadline:
        seed = totals["next_seed"]
        try:
            result = check_seed(seed)
        except Exception as error:
            totals["failures"] += 1
            save(args.checkpoint, totals)
            save(args.checkpoint.with_suffix(".failure.json"),
                 dict(seed=seed, error=repr(error)))
            raise
        totals["next_seed"] += 1
        totals["cases"] += 1
        for name in ("edges", "states", "calls", "certificate_edges"):
            totals[name] += result[name]
        totals[result["verdict"]] += 1
        totals["reference_" + result["reference"]] += 1
        now = time.monotonic()
        if now - last_save >= 30:
            totals["wall_seconds"] += now - started
            totals["cpu_seconds"] += time.process_time() - cpu
            started, cpu = now, time.process_time()
            # Preserve a fixed batch deadline independently of checkpoint timers.
            save(args.checkpoint, totals)
            last_save = now
    totals["wall_seconds"] += time.monotonic() - started
    totals["cpu_seconds"] += time.process_time() - cpu
    save(args.checkpoint, totals)
    print(json.dumps(totals, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
