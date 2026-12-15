import copy
import json
import math
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from checker.cases import last_slot, closing_loader
from checker.io import read_model, read_state
from checker.model import Model, WAIT
from checker.replay import check_state, check_step
from checker.replay_file import check_trace
from checker.run import simulate
from checker.search import solve, Verdict


class ValidationTests(unittest.TestCase):
    def test_invalid_model_fields(self):
        model, _ = last_slot()
        bad = [
            {"capacities": (True, 1, 1, 2, 1)},
            {"horizon": -1}, {"horizon": math.nan},
            {"durations": (0, 1)}, {"repair_delay": 0},
            {"inspection": 100}, {"rework": -1},
            {"routes": ((0, 2, 1, 3),)}, {"reach": ((0, 99),)},
            {"arm_until": (1,)}, {"retry_limit": True},
            {"routes": ((0, 0, 3),)}, {"routes": ((),)},
        ]
        for change in bad:
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(model, **change)

    def test_invalid_states_rejected_by_both_validators(self):
        model, state = last_slot()
        bad = [
            {"locations": (0, 2)}, {"locations": (0, -2)},
            {"steps": (0, 99)}, {"steps": (0, -1)},
            {"carrying": (1, 1)}, {"carrying": (-1, 99)},
            {"remaining": (0, 0)}, {"remaining": (0, 100)},
            {"time": -1}, {"time": True}, {"faults": 1},
            {"retries": (2, 1)}, {"locations": (0,)},
        ]
        for change in bad:
            broken = replace(state, **change)
            with self.subTest(change=change):
                for validate in (model.validate, lambda s: check_state(model, s)):
                    with self.assertRaises(ValueError):
                        validate(broken)

    def test_invalid_budgets(self):
        model, state = last_slot()
        for name, value in (("max_states", -1), ("max_states", True),
                            ("max_outcomes", -1), ("seconds", float("nan")),
                            ("seconds", float("inf")), ("seconds", -1)):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                solve(model, state, **{name: value})

    def test_loader_rejects_unknown_or_incomplete_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.json"
            for data in ([], {}, {"horizon": 10}, {"surprise": 1}):
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    read_model(path)

    def test_deadlock_baseline_and_controller_replay(self):
        model, state = last_slot()
        baseline = simulate(model, state, "first", seed=1)
        controller = simulate(model, state, "controller", seed=1)
        self.assertEqual(check_trace(model, baseline, state)["reason"], "deadlock")
        self.assertEqual(check_trace(model, controller, state)["reason"], "complete")
        self.assertEqual(baseline[-2]["state"]["time"], 1)
        self.assertEqual(controller[-2]["state"]["time"], 8)

    def test_wait_baseline_and_controller_replay(self):
        model, state = closing_loader()
        self.assertEqual(check_trace(model, simulate(model, state, "wait"), state)["reason"], "deadlock")
        self.assertEqual(check_trace(model, simulate(model, state), state)["reason"], "complete")

    def test_replay_rejects_wrong_initial_and_false_completion(self):
        model, state = last_slot()
        trace = simulate(model, state, "first", seed=1)
        with self.assertRaisesRegex(ValueError, "initial"):
            check_trace(model, trace)
        trace[-1]["reason"] = "complete"
        with self.assertRaisesRegex(ValueError, "completion"):
            check_trace(model, trace, state)

    def test_replay_rejects_tampered_event_and_truncation(self):
        model, state = last_slot()
        trace = simulate(model, state)
        with self.assertRaisesRegex(ValueError, "stop"):
            check_trace(model, trace[:-1], state)
        corrupted = copy.deepcopy(trace)
        corrupted[1]["state"]["time"] += 1
        with self.assertRaises(ValueError):
            check_trace(model, corrupted, state)
        corrupted = copy.deepcopy(trace)
        corrupted[1]["action"] = [-2, -1]
        with self.assertRaises(ValueError):
            check_trace(model, corrupted, state)

    def test_replay_independent_of_production_transitions(self):
        model, state = last_slot()
        trace = simulate(model, state)
        with patch.object(Model, "outcomes", side_effect=AssertionError), \
             patch.object(Model, "moves", side_effect=AssertionError), \
             patch.object(Model, "validate", side_effect=AssertionError):
            self.assertEqual(check_trace(model, trace, state)["reason"], "complete")

    def test_terminal_model_with_zero_budget(self):
        model = Model((1,), ((0,),), (), (), -1, -1, 0, 0, 1, 0)
        self.assertEqual(solve(model, max_states=0, seconds=0).verdict, Verdict.SAFE)
