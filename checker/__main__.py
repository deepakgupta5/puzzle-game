import argparse
import json
from pathlib import Path
from .io import read_model, read_state, state_dict
from .search import solve, Verdict, state_key
from .certificate import verify


def main():
    parser = argparse.ArgumentParser(description="Bounded cell reachability checker")
    parser.add_argument("model", type=Path)
    parser.add_argument("--state", type=Path, help="Start from a saved intermediate state")
    parser.add_argument("--states", type=int, default=100000)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--outcomes", type=int, default=1000000)
    parser.add_argument("--policy", type=Path, help="Write a deterministically ordered policy")
    args = parser.parse_args()
    try:
        model = read_model(args.model)
        initial = read_state(json.loads(args.state.read_text())) if args.state else model.initial()
        result = solve(model, initial, args.states, args.seconds, args.outcomes)
        checked = {"states": 0, "edges": 0}
        if result.verdict == Verdict.SAFE:
            checked = verify(model, initial, result.policy, result.ranks)
        if args.policy:
            records = [{"state": state_dict(s), "action": result.policy.get(s),
                        "rank": result.ranks[s]} for s in sorted(result.ranks, key=state_key)]
            args.policy.write_text(json.dumps(records, sort_keys=True, indent=2) + "\n")
        print(json.dumps(dict(verdict=result.verdict, explored=result.explored,
                              cache_hits=result.hits, checked_policy=checked,
                              frontier=result.frontier, reason=result.reason,
                              outcomes=result.outcomes,
                              actions=[dict(action=a, verdict=v) for a, v in
                                       sorted(result.action_verdicts.items())]), sort_keys=True))
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
