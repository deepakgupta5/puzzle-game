# robotic-cell

A robotic manufacturing cell simulator and orchestrator: several robot arms, conveyors, buffers, and inspection stations building mixed products on one line.

The starter replays explicit transfers on an integer clock. The example moves
three parts through two overlapping arm work areas. Product A needs a fixture
before the shared buffer. Product B goes directly to the buffer. A transfer
reserves its destination until arrival. The example represents inspection as
a location; it does not yet simulate an inspection result or select moves.

Run from the repository root using Python 3.9 or later.

```bash
python3 -m unittest discover -v
python3 cell.py examples/layout.json examples/transfers.json
```

The example finishes at tick 17 with all three parts at the outfeed and 22
departure and arrival events. At tick 4 the two arms start independent moves.

## Bounded search prototype

The checker package models explicit transfers, reserved destinations, timed
arrivals, inspection branches and a finite budget of arm delays after pickup.
The full immutable state is used as a dictionary key. The search constructs
an AND/OR graph and computes the least set of states from which completion
can be forced. Unexpanded frontier states cause an unproven verdict unless
a complete winning policy has already been established.

```bash
python3 -m checker examples/bounded-cell.json
python3 -m checker examples/bounded-cell.json --states 0
```

The example returns safe with 37 explored states. The zero-state budget returns
unproven. Faults delay the held part and preserve its destination reservation.
The model bounds completion by an integer time horizon.

The exhaustive reference shares the transition generator with the search.
The replay checker implements its own transition checks. Tests compare 30
small parameter combinations, traverse 44 reachable edges, and reject
invented part locations and early releases.

This prototype still needs the two opposite buffer-deadlock examples, broader
fault and inspection cases, and validation of equivalent move reductions.
Arm and part symmetry reduction is pending. No performance claim is made for
the eight-arm target.
