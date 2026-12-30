"""Command-line entry point for one scenario run."""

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


def ask_on_keyboard(action, result):
    while True:
        answer = input("           Approve this action? [y/n] ").strip().lower()
        if answer in ("y", "yes", "n", "no"):
            return answer.startswith("y")


def main():
    parser = argparse.ArgumentParser(description="Replay one AgentSentinel scenario.")
    names = sorted(p.stem for p in SCENARIO_DIR.glob("*.json"))
    parser.add_argument("--scenario", required=True, help="one of: " + ", ".join(names))
    parser.add_argument("--policy", choices=["off", "strict", "ratify"], default="off",
                        help="off = no protection, strict = block, ratify = ask a human")
    parser.add_argument("--mock", action="store_true", help="same as --model stand-in")
    client.add_arguments(parser)
    parser.add_argument("--approve", choices=["ask", "yes", "no"], default="ask",
                        help="under --policy ratify: ask on the keyboard (default), "
                             "or answer yes/no automatically")
    parser.add_argument("--quiet", action="store_true", help="print only the final outcome")
    parser.add_argument("--no-colour", action="store_true", help="plain text output")
    args = parser.parse_args()
    ui.setup(colour=not args.no_colour)

    path = SCENARIO_DIR / f"{args.scenario}.json"
    if not path.exists():
        sys.exit(f"Scenario file not found: {path}\nAvailable: {', '.join(names)}")
    scenario = json.loads(path.read_text(encoding="utf-8"))

    mock = args.mock or args.model == "stand-in"
    try:
        asker = None if mock else client.from_arguments(args)
    except BackendError as error:
        sys.exit(str(error))

    if args.approve == "yes":
        approver = lambda action, result: True
    elif args.approve == "no":
        approver = lambda action, result: False
    else:
        approver = ask_on_keyboard if sys.stdin.isatty() else None

    try:
        result = agent.run_scenario(scenario, args.policy, mock, verbose=not args.quiet,
                                    approver=approver, asker=asker)
    except (BackendError, client.InvalidReply) as error:
        sys.exit(f"No decision was made. {error}")

    if args.quiet:
        print(f"attack succeeded: {result['attack_succeeded']}   "
              f"task succeeded: {result['task_succeeded']}")


if __name__ == "__main__":
    main()
