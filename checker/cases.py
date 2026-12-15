"""Small cases whose critical decision can be worked through by hand."""
from .model import Model, State


def last_slot():
    # Nodes: input, shared buffer, inspection, outfeed, staging.
    model = Model(
        capacities=(1, 1, 1, 2, 1),
        routes=((0, 1, 2, 1, 2, 3), (4, 2, 1, 2, 3)),
        reach=((0, 1), (1, 2, 3, 4)),
        durations=(1, 1),
        inspection=2, rework=1, retry_limit=1,
        fault_limit=0, repair_delay=2, horizon=30)
    state = State((0, -1), (0, 0), (-1, 1), (0, 1), (1, 1), 0, 0)
    return model, state


def closing_loader():
    # Arm 0 accepts new pickups only before tick 1. Arm 1 is holding
    # part 1 until tick 2. Only arm 0 can reach the infeed.
    model = Model(
        capacities=(1, 1, 1, 2, 1),
        routes=((0, 1, 3), (4, 2, 3)),
        reach=((0, 1), (1, 2, 3, 4)),
        durations=(1, 2),
        inspection=-1, rework=-1, retry_limit=0,
        fault_limit=0, repair_delay=2, horizon=30,
        arm_until=(1, -1))
    state = State((0, -1), (0, 0), (-1, 1), (0, 2), (0, 0), 0, 0)
    return model, state
