"""Bounded AND/OR reachability with collision-safe tuple hashing."""
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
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
    ranks: dict = field(default_factory=dict)
    frontier: int = 0
    reason: str = ""
    outcomes: int = 0
    action_verdicts: dict = field(default_factory=dict)


def solve(model, initial=None, max_states=100000, seconds=10, max_outcomes=1000000):
    """Explore whole actions only and propagate winning states backward.

    Safe needs one fully generated action whose every child is winning.
    Unsafe requires exhaustion of the complete reachable graph. A truncated
    graph can establish safe but cannot establish unsafe.
    """
    if type(max_states) is not int or max_states < 0:
        raise ValueError("max_states must be a nonnegative integer")
    if type(max_outcomes) is not int or max_outcomes < 0:
        raise ValueError("max_outcomes must be a nonnegative integer")
    if type(seconds) not in (int, float) or not isfinite(seconds) or seconds < 0:
        raise ValueError("seconds must be finite and nonnegative")
    initial = initial or model.initial()
    model.validate(initial)
    if model.complete(initial):
        verdict = Verdict.SAFE if initial.time <= model.horizon else Verdict.UNSAFE
        return Result(verdict, 0, 0, {}, {initial: 0} if verdict == Verdict.SAFE else {},
                      reason="terminal")
    deadline = monotonic() + seconds
    graph, pending, seen = {}, [initial], {initial}
    hits = outcomes = 0
    stop = ""
    while pending:
        if monotonic() >= deadline:
            stop = "time budget"
            break
        if len(graph) >= max_states:
            stop = "state budget"
            break
        state = pending.pop()
        edges = {}
        if state.time < model.horizon and not model.complete(state):
            for action in model.moves(state):
                children = set()
                for child in model.iter_outcomes(state, action):
                    if outcomes >= max_outcomes or monotonic() >= deadline:
                        stop = "outcome budget" if outcomes >= max_outcomes else "time budget"
                        break
                    outcomes += 1
                    children.add(child)
                if stop:
                    break
                edges[action] = tuple(sorted(children, key=state_key))
                for child in edges[action]:
                    if child in seen:
                        hits += 1
                    else:
                        seen.add(child)
                        pending.append(child)
        graph[state] = edges
        if stop:
            break
    # Reversed edges allow each AND action to become winning exactly once.
    parents = defaultdict(list)
    unresolved = {}
    for state, edges in graph.items():
        if monotonic() >= deadline:
            return Result(Verdict.UNPROVEN, len(graph), hits, {}, frontier=len(pending),
                          reason="time budget", outcomes=outcomes)
        for action, children in edges.items():
            key = (state, action)
            unresolved[key] = len(children)
            for child in children:
                parents[child].append(key)
    ranks = {s: 0 for s in seen if model.complete(s) and s.time <= model.horizon}
    winning = deque(sorted(ranks, key=state_key))
    policy = {}
    while winning:
        if monotonic() >= deadline:
            return Result(Verdict.UNPROVEN, len(graph), hits, {}, frontier=len(pending),
                          reason="time budget", outcomes=outcomes)
        child = winning.popleft()
        for state, action in parents[child]:
            key = (state, action)
            unresolved[key] -= 1
            if not unresolved[key] and state not in ranks:
                ranks[state] = 1 + max(ranks[s] for s in graph[state][action])
                policy[state] = action
                winning.append(state)
    if initial in ranks:
        verdict = Verdict.SAFE
    elif stop or pending:
        verdict = Verdict.UNPROVEN
    else:
        verdict = Verdict.UNSAFE
    action_verdicts = {}
    for action in model.moves(initial):
        children = graph.get(initial, {}).get(action)
        if children and all(child in ranks for child in children):
            action_verdicts[action] = Verdict.SAFE
        elif not stop and not pending:
            action_verdicts[action] = Verdict.UNSAFE
        else:
            action_verdicts[action] = Verdict.UNPROVEN
    return Result(verdict, len(graph), hits, policy, ranks, len(pending),
                  stop or "reachable graph exhausted", outcomes, action_verdicts)


def state_key(state):
    return (state.time, state.locations, state.steps, state.carrying,
            state.remaining, state.retries, state.faults)


def brute_force(model, state=None):
    # Compatibility entry point now uses a separately implemented transition model.
    from .reference import exhaustive
    return exhaustive(model, state).safe
