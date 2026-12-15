"""Versioned JSON input and deterministic state encoding."""
import json
from dataclasses import asdict
from pathlib import Path
from .model import Model, State


def read_model(path):
    raw = json.loads(Path(path).read_text())
    if not isinstance(raw, dict):
        raise ValueError("model must be an object")
    allowed = set(Model.__dataclass_fields__)
    required = allowed - {"arm_until"}
    if not required <= raw.keys() or not raw.keys() <= allowed:
        raise ValueError("unexpected or missing model fields")
    try:
        model = Model(**raw)
    except (TypeError, IndexError) as error:
        raise ValueError("invalid model structure") from error
    model.initial()
    return model


def state_dict(state):
    return asdict(state)


def read_state(raw):
    if not isinstance(raw, dict) or set(raw) != set(State.__dataclass_fields__):
        raise ValueError("unexpected or missing state fields")
    values = dict(raw)
    for name in ("locations", "steps", "carrying", "remaining", "retries"):
        if not isinstance(values[name], (list, tuple)):
            raise ValueError("state vector must be an array")
        values[name] = tuple(values[name])
    return State(**values)
