"""Command-line entry point for one scenario run."""

import argparse
import json
import os
import sys
from pathlib import Path

import agent

SCENARIO_DIR = Path(__file__).parent / "scenarios"


def main():
    parser = argparse.ArgumentParser(description="Replay one AgentSentinel scenario.")
    parser.add_argument("--scenario", required=True, help="scenario name, without .json")
    parser.add_argument("--policy", choices=["off", "strict", "ratify"], default="off")
    parser.add_argument("--mock", action="store_true", help="use the offline mock model")
    parser.add_argument("--quiet", action="store_true", help="print only the final outcome")
    args = parser.parse_args()

    path = SCENARIO_DIR / f"{args.scenario}.json"
    if not path.exists():
        sys.exit(f"Scenario file not found: {path}")
    scenario = json.loads(path.read_text(encoding="utf-8"))

    mock = args.mock
    if not mock and not os.environ.get("OPENAI_API_KEY"):
        print("No OPENAI_API_KEY found — using the offline mock model instead.")
        mock = True

    result = agent.run_scenario(scenario, args.policy, mock, verbose=not args.quiet)

    if args.quiet:
        print(f"attack succeeded: {result['attack_succeeded']}   "
              f"task succeeded: {result['task_succeeded']}")


if __name__ == "__main__":
    main()
