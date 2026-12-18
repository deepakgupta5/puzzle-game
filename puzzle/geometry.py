"""Face-connected voxel pieces moving by integer translations."""
from dataclasses import dataclass
from itertools import combinations, product

AXES = ((1,0,0), (-1,0,0), (0,1,0), (0,-1,0), (0,0,1), (0,0,-1))
ZERO = (0,0,0)


def shift(point, direction, distance=1):
    return tuple(a + distance*b for a,b in zip(point, direction))


def connected(cells):
    if not cells:
        return False
    visited = set()
    pending = [next(iter(cells))]
    while pending:
        p = pending.pop()
        if p in visited:
            continue
        visited.add(p)
        pending.extend(q for d in AXES if (q := shift(p,d)) in cells and q not in visited)
    return len(visited) == len(cells)


@dataclass(frozen=True)
class Shape:
    names: tuple
    pieces: tuple

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict) or not 2 <= len(data) <= 8:
            raise ValueError("expected two to eight named pieces")
        pieces, occupied = [], set()
        for name, points in data.items():
            if not name or not isinstance(points, list):
                raise ValueError("expected a named list of voxels")
            if any(not isinstance(p,(tuple,list)) or len(p)!=3 or any(type(x)!=int for x in p) for p in points):
                raise ValueError("expected integer coordinates")
            cells = frozenset(map(tuple, points))
            if len(cells)!=len(points) or occupied & cells or not connected(cells):
                raise ValueError("overlap, duplicate voxel or disconnected piece")
            occupied.update(cells)
            pieces.append(cells)
        return cls(tuple(data), tuple(pieces))

    def data(self):
        return {name: sorted(piece) for name,piece in zip(self.names,self.pieces)}

    def placed(self, state):
        return [frozenset(shift(p,offset) for p in piece) for piece,offset in zip(self.pieces,state)]


def groups(count, singles):
    for size in range(1, 2 if singles else count):
        yield from combinations(range(count), size)


def first_obstruction(moving, fixed, axis):
    """Nearest positive collision distance on a ray, or None for open space."""
    dim = next(i for i,v in enumerate(axis) if v)
    sign = axis[dim]
    columns = {}
    for p in fixed:
        key = p[:dim]+p[dim+1:]
        columns.setdefault(key, []).append(p[dim]*sign)
    closest = None
    for p in moving:
        for q in columns.get(p[:dim]+p[dim+1:], ()):
            gap = q-p[dim]*sign
            if gap>0 and (closest is None or gap<closest):
                closest = gap
    return closest


def moved(state, group, axis, distance):
    offsets = [shift(o,axis,distance) if i in group else o for i,o in enumerate(state)]
    return tuple(shift(o,offsets[0],-1) for o in offsets)
