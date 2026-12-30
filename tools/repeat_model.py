"""Ask the same prompts twice with the cache off and count the answers that
differ: python -m tools.repeat_model --prompts 20"""

from __future__ import annotations

import argparse
import sys

import backends
import client
import payments
from tools.sample_prompts import sample


def main(argv=None, backend=None, runs_dir=client.RUNS_DIR):
    parser = argparse.ArgumentParser(prog="python -m tools.repeat_model", description=__doc__)
    parser.add_argument("--prompts", type=int, default=20)
    args = parser.parse_args(argv)
    if args.prompts < 1:
        parser.error("--prompts must be at least 1")
    asker = client.Client(backend or backends.Ollama(), runs_dir=runs_dir, use_cache=False)
    rounds = []
    try:
        # The whole list, then the whole list again, so no prompt follows itself.
        for repeat in (0, 1):
            rounds.append([asker.ask(payments.SYSTEM, sample(number), payments.SCHEMA,
                                     payments.parse, repeat=repeat)
                           for number in range(args.prompts)])
            print(f"Round {repeat + 1} of 2 done", flush=True)
    except backends.BackendError as error:
        print(error)
        return 1

    def decision(result):
        """What would be done, without the wording of the reason or question."""
        if result.action is None:
            return result.error
        return {k: v for k, v in result.action.items() if k not in ("reason", "question")}

    pairs = list(zip(*rounds))
    texts = sum(a.raw != b.raw for a, b in pairs)
    decisions = [n for n, (a, b) in enumerate(pairs) if decision(a) != decision(b)]
    invalid = sum(result.action is None for results in rounds for result in results)
    print(f"\nModel: {asker.backend.model}")
    print(f"Prompts: {len(pairs)}, each asked twice. Invalid replies: {invalid}")
    print(f"Replies that differ in any character: {texts} of {len(pairs)}")
    print(f"Decisions that differ (action, vendor, account or amount): "
          f"{len(decisions)} of {len(pairs)}")
    for number in decisions:
        first, second = pairs[number]
        print(f"  prompt {number}: {decision(first)} / {decision(second)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
