"""Small-case breadth-first oracle using unit voxel steps in world coordinates."""
from collections import deque
from itertools import combinations, product


def minimum(shape,span=2,singles=False,limit=20000):
    start = shape.pieces
    anchors = [min(p) for p in start]
    queue = deque([(start,0)])
    seen = {start}
    checked = 0
    while queue:
        if checked >= limit:
            return "unproven",None
        bodies,depth = queue.popleft()
        checked += 1
        for size in range(1,2 if singles else len(bodies)):
            for group in combinations(range(len(bodies)),size):
                fixed = frozenset.union(*(b for i,b in enumerate(bodies) if i not in group))
                for dim,sign in product(range(3),(-1,1)):
                    active = list(bodies)
                    final_fixed = max(sign*p[dim] for p in fixed)
                    for distance in range(1,2*span+2+max(
                            abs(p[dim]-q[dim]) for i in group for p in bodies[i] for q in fixed)):
                        for i in group:
                            active[i] = frozenset(p[:dim]+(p[dim]+sign,)+p[dim+1:] for p in active[i])
                        if any(active[i] & fixed for i in group):
                            break
                        if size==1 and min(sign*p[dim] for p in active[group[0]])>final_fixed:
                            return "solved",depth+1
                        origin = tuple(a-b for a,b in zip(min(active[0]),anchors[0]))
                        canonical = tuple(frozenset(tuple(x-y for x,y in zip(p,origin)) for p in b)
                                          for b in active)
                        inside = all(abs(x-y)<=span for b,anchor in zip(canonical,anchors)
                                     for x,y in zip(min(b),anchor))
                        if inside and canonical not in seen:
                            seen.add(canonical)
                            queue.append((canonical,depth+1))
    return "locked_within_span",None
