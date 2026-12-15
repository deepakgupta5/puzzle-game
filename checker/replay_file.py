"""Check a saved trace without calling the production transition model."""
import argparse
import json
from pathlib import Path

from .io import read_model, read_state
from .reference import finished, transitions, initial_state
from .replay import check_state, check_step


def check_trace(model, records, expected_initial=None):
    iterator = iter(records)
    first = next(iterator, None)
    if not isinstance(first, dict) or set(first) != {"kind", "state"} or first["kind"] != "initial":
        raise ValueError("trace must start with an initial state")
    state = read_state(first["state"])
    check_state(model, state)
    expected_initial = expected_initial if expected_initial is not None else initial_state(model)
    if state != expected_initial:
        raise ValueError("trace does not start at the expected initial state")
    stopped = False
    count = 0
    reason = None
    for row in iterator:
        if stopped:
            raise ValueError("records after stop")
        if not isinstance(row, dict):
            raise ValueError("trace record must be an object")
        if row.get("kind") == "step" and set(row) == {"kind", "action", "state"}:
            if not isinstance(row["action"], (list, tuple)):
                raise ValueError("action must be an array")
            action = tuple(row["action"])
            after = read_state(row["state"])
            check_step(model, state, action, after)
            state = after
            count += 1
        elif row.get("kind") == "stop" and set(row) == {"kind", "reason"}:
            reason = row["reason"]
            completed = finished(model, state) and state.time <= model.horizon
            if reason == "complete" and not completed:
                raise ValueError("false completion")
            if reason == "horizon" and (state.time < model.horizon or completed):
                raise ValueError("false horizon stop")
            if reason == "deadlock" and (completed or state.time >= model.horizon or transitions(model, state)):
                raise ValueError("false deadlock")
            if reason not in ("complete", "horizon", "deadlock", "unproven", "unsafe"):
                raise ValueError("unknown stop reason")
            # Search verdicts are labels here. They require the search/policy
            # checks separately; replay checks the physical trace only.
            stopped = True
        else:
            raise ValueError("invalid trace record")
    if not stopped:
        raise ValueError("trace has no stop record")
    return dict(steps=count, final_tick=state.time, reason=reason, physical_trace_valid=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--state", type=Path, help="Expected intermediate starting state")
    args = parser.parse_args()
    try:
        model = read_model(args.model)
        expected = read_state(json.loads(args.state.read_text())) if args.state else None
        with args.trace.open() as stream:
            report = check_trace(model, (json.loads(line) for line in stream), expected)
        print(json.dumps(report, sort_keys=True))
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
