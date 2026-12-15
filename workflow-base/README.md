# Local workflow engine starting repository

This offline Python and SQLite repository captures what the operator could know
at a particular time and lets developers exercise three receiving systems. The
engine that decides and executes the next action is the five-session project.
Use Python 3.9+ with SQLite 3.25+ and run from the repository root.

## Start from a clean directory

```bash
python3 -m unittest discover -v
python3 -m intake ingest intake.sqlite fixtures/history.jsonl
python3 -m intake snapshot intake.sqlite contractor 2026-12-14T09:00:00Z
python3 -m intake snapshot intake.sqlite contractor 2026-12-14T12:00:00Z
```

The first import inserts 20 facts and recognizes one duplicate. Repeating the
import recognizes all 21 records. Each import is atomic. A changed payload or
observation time for an existing source revision is a conflict. Observation time
is when a fact became knowable in the scenario. At each cutoff the highest
known revision of each source wins. Sorting the input file cannot change that.

## Work the first case by hand

At 09:00 BID-17 is due at 16:00 UTC. Page 4 requests controls confirmation.
The price reply covers standard labor. Page 9 requires after-hours labor.
A reply exists but the commercial requirement remains unresolved. By noon
the revised price covers after-hours labor. Revised page 11 calls for a new
panel. The panel dimensions are pending. An older, positive reply arrived at
11:30 and refers to the withdrawn scope. A queue based on the last message
alone would close the wrong action.

BID-18 has an access dependency. BID-19 is withdrawn at 09:15. The clinic
uses the same BID-17 identifier for an unrelated synthetic recall. Its
records include a coverage change and a case without contact permission.

## Exercise the receiver independently

Use a separate receiver database per contract. The engine may use only the
receiver interface. An independent verifier may inspect the delivery table.

```bash
python3 -m intake send receiver.sqlite keyed contractor bid17-v1 draft --lose-ack
```

The command exits 1 after committing delivery. In a fresh receiver the following
lookup returns receipt 1. Repeating the same keyed send returns the same receipt.

```bash
python3 -m intake lookup receiver.sqlite keyed contractor bid17-v1
python3 -m intake send receiver.sqlite keyed contractor bid17-v1 draft
```

| Contract | Same key sent twice | Outcome lookup |
| --- | --- | --- |
| keyed | Reuses receipt for identical body. Rejects changed body. | Lists receipts. |
| lookup | Delivers twice. | Lists receipts. |
| opaque | Delivers twice. | Unavailable. |

## Scale the input

```bash
python3 -m intake.workload --copies 1000 --seed 17 > workload.jsonl
python3 -m intake ingest scale.sqlite workload.jsonl
```

This produces 21,000 records across 6,000 tenant-scoped cases with 1,000
redeliveries. Copies vary identifiers and arrival order. They exercise volume
and replay. The six underlying scenarios supply the semantic diversity.

See PLAN.md for the five sessions and exit evidence.
