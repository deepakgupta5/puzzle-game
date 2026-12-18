"""Construct a full disassembly witness by solving successive subassemblies."""
from .geometry import Shape, ZERO
from .search import solve
from .replay import replay


def dismantle(shape,span=3,budget=5000,singles=False):
    current = shape
    sequence = []
    while len(current.names)>1:
        result = solve(current,span,budget,singles)
        if result["status"]!="solved":
            return dict(status="incomplete", moves=sequence, remaining=current.names,
                        stopping_reason=result["status"])
        replay(current,result["moves"],span,singles)
        pieces = current.data()
        for move in result["moves"]:
            if move["distance"]=="out":
                del pieces[move["pieces"][0]]
            else:
                for name in move["pieces"]:
                    pieces[name] = [tuple(x+d*move["distance"] for x,d in zip(p,move["axis"]))
                                    for p in pieces[name]]
        sequence.extend(result["moves"])
        if len(pieces)==1:
            break
        current = Shape.parse(pieces)
    return dict(status="disassembled",moves=sequence)
