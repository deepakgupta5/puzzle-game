"""Independent checks of custody, reservations and event transitions."""


def check_state(model, state):
    parts = len(model.routes)
    vectors = (state.locations, state.steps, state.retries, state.carrying, state.remaining)
    if any(type(v) is not tuple or any(type(n) is not int for n in v) for v in vectors):
        raise ValueError("state vectors must contain integers")
    if type(state.time) is not int or type(state.faults) is not int:
        raise ValueError("clock and fault count must be integers")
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
    for arm, held in enumerate(state.carrying):
        if state.remaining[arm] > model.durations[arm] + model.repair_delay:
            raise ValueError("arm timer exceeds fault bound")
        if held >= 0:
            route = model.routes[held]
            step = state.steps[held]
            if route[step] not in model.reach[arm] or route[step + 1] not in model.reach[arm]:
                raise ValueError("held part outside arm reach")
    if any(used[n] > capacity for n, capacity in enumerate(model.capacities)):
        raise ValueError("capacity exceeded")


def check_step(model, before, action, after):
    check_state(model, before)
    check_state(model, after)
    if (type(action) is not tuple or len(action) != 2
            or any(type(n) is not int for n in action)):
        raise ValueError("invalid action")
    if before.time >= model.horizon:
        raise ValueError("action beyond completion horizon")
    if all(step == len(route) - 1 for step, route in zip(before.steps, model.routes)):
        raise ValueError("action after completion")
    arm, part = action
    if action != (-1, -1) and not (0 <= arm < len(model.reach) and 0 <= part < len(model.routes)):
        raise ValueError("invalid action")
    if arm >= 0:
        cutoff = model.arm_until[arm]
        if cutoff >= 0 and before.time >= cutoff:
            raise ValueError("pickup after arm cutoff")
        if before.carrying[arm] != -1 or before.locations[part] < 0:
            raise ValueError("pickup unavailable")
        route = model.routes[part]
        source = before.locations[part]
        if before.steps[part] + 1 >= len(route):
            raise ValueError("completed part cannot be picked up")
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
        passed = next_step
        while passed + 1 < len(route) and route[passed] == model.inspection and route[passed + 1] == model.rework:
            passed = route.index(model.inspection, passed + 1)
        allowed = {(passed, before.retries[p])}
        if passed != next_step and before.retries[p] > 0:
            allowed.add((next_step, before.retries[p] - 1))
        if (after.steps[p], after.retries[p]) not in allowed:
            raise ValueError("invalid inspection outcome")
        if after.locations[p] != route[next_step]:
            raise ValueError("incorrect destination")
