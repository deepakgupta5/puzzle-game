"""Voxel-by-voxel witness validator, independent of the search ray test."""
from .geometry import AXES


def replay(shape, moves, span=3, singles=False):
    bodies = {k:set(v) for k,v in zip(shape.names,shape.pieces)}
    offsets = {name:[0,0,0] for name in bodies}
    removed = []
    for step, action in enumerate(moves,1):
        group = action["pieces"]
        axis = tuple(action["axis"])
        distance = action["distance"]
        if (not group or len(set(group))!=len(group) or not set(group)<=bodies.keys()
                or len(group)>=len(bodies) or axis not in AXES or (singles and len(group)!=1)):
            raise ValueError(f"invalid move {step}")
        fixed = set().union(*(v for k,v in bodies.items() if k not in group))
        escape = distance=="out"
        if escape:
            if len(group)!=1:
                raise ValueError("only a single piece can exit")
            dim = next(i for i in range(3) if axis[i])
            points = fixed | bodies[group[0]]
            distance = max(p[dim] for p in points)-min(p[dim] for p in points)+1
        if type(distance)!=int or distance<=0:
            raise ValueError("invalid slide length")
        for _ in range(distance):
            for k in group:
                cells = {tuple(p[i]+axis[i] for i in range(3)) for p in bodies[k]}
                if cells & fixed:
                    raise ValueError(f"collision during move {step}")
                bodies[k] = cells
                offsets[k] = [x+y for x,y in zip(offsets[k],axis)]
        if escape:
            removed.append(group[0])
            del bodies[group[0]], offsets[group[0]]
            offsets = {name:[0,0,0] for name in bodies}
        elif offsets:
            origin = next(iter(offsets.values()))
            if any(abs(x-y)>span for off in offsets.values() for x,y in zip(off,origin)):
                raise ValueError("state outside search span")
    return removed
