"""Independent validation of a complete winning policy.

Every policy state must have all world outcomes in the certificate. Ranks
strictly decrease on every edge, proving termination instead of trusting a
cycle that happens to keep every part inside capacity.
"""
from .reference import transitions, finished
from .replay import check_state, check_step


def verify(model, initial, policy, ranks):
    check_state(model, initial)
    pending = [initial]
    seen = set()
    edges = 0
    while pending:
        state = pending.pop()
        if state in seen:
            continue
        seen.add(state)
        check_state(model, state)
        if state.time > model.horizon:
            raise ValueError("policy misses completion horizon")
        if finished(model, state):
            continue
        if state not in policy or state not in ranks:
            raise ValueError("policy omits a reachable state")
        if type(ranks[state]) is not int or ranks[state] <= 0:
            raise ValueError("invalid policy rank")
        actions = transitions(model, state)
        action = policy[state]
        if action not in actions:
            raise ValueError("policy selects illegal action")
        for child in actions[action]:
            check_step(model, state, action, child)
            rank = ranks.get(child)
            if type(rank) is not int or not 0 <= rank < ranks[state]:
                raise ValueError("policy omits an outcome or fails to decrease rank")
            pending.append(child)
            edges += 1
    return {"states": len(seen), "edges": edges}
