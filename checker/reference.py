"""Slow independent interpreter and exhaustive OR/AND evaluator.

This module deliberately does not call Model.moves, Model.outcomes,
Model.complete, Model.validate, Model.occupancy or the production solver.
"""
from dataclasses import dataclass
from itertools import product
from .model import State


class ReferenceLimit(RuntimeError):
    pass


@dataclass
class ExhaustiveResult:
    safe: bool
    calls: int


def initial_state(model):
    return State(tuple(r[0] for r in model.routes), (0,) * len(model.routes),
                 (-1,) * len(model.reach), (0,) * len(model.reach),
                 (model.retry_limit,) * len(model.routes), model.fault_limit, 0)


def finished(model, state):
    return all(state.steps[p] == len(route) - 1 and state.locations[p] == route[-1]
               for p, route in enumerate(model.routes))


def transitions(model, state):
    if finished(model, state) or state.time >= model.horizon:
        return {}
    occupied = {}
    for p, location in enumerate(state.locations):
        destination = location
        if location == -1:
            destination = model.routes[p][state.steps[p] + 1]
        occupied[destination] = occupied.get(destination, 0) + 1
    choices = {}
    for arm in range(len(model.reach)):
        if state.carrying[arm] != -1:
            continue
        end = model.arm_until[arm]
        if end != -1 and state.time >= end:
            continue
        for p, route in enumerate(model.routes):
            index = state.steps[p]
            if state.locations[p] < 0 or index == len(route) - 1:
                continue
            destination = route[index + 1]
            if state.locations[p] not in model.reach[arm] or destination not in model.reach[arm]:
                continue
            if occupied.get(destination, 0) == model.capacities[destination]:
                continue
            branches = []
            for failure in range(2 if state.faults > 0 else 1):
                where = list(state.locations)
                holds = list(state.carrying)
                timers = list(state.remaining)
                where[p] = -1
                holds[arm] = p
                timers[arm] = model.durations[arm] + failure * model.repair_delay
                branches.append(State(tuple(where), state.steps, tuple(holds), tuple(timers),
                                      state.retries, state.faults - failure, state.time))
            choices[(arm, p)] = tuple(branches)
    if all(p == -1 for p in state.carrying):
        return choices
    elapsed = min(state.remaining[a] for a, p in enumerate(state.carrying) if p != -1)
    timers = tuple(max(t - elapsed, 0) for t in state.remaining)
    holds = list(state.carrying)
    per_part = []
    for p, route in enumerate(model.routes):
        arriving = any(held == p and state.remaining[a] == elapsed
                       for a, held in enumerate(state.carrying))
        if not arriving:
            per_part.append(((state.locations[p], state.steps[p], state.retries[p]),))
            continue
        holds[state.carrying.index(p)] = -1
        next_index = state.steps[p] + 1
        pass_index = next_index
        while pass_index + 1 < len(route):
            if route[pass_index] != model.inspection or route[pass_index + 1] != model.rework:
                break
            pass_index += 2
            while route[pass_index] != model.inspection:
                pass_index += 1
        alternatives = [(route[next_index], pass_index, state.retries[p])]
        if pass_index != next_index and state.retries[p] > 0:
            alternatives.append((route[next_index], next_index, state.retries[p] - 1))
        per_part.append(tuple(alternatives))
    branches = []
    for combination in product(*per_part):
        where, steps, retries = zip(*combination)
        branches.append(State(tuple(where), tuple(steps), tuple(holds), timers, tuple(retries),
                              state.faults, state.time + elapsed))
    choices[(-1, -1)] = tuple(branches)
    return choices


def exhaustive(model, initial=None, max_calls=1000000):
    if initial is None:
        initial = initial_state(model)
    calls = 0

    def visit(state):
        nonlocal calls
        calls += 1
        if calls > max_calls:
            raise ReferenceLimit("exhaustive reference call budget reached")
        if finished(model, state):
            return state.time <= model.horizon
        for children in transitions(model, state).values():
            if all(visit(child) for child in children):
                return True
        return False

    return ExhaustiveResult(visit(initial), calls)
