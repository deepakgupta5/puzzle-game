"""Breadth-first shortest path to the first removable individual piece."""
from collections import deque
from .geometry import AXES, ZERO, first_obstruction, groups, moved


def solve(shape, span=3, budget=5000, singles=False):
    if type(span)!=int or span<1 or type(budget)!=int or budget<1:
        raise ValueError("positive span and state budget required")
    initial = (ZERO,)*len(shape.pieces)
    queue = deque([(initial,0)])
    parents = {initial: None}
    explored = 0
    while queue:
        state, depth = queue.popleft()
        if explored == budget:
            return dict(status="unproven", lower_bound=depth+1, explored=explored)
        explored += 1
        bodies = shape.placed(state)
        for group in groups(len(bodies), singles):
            moving = set().union(*(bodies[i] for i in group))
            fixed = set().union(*(p for i,p in enumerate(bodies) if i not in group))
            for axis in AXES:
                hit = first_obstruction(moving,fixed,axis)
                ids = [shape.names[i] for i in group]
                if hit is None and len(group)==1:
                    path = [dict(pieces=ids, axis=axis, distance="out")]
                    cursor = state
                    while parents[cursor] is not None:
                        cursor, action = parents[cursor]
                        path.append(action)
                    return dict(status="solved", moves=path[::-1], distance=depth+1, explored=explored)
                for n in range(1, min(hit or (2*span+1),2*span+1)):
                    child = moved(state,group,axis,n)
                    if any(abs(x)>span for offset in child for x in offset):
                        continue
                    if child not in parents:
                        parents[child] = state, dict(pieces=ids,axis=axis,distance=n)
                        queue.append((child,depth+1))
    return dict(status="locked_within_span", explored=explored)
