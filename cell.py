"""Replay explicit transfers through a fictional manufacturing cell."""
import argparse
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path


class Cell:
    def __init__(self, layout):
        self.capacity = dict(layout["capacity"])
        self.reach = {arm: set(nodes) for arm, nodes in layout["reach"].items()}
        self.routes = layout["routes"]
        self.parts = deepcopy(layout["parts"])
        self.busy_until = dict.fromkeys(self.reach, 0)
        self.time = 0
        self.moving = {}
        self.history = []
        self._validate()

    def _validate(self):
        nodes = self.capacity.keys()
        if any(type(cap) is not int or cap < 1 for cap in self.capacity.values()):
            raise ValueError("invalid capacity")
        if any(not seen <= nodes for seen in self.reach.values()):
            raise ValueError("unknown node in arm reach")
        for route in self.routes.values():
            if not route or not set(route) <= nodes:
                raise ValueError("invalid route")
        counts = Counter()
        for part in self.parts.values():
            route = self.routes[part["product"]]
            if part["location"] != route[0]:
                raise ValueError("part outside starting node")
            part["step"] = 0
            counts[part["location"]] += 1
        if any(n > self.capacity[node] for node, n in counts.items()):
            raise ValueError("initial capacity exceeded")

    def advance(self, tick):
        if type(tick) is not int or tick < self.time:
            raise ValueError("time must advance monotonically")
        for part, (end, dest, arm) in sorted(self.moving.copy().items(),
                                             key=lambda item: (item[1][0], item[0])):
            if end <= tick:
                self.parts[part]["location"] = dest
                self.parts[part]["step"] += 1
                del self.moving[part]
                self.history.append([end, "arrive", arm, part, dest])
        self.time = tick

    def transfer(self, arm, part, dest, duration):
        if type(duration) is not int or duration < 1:
            raise ValueError("invalid duration")
        if part in self.moving or self.busy_until[arm] > self.time:
            raise ValueError("resource busy")
        state = self.parts[part]
        source = state["location"]
        route = self.routes[state["product"]]
        if route[state["step"] + 1:state["step"] + 2] != [dest]:
            raise ValueError("wrong next operation")
        if not {source, dest} <= self.reach[arm]:
            raise ValueError("outside arm reach")
        occupied = sum(p["location"] == dest for p in self.parts.values())
        reserved = sum(target == dest for _, target, _ in self.moving.values())
        if occupied + reserved >= self.capacity[dest]:
            raise ValueError("destination full")
        end = self.time + duration
        state["location"] = None
        self.moving[part] = (end, dest, arm)
        self.busy_until[arm] = end
        self.history.append([self.time, "depart", arm, part, source])


def replay(layout, commands):
    cell = Cell(layout)
    for tick, arm, part, dest, duration in commands:
        cell.advance(tick)
        cell.transfer(arm, part, dest, duration)
    cell.advance(max(cell.busy_until.values(), default=cell.time))
    return cell


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path)
    parser.add_argument("commands", type=Path)
    args = parser.parse_args()
    cell = replay(json.loads(args.layout.read_text()), json.loads(args.commands.read_text()))
    print(json.dumps({"tick": cell.time, "parts": cell.parts, "events": cell.history}, indent=2))
