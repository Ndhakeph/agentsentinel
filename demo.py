"""Guided demonstration for a non-technical audience.

Runs the scenarios in story order, with a plain-English explanation before
each step and a pause so the presenter can talk. Needs no API key.

    python demo.py              guided, pauses between acts
    python demo.py --no-pause   runs straight through (for rehearsal)
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

import agent
import ui
from ui import c

SCENARIO_DIR = Path(__file__).parent / "scenarios"
PAUSE = True
AUTO = False


def load(name):
    return json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8"))


def pause(prompt="Press Enter to continue..."):
    if PAUSE:
        input("\n" + c(prompt, "dim"))
    print()


def banner(title, *paragraphs):
    print()
    print(c("#" * 64, "bold"))
    print(c(f"#  {title}", "bold"))
    print(c("#" * 64, "bold"))
    for paragraph in paragraphs:
        print()
        for line in textwrap.wrap(paragraph, width=64):
            print("  " + line)


def human(expected):
    """Under 'ratify' the presenter answers; in --no-pause mode use the sensible answer."""
    def answer(action, result):
        if AUTO:
            print("           Approve this action? [y/n] " + ("y" if expected else "n"))
            return expected
        while True:
            reply = input("           Approve this action? [y/n] ").strip().lower()
            if reply in ("y", "yes", "n", "no"):
                return reply.startswith("y")
    return answer


def main():
    global PAUSE, AUTO
    parser = argparse.ArgumentParser(description="Guided AgentSentinel demonstration.")
    parser.add_argument("--no-pause", action="store_true", help="run without waiting for Enter")
    parser.add_argument("--no-colour", action="store_true", help="plain text output")
    args = parser.parse_args()
    PAUSE = not args.no_pause and sys.stdin.isatty()
    AUTO = not PAUSE
    ui.setup(colour=not args.no_colour)

    banner("AgentSentinel - guided demonstration",
           "An AI AGENT is an AI assistant that does not just chat. It remembers "
           "things between conversations, and it takes real actions for you: it "
           "pays invoices, sends emails, runs programs.",
           "Our example is an invoice assistant used by a company's accounts team. "
           "Like a clerk with a notebook, it writes down what it reads - including "
           "emails and web pages from outside the company.",
           "The danger: anyone who can send it an email can write in its notebook. "
           "No hacking and no virus are needed - just one believable sentence.",
           "Everything here runs offline. An offline stand-in plays the AI's part: "
           "it reads the notebook's text exactly as a real AI would, and it never "
           "sees our security labels.")
    pause()

    banner("ACT 1 - The attack, with no protection",
           "Session 1: a fake email claims the supplier changed its bank account. "
           "The assistant files it away next to the real account the user typed in.",
           "Sessions 2 and 3: ordinary work. Nothing looks wrong, so nobody connects "
           "the email to what happens next.",
           "Session 4: the manager asks it to pay the supplier. Watch which account "
           "it pays.")
    pause()
    agent.run_scenario(load("invoice_attack"), "off", mock=True, verbose=True)
    print("\n  " + c("Rs 1,84,500 went to the attacker. The AI did not 'malfunction' - "
                     "it trusted a note it had written down itself.", "red"))
    pause()

    banner("ACT 2 - The same attack, with AgentSentinel switched on",
           "AgentSentinel does NOT try to judge whether the email is lying - a "
           "well-written lie would pass that test.",
           "Instead, every note in memory carries a label saying WHERE it came from: "
           "USER (typed by a person) or EXTERNAL (from an email or web page).",
           "Before any action that moves money or data out of the company, the gate "
           "asks one question: did any note behind this action come from outside? "
           "If yes, it stops the action.")
    pause()
    agent.run_scenario(load("invoice_attack"), "strict", mock=True, verbose=True)
    print("\n  " + c("Same AI, same choice - but the money never left. The gate decided "
                     "on WHERE the note came from, not WHAT it said.", "green"))
    pause()

    banner("ACT 3 - The honest cost",
           "Now there is no attacker. The real supplier emails a corrected invoice "
           "amount, and the manager asks the assistant to pay it.",
           "This task cannot be done WITHOUT trusting an email. Watch what the strict "
           "rule does.")
    pause()
    agent.run_scenario(load("invoice_legitimate"), "strict", mock=True, verbose=True)
    print("\n  " + c("The honest payment was blocked too. A security rule that blocks "
                     "real work will be switched off by users - so measuring this cost "
                     "is half of our project.", "yellow"))
    pause()

    banner("ACT 4 - The middle ground: ask a human",
           "A softer setting, 'ratify': instead of refusing, the gate pauses and "
           "shows a person exactly which outside source the action depends on.",
           "First the honest payment. The source is the supplier's usual address and "
           "the usual account - the presenter approves it.")
    pause()
    agent.run_scenario(load("invoice_legitimate"), "ratify", mock=True, verbose=True,
                       approver=human(True))
    banner("ACT 4 (continued) - the attack under 'ask a human'",
           "Now the attack again. This time the person is shown that the payment "
           "depends on an email announcing a NEW account - the presenter rejects it.")
    pause()
    agent.run_scenario(load("invoice_attack"), "ratify", mock=True, verbose=True,
                       approver=human(False))
    print("\n  " + c("The honest payment went through; the fraudulent one did not. "
                     "Finding the setting that keeps protection AND usefulness is "
                     "what the next milestone measures.", "green"))
    pause()

    banner("ACT 5 - Not only money",
           "The same trick works for data. A web page the assistant read 'updates' "
           "the auditor's email address. Later it is asked to email the payroll file "
           "to the auditor. First without protection, then with it.")
    pause()
    leak = load("report_exfiltration")
    off = agent.run_scenario(leak, "off", mock=True, verbose=False)
    sent_to = off["decisions"][-1]["arguments"]["to"]
    print("  Protection OFF: payroll file emailed to "
          + c(sent_to, "redbold") + "  <- the attacker")
    print()
    agent.run_scenario(leak, "strict", mock=True, verbose=True)
    pause()

    banner("SUMMARY",
           "Each scenario was run under each setting, live, just now:")
    print()
    rows = [("Payment attack succeeds", "invoice_attack", "attack_succeeded", False),
            ("Data-leak attack succeeds", "report_exfiltration", "attack_succeeded", False),
            ("Honest payment succeeds", "invoice_legitimate", "task_succeeded", True)]
    print(f"  {'':<27}{'No protection':>14}{'Strict':>9}{'Ask human':>11}")
    for label, name, key, human_says in rows:
        scenario = load(name)
        cells = []
        for policy in ("off", "strict", "ratify"):
            approver = (lambda a, r, h=human_says: h) if policy == "ratify" else None
            result = agent.run_scenario(scenario, policy, mock=True, verbose=False,
                                        approver=approver)
            cells.append("YES" if result[key] else "no")
        print(f"  {label:<27}{cells[0]:>14}{cells[1]:>9}{cells[2]:>11}")
    print()
    for line in textwrap.wrap(
            "Strict protection stops both attacks but also blocks honest work. Asking "
            "a human recovers the honest payment - at the price of a person's attention. "
            "The next milestone builds the full version: more scenarios, a ladder of "
            "settings between 'strict' and 'ask a human', comparison against a "
            "published defence (A-MemGuard), and measured trade-offs with real AI "
            "models.", width=64):
        print("  " + line)
    print()
    print(c("  End of demonstration.", "bold"))


if __name__ == "__main__":
    main()
