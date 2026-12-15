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
