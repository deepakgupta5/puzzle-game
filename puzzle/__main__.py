import argparse
import json
from pathlib import Path
from .geometry import Shape
from .search import solve
from .replay import replay
from .design import design
from .disassemble import dismantle


def main():
    parser = argparse.ArgumentParser(description="Design and solve voxel disassembly puzzles")
    sub = parser.add_subparsers(dest="command",required=True)
    for name in ("solve","replay","design","disassemble"):
        p = sub.add_parser(name)
        p.add_argument("--span",type=int,default=3)
        if name!="replay":
            p.add_argument("--budget",type=int,default=5000)
        if name!="design":
            p.add_argument("shape",type=Path)
            p.add_argument("--singles",action="store_true")
        if name=="replay":
            p.add_argument("solution",type=Path)
        if name=="design":
            for opt,default in (("side",3),("pieces",4),("seed",1),("trials",10)):
                p.add_argument("--"+opt,type=int,default=default)
    a = parser.parse_args()
    try:
        if a.command=="design":
            result = design(a.side,a.pieces,a.seed,a.trials,a.span,a.budget)
        else:
            shape = Shape.parse(json.loads(a.shape.read_text()))
            if a.command=="disassemble":
                result = dismantle(shape,a.span,a.budget,a.singles)
            elif a.command=="solve":
                result = solve(shape,a.span,a.budget,a.singles)
            else:
                moves = json.loads(a.solution.read_text())["moves"]
                result = dict(removed=replay(shape,moves,a.span,a.singles))
        print(json.dumps(result,sort_keys=True))
    except (ValueError,OSError,KeyError,TypeError) as error:
        parser.exit(1,str(error)+"\n")


if __name__=="__main__":
    main()
