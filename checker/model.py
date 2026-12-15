from dataclasses import dataclass, replace


@dataclass(frozen=True)
class State:
    locations: tuple
    steps: tuple
    carrying: tuple
    remaining: tuple
    retries: tuple
    faults: int
    time: int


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

    def initial(self):
        state = State(tuple(route[0] for route in self.routes),
                      (0,) * len(self.routes), (-1,) * len(self.reach),
                      (0,) * len(self.reach), (self.retry_limit,) * len(self.routes),
                      self.fault_limit, 0)
        self.validate(state)
        return state

    def validate(self, state):
        if len(state.locations) != len(self.routes):
            raise ValueError("part count mismatch")
        if len(set(p for p in state.carrying if p >= 0)) != sum(p >= 0 for p in state.carrying):
            raise ValueError("part carried twice")
        for p, location in enumerate(state.locations):
            if (location == -1) != (p in state.carrying):
                raise ValueError("part custody mismatch")
        occupancy = [0] * len(self.capacities)
        for p, location in enumerate(state.locations):
            if location >= 0:
                occupancy[location] += 1
        for p in state.carrying:
            if p >= 0:
                occupancy[self.routes[p][state.steps[p] + 1]] += 1
        if any(n > cap for n, cap in zip(occupancy, self.capacities)):
            raise ValueError("capacity or reservation exceeded")

    def complete(self, state):
        return all(step == len(route) - 1 for step, route in zip(state.steps, self.routes))

    def moves(self, state):
        if state.time >= self.horizon or self.complete(state):
            return ()
        occupancy = [0] * len(self.capacities)
        for loc in state.locations:
            if loc >= 0:
                occupancy[loc] += 1
        for p in state.carrying:
            if p >= 0:
                occupancy[self.routes[p][state.steps[p] + 1]] += 1
        moves = []
        for arm, nodes in enumerate(self.reach):
            if state.carrying[arm] >= 0:
                continue
            for p, route in enumerate(self.routes):
                step = state.steps[p]
                if state.locations[p] < 0 or step + 1 == len(route):
                    continue
                source, target = route[step:step + 2]
                if source in nodes and target in nodes and occupancy[target] < self.capacities[target]:
                    moves.append((arm, p))
        if any(p >= 0 for p in state.carrying):
            moves.append((-1, -1))
        return tuple(moves)

    def outcomes(self, state, move):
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
            outcomes = [normal]
            if state.faults:
                remaining[arm] += self.repair_delay
                outcomes.append(replace(normal, remaining=tuple(remaining), faults=state.faults - 1))
            return tuple(outcomes)
        delay = min(t for t in state.remaining if t > 0)
        remaining = tuple(max(0, t - delay) for t in state.remaining)
        states = [replace(state, remaining=remaining, time=state.time + delay)]
        # Simultaneous arrivals are expanded into every inspection outcome.
        for arm, p in enumerate(state.carrying):
            if p < 0 or remaining[arm]:
                continue
            expanded = []
            for current in states:
                locations, carrying, steps = map(list, (current.locations, current.carrying, current.steps))
                steps[p] += 1
                locations[p] = self.routes[p][steps[p]]
                carrying[arm] = -1
                arrived = replace(current, locations=tuple(locations), steps=tuple(steps),
                                  carrying=tuple(carrying))
                expanded.append(arrived)
                if locations[p] == self.inspection and current.retries[p]:
                    retries = list(current.retries)
                    retries[p] -= 1
                    # Route must explicitly contain a rework loop after inspection.
                    route = self.routes[p]
                    if steps[p] + 1 < len(route) and route[steps[p] + 1] == self.rework:
                        pass
                    else:
                        continue
                    expanded.pop()
                    expanded.append(replace(arrived, retries=tuple(retries)))
                    # Passing skips the explicitly listed rework loop.
                    next_inspection = route.index(self.inspection, steps[p] + 1)
                    passed_steps = list(steps)
                    passed_steps[p] = next_inspection
                    expanded.append(replace(arrived, steps=tuple(passed_steps)))
            states = expanded
        for result in states:
            self.validate(result)
        return tuple(states)
