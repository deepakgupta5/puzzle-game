import argparse
import json
from dataclasses import asdict
from pathlib import Path
from .model import Model
from .search import solve
from .replay import check_step


def read_model(path):
    raw = json.loads(path.read_text())
    fields = set(Model.__dataclass_fields__)
    if set(raw) != fields:
        raise ValueError("model fields differ from schema")
    for key in ("capacities", "durations"):
        raw[key] = tuple(raw[key])
    for key in ("routes", "reach"):
        raw[key] = tuple(tuple(row) for row in raw[key])
    model = Model(**raw)
    if not model.capacities or any(type(c) is not int or c <= 0 for c in model.capacities):
        raise ValueError("positive capacities required")
    if len(model.durations) != len(model.reach) or any(d <= 0 for d in model.durations):
        raise ValueError("one positive duration per arm required")
    if model.horizon < 0 or model.fault_limit < 0 or model.retry_limit < 0 or model.repair_delay < 1:
        raise ValueError("invalid bounds")
    for route in model.routes:
        if not route or any(type(n) is not int or not 0 <= n < len(model.capacities) for n in route):
            raise ValueError("invalid route")
        for index, node in enumerate(route[:-1]):
            if node == model.inspection and route[index + 1] == model.rework:
                if model.inspection not in route[index + 1:]:
                    raise ValueError("rework loop must return to inspection")
    for nodes in model.reach:
        if any(n < 0 or n >= len(model.capacities) for n in nodes):
            raise ValueError("invalid arm reach")
    model.initial()
    return model


def main():
    parser = argparse.ArgumentParser(description="Bounded cell reachability checker")
    parser.add_argument("model", type=Path)
    parser.add_argument("--states", type=int, default=100000)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.states < 0 or args.seconds < 0:
        parser.error("budgets must be nonnegative")
    try:
        model = read_model(args.model)
        result = solve(model, max_states=args.states, seconds=args.seconds)
        pending = [model.initial()]
        seen = set()
        checked = 0
        while pending:
            state = pending.pop()
            if state in seen or state not in result.policy:
                continue
            seen.add(state)
            action = result.policy[state]
            for child in model.outcomes(state, action):
                check_step(model, state, action, child)
                checked += 1
                pending.append(child)
        print(json.dumps(dict(verdict=result.verdict, explored=result.explored,
                              cache_hits=result.hits, checked_policy_edges=checked), sort_keys=True))
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
