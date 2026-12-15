"""Produce replayable traces from a proved policy or a first-legal baseline."""
import argparse
import json
import random
from pathlib import Path

from .io import read_model, read_state, state_dict
from .model import WAIT
from .search import solve, Verdict


def simulate(model, initial, strategy="controller", seed=0, max_states=100000, seconds=10):
    model.validate(initial)
    rng = random.Random(seed)
    result = solve(model, initial, max_states=max_states, seconds=seconds) if strategy == "controller" else None
    records = [dict(kind="initial", state=state_dict(initial))]
    current = initial
    while not model.complete(current) and current.time < model.horizon:
        moves = model.moves(current)
        if not moves:
            break
        if strategy == "controller":
            if result.verdict != Verdict.SAFE:
                records.append(dict(kind="stop", reason=result.verdict.value))
                return records
            action = result.policy[current]
        elif strategy == "wait":
            action = WAIT if WAIT in moves else moves[0]
        elif strategy == "first":
            action = moves[0]
        else:
            raise ValueError("unknown strategy")
        children = model.outcomes(current, action)
        # Seeded world selections are recorded as states, so the replay checker
        # checks the actual choices without relying on random-number algorithms.
        child = children[rng.randrange(len(children))]
        records.append(dict(kind="step", action=action, state=state_dict(child)))
        current = child
    if model.complete(current) and current.time <= model.horizon:
        status = "complete"
    elif current.time >= model.horizon:
        status = "horizon"
    else:
        status = "deadlock"
    records.append(dict(kind="stop", reason=status))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--strategy", choices=("controller", "first", "wait"), default="controller")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--trace", type=Path, required=True)
    args = parser.parse_args()
    try:
        model = read_model(args.model)
        state = read_state(json.loads(args.state.read_text())) if args.state else model.initial()
        records = simulate(model, state, args.strategy, args.seed)
        args.trace.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records))
        print(json.dumps(dict(result=records[-1]["reason"], steps=len(records) - 2), sort_keys=True))
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
