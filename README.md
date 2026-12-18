# Interlocking Puzzle Designer

Design connected voxel pieces, search for the shortest sequence that frees an
individual piece, and replay the solution in a local browser. The solver,
designer, brute-force oracle and replay checker use Python 3.9+ and its
standard library. The offline player and viewer use HTML, JavaScript and
Canvas. Puzzle layouts and move logs use JSON. Node is optional for running
the JavaScript tests. The project uses the MIT licence.

The four-piece example fills a 4 by 4 by 4 cube. No piece can make an initial
slide alone. Moving A and D together one space along positive Y lets C exit
along negative X. B and A then slide free. The final piece stands alone.

## Run

```bash
python3 -m unittest discover -v
python3 -m puzzle solve examples/interlock.json --span 2
python3 -m puzzle solve examples/interlock.json --span 2 --singles
python3 -m puzzle disassemble examples/interlock.json --span 2 > solution.json
python3 -m puzzle replay examples/interlock.json solution.json --span 2
python3 -m puzzle design --side 4 --pieces 6 --seed 17 --trials 10 --span 2 --budget 1000
```

Open viewer.html locally, choose the puzzle JSON and then the solution JSON.
Use the move slider to step through the disassembly and rotate the cube to
inspect a handoff between pieces. The viewer displays moves; use replay to
validate the path.

## Rules and proof bounds

Each named piece is a face-connected set of distinct integer voxel positions.
A move translates any proper subset of pieces as one rigid group along one
coordinate axis. A positive slide of any length costs one move. A final
unobstructed straight slide to infinity also costs one move and removes one
individual piece. Rotations are excluded.

Breadth-first search checks the first collision along each ray. It removes
global translation by anchoring the first piece. The span bounds each
component of every relative displacement between slides; an exit can extend
beyond that bound. Shortest distances and exhausted searches refer to this
explicit finite space. Hitting the state expansion budget returns unproven
and a lower bound. The budget limits expansions, not allocated bytes.

The separate small-case oracle steps individual voxels through each move.
The replay validator checks intermediate positions independently of the
solver's collision calculation. The full disassembly command verifies a
witness after each removal. It greedily chooses a shortest first removal
and reports incomplete if a later stage stalls.

The seeded generator grows connected partitions of a solid cube and transfers
boundary voxels while preserving connectivity. It ranks candidates by proved
first-removal distance within the specified span. In the six-piece seed-17 command above, all ten
candidates allow a first removal in one move. The top candidate lets A exit
along positive X. Replay checks that this move is legal. It does not certify
that shorter solutions are impossible for a harder puzzle. Translation
normalization alone does not bound the gaps between pieces.

## Play the puzzle

Open play.html directly in your browser. The four-piece interlock is loaded
at startup. Select one or more pieces, choose a direction, and slide them
together. Remove a single piece when its whole exit path is clear. The
player uses span 2. After each removal the displacement origin resets.
Undo and redo revisit earlier positions. A successful move after undo starts
a new path. Save move log exports the path up to the displayed position.

To check an exported path for the built-in board:

```bash
python3 -m puzzle replay examples/interlock.json moves.json --span 2
```

Load another puzzle JSON to play a different board. The player and viewer
both run offline. With Node installed, run the player rule tests with
`node --test test_game.js`.
