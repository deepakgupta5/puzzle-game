"""Independent checks of custody, reservations and event transitions."""


def check_state(model, state):
    parts = len(model.routes)
    arms = len(model.reach)
    if not (len(state.locations) == len(state.steps) == len(state.retries) == parts):
        raise ValueError("wrong part vector length")
    if not (len(state.carrying) == len(state.remaining) == arms):
        raise ValueError("wrong arm vector length")
    if state.time < 0 or not 0 <= state.faults <= model.fault_limit:
        raise ValueError("invalid clock or fault count")
    used = [0] * len(model.capacities)
    for p in range(parts):
        route = model.routes[p]
        step = state.steps[p]
        if not 0 <= step < len(route):
            raise ValueError("invalid route step")
        holders = [a for a, held in enumerate(state.carrying) if held == p]
        if state.locations[p] == -1:
            if len(holders) != 1 or step + 1 >= len(route):
                raise ValueError("invalid transit custody")
            used[route[step + 1]] += 1
        elif holders or state.locations[p] != route[step]:
            raise ValueError("location inconsistent with route")
        else:
            used[state.locations[p]] += 1
        if not 0 <= state.retries[p] <= model.retry_limit:
            raise ValueError("invalid retry budget")
    for held, time_left in zip(state.carrying, state.remaining):
        if not -1 <= held < parts or (held == -1) != (time_left == 0) or time_left < 0:
            raise ValueError("invalid arm")
    if any(used[n] > capacity for n, capacity in enumerate(model.capacities)):
        raise ValueError("capacity exceeded")


def check_step(model, before, action, after):
    check_state(model, before)
    check_state(model, after)
    arm, part = action
    if arm >= 0:
        if before.carrying[arm] != -1 or before.locations[part] < 0:
            raise ValueError("pickup unavailable")
        route = model.routes[part]
        source = before.locations[part]
        target = route[before.steps[part] + 1]
        if source not in model.reach[arm] or target not in model.reach[arm]:
            raise ValueError("unreachable handoff")
        locations = list(before.locations)
        carrying = list(before.carrying)
        remaining = list(before.remaining)
        locations[part] = -1
        carrying[arm] = part
        fault = before.faults - after.faults
        if fault not in (0, 1) or fault > before.faults:
            raise ValueError("fault budget changed")
        remaining[arm] = model.durations[arm] + fault * model.repair_delay
        if (after.locations, after.carrying, after.remaining, after.time,
            after.steps, after.retries) != (
                tuple(locations), tuple(carrying), tuple(remaining), before.time,
                before.steps, before.retries):
            raise ValueError("invalid pickup transition")
        return
    active = [r for r in before.remaining if r]
    if not active:
        raise ValueError("wait without pending event")
    elapsed = min(active)
    if after.time != before.time + elapsed or after.faults != before.faults:
        raise ValueError("invalid event time")
    for a in range(len(before.carrying)):
        part = before.carrying[a]
        expected = max(0, before.remaining[a] - elapsed)
        if after.remaining[a] != expected:
            raise ValueError("invalid remaining duration")
        if part < 0 or expected:
            if after.carrying[a] != part:
                raise ValueError("premature release")
            continue
        if after.carrying[a] != -1:
            raise ValueError("completed transfer retains grip")
    arrivals = {p for a, p in enumerate(before.carrying)
                if p >= 0 and before.remaining[a] == elapsed}
    for p, route in enumerate(model.routes):
        if p not in arrivals:
            if (after.locations[p], after.steps[p], after.retries[p]) != (
                    before.locations[p], before.steps[p], before.retries[p]):
                raise ValueError("unrelated part changed")
            continue
        next_step = before.steps[p] + 1
        allowed = {(next_step, before.retries[p])}
        if (route[next_step] == model.inspection and before.retries[p]
                and next_step + 1 < len(route) and route[next_step + 1] == model.rework):
            repeated = route.index(model.inspection, next_step + 1)
            allowed = {(next_step, before.retries[p] - 1), (repeated, before.retries[p])}
        if (after.steps[p], after.retries[p]) not in allowed:
            raise ValueError("invalid inspection outcome")
        if after.locations[p] != route[next_step]:
            raise ValueError("incorrect destination")
