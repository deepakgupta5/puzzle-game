from dataclasses import dataclass
from enum import Enum
from time import monotonic


class Verdict(str, Enum):
    SAFE = "safe"
    UNSAFE = "unsafe"
    UNPROVEN = "unproven"


@dataclass
class Result:
    verdict: Verdict
    explored: int
    hits: int
    policy: dict


def solve(model, initial=None, max_states=100000, seconds=10):
    """Least reachability fixed point on the explored AND/OR game graph.

    Unknown frontier nodes never justify a safe or unsafe claim.
    """
    initial = initial or model.initial()
    deadline = monotonic() + seconds
    graph, pending, seen = {}, [initial], {initial}
    hits = 0
    while pending and len(graph) < max_states and monotonic() < deadline:
        state = pending.pop()
        edges = {}
        if not model.complete(state) and state.time <= model.horizon:
            for action in model.moves(state):
                children = model.outcomes(state, action)
                edges[action] = children
                for child in children:
                    if child in seen:
                        hits += 1
                    else:
                        seen.add(child)
                        pending.append(child)
        graph[state] = edges
    safe = {s for s in seen if model.complete(s) and s.time <= model.horizon}
    policy = {}
    changed = True
    while changed:
        changed = False
        for state, edges in graph.items():
            if state in safe:
                continue
            for action, children in edges.items():
                if children and all(child in safe for child in children):
                    safe.add(state)
                    policy[state] = action
                    changed = True
                    break
    if initial in safe:
        verdict = Verdict.SAFE
    elif pending:
        verdict = Verdict.UNPROVEN
    else:
        verdict = Verdict.UNSAFE
    return Result(verdict, len(graph), hits, policy)


def brute_force(model, state=None):
    """Uncached exhaustive reference for acyclic bounded models."""
    state = state or model.initial()
    if model.complete(state):
        return state.time <= model.horizon
    if state.time >= model.horizon:
        return False
    for action in model.moves(state):
        if all(brute_force(model, child) for child in model.outcomes(state, action)):
            return True
    return False
