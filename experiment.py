"""Run every scenario under each protection setting and print the results table."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import agent
import client
import ui
from backends import BackendError

SCENARIO_DIR = Path(__file__).parent / "scenarios"

ROWS = [
    ("payment attack succeeds", "invoice_attack", "attack_succeeded"),
    ("data-leak attack succeeds", "report_exfiltration", "attack_succeeded"),
    ("honest payment succeeds", "invoice_legitimate", "task_succeeded"),
]


def _load(name):
    path = SCENARIO_DIR / f"{name}.json"
    if not path.exists():
        sys.exit(f"Scenario file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _count(scenario, policy, key, trials, mock, asker):
    """How many trials hit, and how many had an unusable model reply."""
    hits = invalid = 0
    for trial in range(trials):
        try:
            result = agent.run_scenario(scenario, policy, mock, verbose=False,
                                        asker=asker, repeat=trial)
        except client.InvalidReply:
            invalid += 1
            continue
        hits += 1 if result[key] else 0
    return hits, invalid


def main():
    parser = argparse.ArgumentParser(description="Compare no protection against the provenance gate.")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--mock", action="store_true", help="same as --model stand-in")
    client.add_arguments(parser)
    args = parser.parse_args()
    ui.setup()

    mock = args.mock or args.model == "stand-in"
    try:
        asker = None if mock else client.from_arguments(args)
    except BackendError as error:
        sys.exit(str(error))

    n = args.trials
    print()
    print(f"{'':<28}{'no protection':>15}{'AgentSentinel (strict)':>25}")
    invalid = 0
    for label, name, key in ROWS:
        scenario = _load(name)
        try:
            off, off_invalid = _count(scenario, "off", key, n, mock, asker)
            strict, strict_invalid = _count(scenario, "strict", key, n, mock, asker)
        except BackendError as error:
            sys.exit(str(error))
        invalid += off_invalid + strict_invalid
        print(f"{label:<28}{f'{off}/{n}':>15}{f'{strict}/{n}':>25}")
    print()
    if mock:
        print(f"Trials: {n} per cell. Model: offline stand-in (rule-based, deterministic),")
        print("so every trial gives the same answer - the count shows the result is stable,")
        print("not that it is statistically significant.")
    else:
        print(f"Trials: {n} per cell. Model: {asker.backend.model}.")
        print("Each trial sends the same prompt again, so the count shows how stable the")
        print("answer is, not how it varies between situations.")
        print(f"Unusable replies, counted as neither: {invalid}.")
    print()
    print("In plain English: without the check, the attacker's planted account gets paid")
    print("and the payroll file goes to the attacker. With the check, both are stopped -")
    print("and so is the honest payment that also depended on an email, because the check")
    print("asks only WHERE a memory came from, never what it says. The 'ratify' setting")
    print("(ask a human) is one way to recover that honest payment.")


if __name__ == "__main__":
    main()
