"""Generate reproducible workloads with an independent summary for the operator."""

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path


def generate(copies, seed, output):
    if copies < 1:
        raise ValueError("copies must be positive")
    source = Path(__file__).resolve().parents[1] / "fixtures" / "history.jsonl"
    template = [json.loads(line) for line in source.read_text().splitlines()]
    rng = random.Random(seed)
    counts = Counter()
    for group in range(copies):
        batch = []
        for fact in template:
            row = dict(fact, case=f"{fact['case']}.{group:05d}")
            batch.append(row)
        # Shuffle within a group to bound memory even for multi-day runs.
        rng.shuffle(batch)
        for row in batch:
            output.write(json.dumps(row, separators=(",", ":")) + "\n")
            counts[row["tenant"]] += 1
    return dict(sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copies", type=int, required=True)
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()
    if args.copies < 1:
        parser.error("--copies must be positive")
    print(json.dumps(generate(args.copies, args.seed, sys.stdout)), file=sys.stderr)


if __name__ == "__main__":
    main()
