"""Finite, observable manufacturing game with integer event times.

An action starts one transfer or advances to the next arrival. World branches
are observed before the next controller choice. Arm faults happen immediately
after pickup, retain the part and reservation, and add a bounded repair delay.
"""
from dataclasses import dataclass, replace

WAIT = (-1, -1)


@dataclass(frozen=True)
class State:
    locations: tuple
    steps: tuple
    carrying: tuple
    remaining: tuple
    retries: tuple
    faults: int
    time: int


def integers(values, lower):
    return all(type(value) is int and value >= lower for value in values)


@dataclass(frozen=True)
class Model:
    capacities: tuple
    routes: tuple
    reach: tuple
    durations: tuple
    inspection: int
    rework: int
    retry_limit: int
    fault_limit: int
    repair_delay: int
    horizon: int
    arm_until: tuple = ()

    def __post_init__(self):
        for name in ("capacities", "durations", "arm_until"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        for name in ("routes", "reach"):
            object.__setattr__(self, name, tuple(tuple(row) for row in getattr(self, name)))
        if not self.arm_until:
            object.__setattr__(self, "arm_until", (-1,) * len(self.reach))
        if not self.capacities or not integers(self.capacities, 1):
            raise ValueError("capacities must be positive integers")
        if not integers((self.retry_limit, self.fault_limit, self.horizon), 0):
            raise ValueError("retry, fault and horizon bounds must be nonnegative integers")
        if not integers((self.repair_delay,), 1):
            raise ValueError("repair delay must be a positive integer")
        if len(self.durations) != len(self.reach) or not integers(self.durations, 1):
            raise ValueError("each arm requires a positive integer duration")
        if len(self.arm_until) != len(self.reach) or not integers(self.arm_until, -1):
            raise ValueError("each arm requires an integer pickup cutoff or -1")
        if not integers((self.inspection, self.rework), -1):
            raise ValueError("invalid inspection or rework node")
        if (self.inspection == -1) != (self.rework == -1):
            raise ValueError("inspection and rework must both be disabled or configured")
        if self.inspection >= len(self.capacities) or self.rework >= len(self.capacities):
            raise ValueError("unknown inspection or rework node")
        if self.inspection >= 0 and self.inspection == self.rework:
            raise ValueError("inspection and rework nodes must differ")
        for route in self.routes:
            self._nodes(route)
            if not route:
                raise ValueError("empty product route")
            if any(a == b for a, b in zip(route, route[1:])):
                raise ValueError("consecutive route nodes must differ")
            for index in range(len(route) - 1):
                if route[index:index + 2] == (self.inspection, self.rework):
                    if self.inspection not in route[index + 2:]:
                        raise ValueError("rework must return to inspection")
        for nodes in self.reach:
            self._nodes(nodes)

    def _nodes(self, nodes):
        if not integers(nodes, 0) or any(n >= len(self.capacities) for n in nodes):
            raise ValueError("unknown node")

    def initial(self):
        state = State(tuple(route[0] for route in self.routes),
                      (0,) * len(self.routes), (-1,) * len(self.reach),
                      (0,) * len(self.reach), (self.retry_limit,) * len(self.routes),
                      self.fault_limit, 0)
        self.validate(state)
        return state

    def validate(self, state):
        if not isinstance(state, State):
            raise ValueError("expected State")
        part_vectors = (state.locations, state.steps, state.retries)
        arm_vectors = (state.carrying, state.remaining)
        if any(type(v) is not tuple or len(v) != len(self.routes) for v in part_vectors):
            raise ValueError("wrong part vector")
        if any(type(v) is not tuple or len(v) != len(self.reach) for v in arm_vectors):
            raise ValueError("wrong arm vector")
        if not integers((state.time, state.faults), 0) or state.faults > self.fault_limit:
            raise ValueError("invalid time or fault budget")
        if not integers(state.locations, -1) or not integers(state.steps, 0):
            raise ValueError("invalid location or route step")
        if not integers(state.retries, 0) or any(r > self.retry_limit for r in state.retries):
            raise ValueError("invalid retry budget")
        if not integers(state.carrying, -1) or not integers(state.remaining, 0):
            raise ValueError("invalid arm state")
        held = [p for p in state.carrying if p >= 0]
        if len(set(held)) != len(held) or any(p >= len(self.routes) for p in held):
            raise ValueError("invalid part custody")
        for arm, p in enumerate(state.carrying):
            if (p == -1) != (state.remaining[arm] == 0):
                raise ValueError("arm timer inconsistent with custody")
            if state.remaining[arm] > self.durations[arm] + self.repair_delay:
                raise ValueError("arm timer exceeds bounded repair")
        for p, route in enumerate(self.routes):
            step = state.steps[p]
            if step >= len(route):
                raise ValueError("route step out of range")
            if state.locations[p] == -1:
                if p not in held or step + 1 >= len(route):
                    raise ValueError("part transit inconsistent with route")
                arm = state.carrying.index(p)
                if not {route[step], route[step + 1]} <= set(self.reach[arm]):
                    raise ValueError("held part outside arm reach")
            elif p in held or state.locations[p] != route[step]:
                raise ValueError("location inconsistent with custody or route")
        if any(n > cap for n, cap in zip(self.occupancy(state), self.capacities)):
            raise ValueError("capacity or reservation exceeded")

    def occupancy(self, state):
        counts = [0] * len(self.capacities)
        for location in state.locations:
            if location >= 0:
                counts[location] += 1
        for p in state.carrying:
            if p >= 0:
                counts[self.routes[p][state.steps[p] + 1]] += 1
        return counts

    def complete(self, state):
        return all(step == len(route) - 1 for step, route in zip(state.steps, self.routes))

    def moves(self, state):
        if state.time >= self.horizon or self.complete(state):
            return ()
        occupied = self.occupancy(state)
        moves = []
        for arm, nodes in enumerate(self.reach):
            cutoff = self.arm_until[arm]
            if state.carrying[arm] >= 0 or (cutoff >= 0 and state.time >= cutoff):
                continue
            for p, route in enumerate(self.routes):
                step = state.steps[p]
                if state.locations[p] < 0 or step + 1 == len(route):
                    continue
                source, target = route[step:step + 2]
                if source in nodes and target in nodes and occupied[target] < self.capacities[target]:
                    moves.append((arm, p))
        if any(p >= 0 for p in state.carrying):
            moves.append(WAIT)
        return tuple(moves)

    def outcomes(self, state, move):
        return tuple(self.iter_outcomes(state, move))

    def iter_outcomes(self, state, move):
        if move not in self.moves(state):
            raise ValueError("illegal move")
        arm, part = move
        if arm >= 0:
            locations, carrying, remaining = map(list, (state.locations, state.carrying, state.remaining))
            locations[part] = -1
            carrying[arm] = part
            remaining[arm] = self.durations[arm]
            normal = replace(state, locations=tuple(locations), carrying=tuple(carrying),
                             remaining=tuple(remaining))
            yield normal
            if state.faults:
                remaining[arm] += self.repair_delay
                yield replace(normal, remaining=tuple(remaining), faults=state.faults - 1)
            return
        delay = min(t for t in state.remaining if t > 0)
        remaining = tuple(max(0, t - delay) for t in state.remaining)
        current = replace(state, remaining=remaining, time=state.time + delay)
        arrivals = [(arm, p) for arm, p in enumerate(state.carrying) if p >= 0 and not remaining[arm]]
        yield from self._arrivals(current, arrivals, 0)

    def _arrivals(self, current, arrivals, position):
        if position == len(arrivals):
            yield current
            return
        arm, p = arrivals[position]
        locations, carrying, steps = map(list, (current.locations, current.carrying, current.steps))
        steps[p] += 1
        route = self.routes[p]
        locations[p] = route[steps[p]]
        carrying[arm] = -1
        arrived = replace(current, locations=tuple(locations), steps=tuple(steps),
                          carrying=tuple(carrying))
        pass_step = steps[p]
        while route[pass_step:pass_step + 2] == (self.inspection, self.rework):
            pass_step = route.index(self.inspection, pass_step + 1)
        if pass_step != steps[p]:
            if current.retries[p]:
                retries = list(current.retries)
                retries[p] -= 1
                failed = replace(arrived, retries=tuple(retries))
                yield from self._arrivals(failed, arrivals, position + 1)
            steps[p] = pass_step
            arrived = replace(arrived, steps=tuple(steps))
        yield from self._arrivals(arrived, arrivals, position + 1)
