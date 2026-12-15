# Robotic cell model checker

A finite manufacturing game in which the controller starts transfers or waits
for the next arrival. The world selects bounded inspection failures and arm
faults. The search finds a strategy that completes every part for all allowed
world choices, or reports that it cannot prove one.

Python 3.9+ and the standard library are sufficient. Run commands from this
directory. The original fixed-transfer simulator remains available as cell.py.

## Run the tests and the checker

```bash
python3 -m unittest discover -v
python3 -m checker examples/bounded-cell.json
python3 -m checker examples/bounded-cell.json --states 0
```

The small bounded-cell example is safe. A zero-state budget returns unproven.
The JSON output includes explored states, generated outcomes, cache hits and
the reason search stopped.

Safe means a finite strategy reaches completion within the model's horizon
under every allowed outcome. Unsafe means the complete reachable game has
been exhausted and no such strategy exists. Unproven means a state, outcome
or time budget was reached before the initial state's result was established.
A completion deadline can make a state unsafe even when it has legal moves.

## The two decisions

The last-slot case starts with one part in an arm's grip on its way to
inspection and another part at the infeed. Loading the free buffer now is
legal. If inspection fails, one part occupies inspection and needs the buffer,
while the other occupies the buffer and needs inspection. Waiting first
allows the controller to clear the inspected part before loading.

```bash
python3 -m checker examples/last-slot.json --state examples/last-slot-state.json
python3 -m checker.run examples/last-slot.json --state examples/last-slot-state.json --strategy first --seed 1 --trace first.jsonl
python3 -m checker.replay_file examples/last-slot.json first.jsonl --state examples/last-slot-state.json
python3 -m checker.run examples/last-slot.json --state examples/last-slot-state.json --strategy controller --seed 1 --trace controlled.jsonl
python3 -m checker.replay_file examples/last-slot.json controlled.jsonl --state examples/last-slot-state.json
```

The first strategy deadlocks at tick 1. The controller completes at tick 8.
Both physical traces pass the independent replay checker. The first failure
comes from a legal decision, so a physically valid trace can still deadlock.

In the closing-loader case the only arm that reaches the infeed accepts
pickups before tick 1. Another transfer arrives at tick 2. Waiting for that
arrival permanently loses the infeed transfer. Starting now succeeds.
A pickup already in progress is completed even if its arm's cutoff passes.

```bash
python3 -m checker.run examples/closing-loader.json --state examples/closing-loader-state.json --strategy wait --trace waited.jsonl
python3 -m checker.replay_file examples/closing-loader.json waited.jsonl --state examples/closing-loader-state.json
python3 -m checker examples/closing-loader.json --state examples/closing-loader-state.json
```

The explicit pickup cutoff is what makes waiting permanently unsafe here.
In a time-invariant cell, waiting with no changing resource availability
cannot by itself create that form of deadlock.

## Model contract

All locations and arms have integer indexes. capacities lists the number of
parts each location can hold. routes gives each part's ordered locations.
reach lists the locations each arm can reach, and durations gives each arm's
positive transfer duration. A transfer reserves its destination immediately.
The source is released at pickup. Each arm holds at most one part.

Inspection is decided on arrival. A route segment of inspection, rework,
then inspection represents an optional rework pass. More unrolled rework
passes can follow. Passing skips the remaining consecutive rework passes.
Failure consumes one of that part's retry_limit and takes the next pass.
The last listed inspection, or an inspection with no remaining failures,
must pass. Thus the claimed guarantee assumes eventual passing within these
explicit bounds. Processing steps are represented by route visits and
transfer durations; there is no separate station processing timer.

Each fault consumes one unit of the shared fault_limit. It occurs immediately
after pickup and adds repair_delay to that arm's transfer. The arm retains
its part and destination reservation. Fault status and inspection outcomes
are visible before the controller chooses again.

arm_until is optional. Each entry is -1 for unlimited pickup availability,
or a tick at which the arm stops accepting new pickups. A transfer started
earlier still completes. horizon is the latest allowed completion tick.

Simultaneous arrivals occur in one world transition, including every
combination of their inspection outcomes. Starting independent arms at the
same tick takes several controller decisions without advancing time. WAIT
advances to the earliest pending arrival; idle time has no separate action.

Model and state validation reject inconsistent custody, invalid bounds,
unknown locations and overfilled or overreserved destinations. A supplied
intermediate state describes the exact starting condition to be proved.

## Search and independent checks

The solver builds an AND/OR graph. Python dictionaries hash the entire
immutable state and use full equality to resolve hash collisions. Repeated
states reached through different orders are shared. A backward reachability
calculation marks a state winning when one complete action has only winning
outcomes. Each winning policy edge decreases an integer rank.

The independent reference interpreter reimplements legal actions and all
world outcomes. Its exhaustive evaluator has no state cache. The replay
checker separately validates custody, route changes, reservations, timing
and stop reasons. Winning policies are checked using the reference
interpreter, including every world outcome and the decreasing ranks.

The model's rules, reference rules and replay checks are separate code.
Tests also disable production transition methods while exercising the
reference and replay code. A partial search never treats an omitted world
outcome as successful. Large reference runs have their own explicit call
limit and are reported as limited.

The --seconds search budget covers exploration and winning-state propagation.
Independent policy verification runs afterward. --states and --outcomes
bound graph work. Budget-limited results can vary with machine speed.
Completed searches, fixed-budget policies and seeded physical traces are
deterministic. Wall-clock-limited policies are not a reproducibility promise.

## Seeded verification campaign

```bash
python3 -m checker.campaign --seconds 60 --checkpoint campaign.json
```

A batch resumes from the next seed in its checkpoint. Every generated case
compares reachable transitions with the independent interpreter, checks
physical transitions, verifies any winning policy, and compares the final
verdict with exhaustive search when its call budget permits. Unexpected
differences stop the batch and save the seed. Batches are limited to twenty
minutes. Checkpoint files are written through a temporary file and rename.

The current engine has no arm/part symmetry or partial-order reduction.
State hashing merges converged states. The eight-arm target has not been
established by the small-case verification results.
