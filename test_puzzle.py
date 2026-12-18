import itertools
import random
import unittest
from puzzle.design import design, mutate, partition
from puzzle.disassemble import dismantle
from puzzle.geometry import AXES, ZERO, Shape, first_obstruction
from puzzle.replay import replay
from puzzle.search import solve


class Tests(unittest.TestCase):
    def test_rejects_disconnected_or_overlapping_pieces(self):
        for b in ([[0,0,0]], [[1,0,0],[3,0,0]], [], [[1,1,True]]):
            with self.assertRaises(ValueError):
                Shape.parse({"A":[[0,0,0]],"B":b})

    def test_ray_matches_incremental_voxel_translation(self):
        for seed in range(60):
            shape = partition(3,4,random.Random(seed))
            for size in (1,2,3):
                for group in itertools.combinations(range(4),size):
                    moving = set().union(*(shape.pieces[i] for i in group))
                    fixed = set().union(*(p for i,p in enumerate(shape.pieces) if i not in group))
                    for axis in AXES:
                        hits = [n for n in (1,2,3) if any(tuple(x+y*n for x,y in zip(p,axis))
                                                           in fixed for p in moving)]
                        self.assertEqual(first_obstruction(moving,fixed,axis),min(hits,default=None))

    def test_replay_detects_collision_between_endpoints(self):
        shape = Shape.parse({"A":[[0,0,0]],"B":[[2,0,0]]})
        with self.assertRaisesRegex(ValueError,"collision"):
            replay(shape,[dict(pieces=["A"],axis=(1,0,0),distance=3)])

    def test_all_solved_paths_replay(self):
        for seed in range(25):
            shape = partition(3,4,random.Random(seed))
            for single in (False,True):
                result = solve(shape,2,50,single)
                if result["status"]=="solved":
                    self.assertEqual(len(replay(shape,result["moves"],2,single)),1)
                full = dismantle(shape,2,50,single)
                if full["status"]=="disassembled":
                    self.assertEqual(len(replay(shape,full["moves"],2,single)),3)

    def test_mutation_preserves_solid_cube_and_connectivity(self):
        rng = random.Random(17)
        shape = partition(4,6,rng)
        for _ in range(20):
            shape = mutate(shape,rng)
            self.assertEqual(set.union(*(set(p) for p in shape.pieces)),
                             set(itertools.product(range(4),repeat=3)))
            self.assertEqual(Shape.parse(shape.data()),shape)

    def test_seed_repeatability(self):
        self.assertEqual(design(3,4,22,4,2,50),design(3,4,22,4,2,50))

    def test_proposal_scale(self):
        shape = partition(4,6,random.Random(10))
        self.assertEqual(len(shape.pieces),6)
        self.assertEqual(sum(map(len,shape.pieces)),64)

    def test_group_unlock_and_reference_search(self):
        import json
        from pathlib import Path
        from puzzle.reference import minimum
        shape = Shape.parse(json.loads((Path(__file__).parent/'examples/interlock.json').read_text()))
        for single,expected in ((False,("solved",2)),(True,("locked_within_span",None))):
            result = solve(shape,2,100,single)
            self.assertEqual((result['status'],result.get('distance')),expected)
            self.assertEqual(minimum(shape,2,single),expected)
        self.assertEqual(solve(shape,2,1)['status'],'unproven')
        full = dismantle(shape,2)
        self.assertEqual(len(replay(shape,full['moves'],2)),3)
