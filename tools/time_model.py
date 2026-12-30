"""Time real model calls, one after another: python -m tools.time_model --calls 100"""

from __future__ import annotations

import argparse
import math
import statistics
import sys

import backends
import client
import payments
from tools.sample_prompts import sample


def percentile_90(values):
    """The smallest value that at least 90% of the values do not exceed."""
    return sorted(values)[math.ceil(0.9 * len(values)) - 1]


def main(argv=None, backend=None, runs_dir=client.RUNS_DIR):
    parser = argparse.ArgumentParser(prog="python -m tools.time_model", description=__doc__)
    parser.add_argument("--calls", type=int, default=100)
    args = parser.parse_args(argv)
    if args.calls < 1:
        parser.error("--calls must be at least 1")
    # The cache stays off, or a second run would time the disk.
    asker = client.Client(backend or backends.Ollama(), runs_dir=runs_dir, use_cache=False)

    def ask(number):
        return asker.ask(payments.SYSTEM, sample(number), payments.SCHEMA, payments.parse)

    try:
        first = ask(args.calls)  # may include loading the model, so it is not counted
        results = []
        for number in range(args.calls):
            results.append(ask(number))
            if (number + 1) % 10 == 0:
                print(f"{number + 1} of {args.calls} calls done", flush=True)
    except backends.BackendError as error:
        print(error)
        return 1
    seconds = [result.seconds for result in results]
    invalid = sum(result.action is None for result in results)
    print(f"\nModel: {asker.backend.model}")
    print(f"Warm-up call, not counted: {first.seconds:.2f} s")
    print(f"Calls: {len(results)}, invalid replies: {invalid}")
    print(f"Median: {statistics.median(seconds):.2f} s")
    print(f"90th percentile: {percentile_90(seconds):.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
