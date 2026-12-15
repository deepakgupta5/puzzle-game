import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from checker.cases import last_slot, closing_loader
from checker.certificate import verify
from checker.model import Model, WAIT
from checker.reference import exhaustive, transitions
from checker.replay import check_step
from checker.search import solve, Verdict


class GameTests(unittest.TestCase):
    def check_action(self, model, state, action, expected):
        results = [solve(model, child).verdict for child in model.outcomes(state, action)]
        combined = Verdict.SAFE if all(v == Verdict.SAFE for v in results) else Verdict.UNSAFE
        self.assertEqual(combined, expected)

    def test_last_slot_requires_wait(self):
        model, state = last_slot()
        self.assertEqual(model.moves(state), ((0, 0), WAIT))
        self.check_action(model, state, (0, 0), Verdict.UNSAFE)
        self.check_action(model, state, WAIT, Verdict.SAFE)
        result = solve(model, state)
        self.assertEqual(result.policy[state], WAIT)
        self.assertEqual(result.action_verdicts, {(0, 0): Verdict.UNSAFE, WAIT: Verdict.SAFE})
        self.assertTrue(exhaustive(model, state).safe)
        self.assertGreater(verify(model, state, result.policy, result.ranks)["edges"], 10)

    def test_wait_permanently_loses_only_loader(self):
        model, state = closing_loader()
        self.check_action(model, state, WAIT, Verdict.UNSAFE)
        self.check_action(model, state, (0, 0), Verdict.SAFE)
        result = solve(model, state)
        self.assertEqual(result.policy[state], (0, 0))
        self.assertEqual(result.action_verdicts, {(0, 0): Verdict.SAFE, WAIT: Verdict.UNSAFE})
        self.assertTrue(exhaustive(model, state).safe)
        stalled = model.outcomes(state, WAIT)[0]
        # Extending the horizon does not restore the closed arm.
        self.assertEqual(solve(replace(model, horizon=1000), stalled).verdict, Verdict.UNSAFE)

    def test_every_edge_matches_independent_interpreter(self):
        for case in (last_slot, closing_loader):
            model, initial = case()
            pending, seen = [initial], set()
            while pending:
                state = pending.pop()
                if state in seen:
                    continue
                seen.add(state)
                reference = transitions(model, state)
                self.assertEqual(set(model.moves(state)), set(reference))
                for action, expected in reference.items():
                    actual = model.outcomes(state, action)
                    self.assertEqual(set(actual), set(expected))
                    for child in actual:
                        check_step(model, state, action, child)
                        pending.append(child)

    def test_reference_does_not_call_production_rules(self):
        model, state = last_slot()
        with patch.object(Model, "moves", side_effect=AssertionError), \
             patch.object(Model, "outcomes", side_effect=AssertionError), \
             patch.object(Model, "complete", side_effect=AssertionError), \
             patch.object(Model, "validate", side_effect=AssertionError):
            self.assertTrue(exhaustive(model, state).safe)

    def test_certificate_rejects_missing_world_outcome(self):
        model, state = last_slot()
        result = solve(model, state)
        ranks = dict(result.ranks)
        child = transitions(model, state)[WAIT][0]
        del ranks[child]
        with self.assertRaises(ValueError):
            verify(model, state, result.policy, ranks)

    def test_certificate_rejects_wrong_action(self):
        model, state = last_slot()
        result = solve(model, state)
        policy = dict(result.policy)
        policy[state] = (0, 0)
        with self.assertRaises(ValueError):
            verify(model, state, policy, result.ranks)

    def test_zero_failures_skips_rework(self):
        model, state = last_slot()
        model = replace(model, retry_limit=0)
        state = replace(state, retries=(0, 0))
        children = model.outcomes(state, WAIT)
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0].steps[1], 3)

    def test_two_failures_and_all_pass_skips(self):
        model = Model((1, 1, 1, 1), ((0, 1, 2, 1, 2, 1, 3),),
                      ((0, 1, 2, 3),), (1,), 1, 2, 2, 0, 1, 20)
        state = model.outcomes(model.initial(), (0, 0))[0]
        children = model.outcomes(state, WAIT)
        self.assertEqual({s.steps for s in children}, {(1,), (5,)})
        self.assertEqual(set(children), set(transitions(model, state)[WAIT]))
        self.assertTrue(exhaustive(model).safe)

    def test_truncated_and_branch_never_claims_safe(self):
        model, state = last_slot()
        for budget in range(10):
            result = solve(model, state, max_outcomes=budget)
            self.assertEqual(result.verdict, Verdict.UNPROVEN)

    def test_cli_repeatable_policy(self):
        model, state = last_slot()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "model.json").write_text(json.dumps(asdict(model)))
            (root / "state.json").write_text(json.dumps(asdict(state)))
            outputs = []
            policies = []
            for name in ("a", "b"):
                command = [sys.executable, "-m", "checker", str(root / "model.json"),
                           "--state", str(root / "state.json"), "--policy", str(root / name)]
                outputs.append(subprocess.check_output(command))
                policies.append((root / name).read_bytes())
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(policies[0], policies[1])
