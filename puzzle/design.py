"""Seeded cube partitioning and connected boundary mutations."""
from random import Random
from .geometry import AXES, connected, shift, Shape
from .search import solve


def partition(side, count, rng):
    if not 2<=count<=8 or not 2<=side<=8 or count>side**3:
        raise ValueError("unsupported cube or piece count")
    cube = {(x,y,z) for x in range(side) for y in range(side) for z in range(side)}
    pieces = [{p} for p in rng.sample(sorted(cube),count)]
    free = cube-set.union(*pieces)
    while free:
        choices = [(i,q) for i,part in enumerate(pieces) for p in sorted(part)
                   for d in AXES if (q:=shift(p,d)) in free]
        i,q = rng.choice(choices)
        pieces[i].add(q)
        free.remove(q)
    return Shape.parse({chr(65+i):sorted(part) for i,part in enumerate(pieces)})


def mutate(shape, rng):
    pieces = [set(p) for p in shape.pieces]
    owners = {p:i for i,part in enumerate(pieces) for p in part}
    choices = [(i,j,p) for p,i in sorted(owners.items()) for d in AXES
               if (j:=owners.get(shift(p,d))) is not None and j!=i]
    rng.shuffle(choices)
    for i,j,p in choices:
        if connected(pieces[i]-{p}):
            pieces[i].remove(p)
            pieces[j].add(p)
            return Shape.parse(dict(zip(shape.names,map(sorted,pieces))))
    return shape


def design(side,count,seed,trials,span,budget):
    if trials<1:
        raise ValueError("positive trial count required")
    rng = Random(seed)
    current = partition(side,count,rng)
    best = None
    tally = {}
    for _ in range(trials):
        result = solve(current,span,budget)
        status = result["status"]
        tally[status] = tally.get(status,0)+1
        if status=="solved" and (best is None or result["distance"]>best[1]["distance"]):
            best = current,result
        current = mutate(current,rng)
    return dict(counts=tally, puzzle=best[0].data() if best else None,
                solution=best[1] if best else None)
