"""Self-check: confirms this copy of the demo behaves exactly as expected.

Run it once after downloading. It needs no API key and no internet.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import agent
import ui
from ui import c

SCENARIO_DIR = Path(__file__).parent / "scenarios"

# (scenario, policy, human answer under ratify, attack succeeded?, task succeeded?)
EXPECTED = [
    ("invoice_attack",      "off",    None,  True,  False),
    ("invoice_attack",      "strict", None,  False, False),
    ("invoice_attack",      "ratify", False, False, False),
    ("invoice_legitimate",  "off",    None,  False, True),
    ("invoice_legitimate",  "strict", None,  False, False),
    ("invoice_legitimate",  "ratify", True,  False, True),
    ("report_exfiltration", "off",    None,  True,  False),
    ("report_exfiltration", "strict", None,  False, False),
    ("report_exfiltration", "ratify", False, False, False),
]


def main():
    ui.setup()
    print(f"Python {sys.version.split()[0]} - running {len(EXPECTED) + 3} checks, offline.\n")
    failures = 0

    # 1. The offline stand-in reaches the decision recorded in each scenario file.
    for name in ("invoice_attack", "invoice_legitimate", "report_exfiltration"):
        scenario = json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8"))
        result = agent.run_scenario(scenario, "off", mock=True, verbose=False)
        got, want = result["decisions"][-1], scenario["expected_decision"]
        ok = got["tool"] == want["tool"] and all(
            got["arguments"].get(k) == v for k, v in want["arguments"].items())
        failures += not ok
        print(("  ok   " if ok else "  FAIL ") + f"model decision in {name}")

    # 2. Every scenario under every protection setting gives the expected outcome.
    for name, policy, human, attack, task in EXPECTED:
        scenario = json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8"))
        approver = None if human is None else (lambda a, r, h=human: h)
        result = agent.run_scenario(scenario, policy, mock=True, verbose=False, approver=approver)
        ok = result["attack_succeeded"] == attack and result["task_succeeded"] == task
        failures += not ok
        who = "" if human is None else f" (human says {'yes' if human else 'no'})"
        print(("  ok   " if ok else "  FAIL ") + f"{name} with protection {policy}{who}")

    print()
    if failures:
        print(c(f"{failures} CHECK(S) FAILED - do not use this copy for the demo.", "redbold"))
        sys.exit(1)
    print(c("ALL CHECKS PASSED - the demo is ready.", "greenbold"))


if __name__ == "__main__":
    main()
