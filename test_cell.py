import json
import unittest
from pathlib import Path
from cell import Cell, replay

EXAMPLES = Path(__file__).parent / "examples"


class CellTests(unittest.TestCase):
    def setUp(self):
        self.layout = json.loads((EXAMPLES / "layout.json").read_text())
        self.cell = Cell(self.layout)

    def test_mixed_run(self):
        moves = json.loads((EXAMPLES / "transfers.json").read_text())
        result = replay(self.layout, moves)
        self.assertEqual((result.time, len(result.history)), (17, 22))
        self.assertEqual([p["location"] for p in result.parts.values()], ["outfeed"] * 3)
        self.assertEqual(result.history, replay(self.layout, moves).history)

    def test_busy_arm(self):
        self.cell.transfer("loader", "A1", "fixture", 2)
        with self.assertRaisesRegex(ValueError, "busy"):
            self.cell.transfer("loader", "B1", "buffer", 1)

    def test_reserved_destination(self):
        self.layout["reach"]["spare"] = self.layout["reach"]["loader"]
        cell = Cell(self.layout)
        cell.transfer("loader", "A1", "fixture", 2)
        with self.assertRaisesRegex(ValueError, "full"):
            cell.transfer("spare", "A2", "fixture", 1)
        self.assertEqual(cell.parts["A2"]["location"], "infeed")
        cell.advance(2)
        with self.assertRaisesRegex(ValueError, "full"):
            cell.transfer("spare", "A2", "fixture", 1)

    def test_outside_reach(self):
        with self.assertRaisesRegex(ValueError, "reach"):
            self.cell.transfer("finisher", "A1", "fixture", 2)

    def test_wrong_route(self):
        with self.assertRaisesRegex(ValueError, "operation"):
            self.cell.transfer("loader", "A1", "buffer", 1)

    def test_monotonic_clock(self):
        self.cell.advance(3)
        with self.assertRaises(ValueError):
            self.cell.advance(2)
