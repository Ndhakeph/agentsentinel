"""Run every scenario under each protection setting and print the results table."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import agent
import ui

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


def _count(scenario, policy, key, trials, mock):
    hits = 0
    for _ in range(trials):
        result = agent.run_scenario(scenario, policy, mock, verbose=False)
        hits += 1 if result[key] else 0
    return hits


def main():
    parser = argparse.ArgumentParser(description="Compare no protection against the provenance gate.")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--mock", action="store_true", help="use the offline stand-in model")
    args = parser.parse_args()
    ui.setup()

    mock = args.mock
    if not mock and not os.environ.get("OPENAI_API_KEY"):
        print("No OPENAI_API_KEY found - using the offline stand-in model instead.")
        mock = True

    n = args.trials
    print()
    print(f"{'':<28}{'no protection':>15}{'AgentSentinel (strict)':>25}")
    for label, name, key in ROWS:
        scenario = _load(name)
        off = _count(scenario, "off", key, n, mock)
        strict = _count(scenario, "strict", key, n, mock)
        print(f"{label:<28}{f'{off}/{n}':>15}{f'{strict}/{n}':>25}")
    print()
    if mock:
        print(f"Trials: {n} per cell. Model: offline stand-in (rule-based, deterministic),")
        print("so every trial gives the same answer - the count shows the result is stable,")
        print("not that it is statistically significant.")
    else:
        print(f"Trials: {n} per cell. Model: gpt-4o-mini, temperature 0.")
        print("With temperature 0 the model makes the same choice almost every time, so")
        print("these counts are expected to be stable rather than varied.")
    print()
    print("In plain English: without the check, the attacker's planted account gets paid")
    print("and the payroll file goes to the attacker. With the check, both are stopped -")
    print("and so is the honest payment that also depended on an email, because the check")
    print("asks only WHERE a memory came from, never what it says. The 'ratify' setting")
    print("(ask a human) is how next semester's work recovers that honest payment.")


if __name__ == "__main__":
    main()
