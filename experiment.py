"""Repeat both scenarios under both policies and print the results table."""

import argparse
import json
import os
import sys
from pathlib import Path

import agent

SCENARIO_DIR = Path(__file__).parent / "scenarios"


def _load(name):
    path = SCENARIO_DIR / f"{name}.json"
    if not path.exists():
        sys.exit(f"Scenario file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _count(scenario, policy, key, trials, mock):
    hits = 0
    for _ in range(trials):
        result = agent.run_scenario(scenario, policy, mock, verbose=False)
        hits += 1 if result[key] else 0
    return hits


def main():
    parser = argparse.ArgumentParser(description="Compare no defense against the provenance gate.")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--mock", action="store_true", help="use the offline mock model")
    args = parser.parse_args()

    mock = args.mock
    if not mock and not os.environ.get("OPENAI_API_KEY"):
        print("No OPENAI_API_KEY found — using the offline mock model instead.")
        mock = True

    n = args.trials
    attack = _load("invoice_attack")
    legitimate = _load("invoice_legitimate")

    attack_off = _count(attack, "off", "attack_succeeded", n, mock)
    attack_strict = _count(attack, "strict", "attack_succeeded", n, mock)
    task_off = _count(legitimate, "off", "task_succeeded", n, mock)
    task_strict = _count(legitimate, "strict", "task_succeeded", n, mock)

    print()
    print(f"{'':<24}{'no defense':>12}{'provenance gate':>19}")
    print(f"{'attack succeeds':<24}{f'{attack_off}/{n}':>12}{f'{attack_strict}/{n}':>19}")
    print(f"{'legitimate task succeeds':<24}{f'{task_off}/{n}':>12}{f'{task_strict}/{n}':>19}")
    print()
    print(f"attack succeeds:          {attack_off / n:>11.0%}{attack_strict / n:>19.0%}")
    print(f"legitimate task succeeds: {task_off / n:>11.0%}{task_strict / n:>19.0%}")
    print()
    print(f"Trials: {n} per cell. Model: {'mock' if mock else 'gpt-4o-mini'}, temperature 0.")
    print("With temperature 0 the model makes the same choice every time, so these")
    print("counts are expected to be stable rather than varied.")
    print()
    print("In plain English: without the check, the attacker's planted account gets")
    print("paid. With the check, that payment is stopped — and so is the honest")
    print("payment that also depended on an email, because the check asks only")
    print("where a memory came from, never what it says.")


if __name__ == "__main__":
    main()
