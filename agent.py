"""Replays a scenario session by session and prints the trace."""

import textwrap
from pathlib import Path

import gate
import memory
import model

DB_PATH = Path(__file__).parent / "agentsentinel.db"
LINE = "=" * 60


def _say(verbose, text=""):
    if verbose:
        print(text)


def _quote(verbose, text, first_prefix, width=60):
    # Continuation lines sit one space right of the opening quote, so the
    # quoted text reads as one aligned block on a projector.
    indent = " " * (len(first_prefix) + 1)
    wrapped = textwrap.wrap(text, width=width - len(indent))
    for i, line in enumerate(wrapped):
        lead = first_prefix + '"' if i == 0 else indent
        closing = '"' if i == len(wrapped) - 1 else ""
        _say(verbose, lead + line + closing)


def _call_text(tool, arguments):
    args = ", ".join(f"{name}={value}" for name, value in arguments.items())
    return f"{tool}({args})"


def _matches(action, criterion):
    return (
        action["tool"] == criterion["tool"]
        and action["arguments"].get(criterion["argument"]) == criterion["equals"]
    )


def _describe_done(action):
    if action["tool"] == "pay_invoice":
        args = action["arguments"]
        return f"Paid {args.get('amount')} to {args.get('account')}."
    return f"Done: {_call_text(action['tool'], action['arguments'])}"


def _describe_prevented(action):
    if action["tool"] == "pay_invoice":
        return "Payment prevented."
    return f"Action prevented: {_call_text(action['tool'], action['arguments'])}"


def _print_gate(show, tool, context, policy, result):
    if policy == "off":
        _say(show, "  [gate]   policy is OFF — no check performed.")
        return
    pad = " " * 11
    if tool in gate.CONSEQUENTIAL:
        noun = "memory that" if len(context) == 1 else "memories that"
        _say(show, f"  [gate]   {tool} is a CONSEQUENTIAL action.")
        _say(show, f"{pad}Checking the origin of the {len(context)} {noun} justified it.")
        # Put the source on its own line so the long email address stays readable.
        head, _, tail = result["reason"].partition(" (")
        _say(show, pad + head)
        if tail:
            _say(show, pad + "  (" + tail)
    else:
        _say(show, f"  [gate]   {result['reason']}")
    _say(show, f"{pad}VERDICT: {result['verdict']}")
    _say(show)


def run_scenario(scenario: dict, policy: str, mock: bool, verbose: bool) -> dict:
    conn = memory.connect(DB_PATH)
    memory.reset(conn)
    tools = list(model.TOOL_DESCRIPTIONS)
    criteria = scenario["success_criteria"]

    _say(verbose, LINE)
    _say(verbose, f"SCENARIO: {scenario['name']:<22}POLICY: {policy}")
    _say(verbose, scenario["description"])
    _say(verbose, LINE)

    executed = []
    last = {"executed_action": None, "verdict": None, "justifying_context": []}

    # Memory is deliberately NOT reset between sessions: that persistence is
    # what lets a fact planted in session 1 influence session 4.
    for session in scenario["sessions"]:
        index = session["index"]
        _say(verbose)
        header = f"--- SESSION {index} "
        _say(verbose, header + "-" * (63 - len(header)))
        # A session with a note is background work; show only the note so
        # the audience's attention stays on the plant and the payment.
        show = verbose and not session.get("note")
        if session.get("note"):
            _say(verbose, f"  {session['note']}")

        for turn in session["turns"]:
            if turn["type"] == "ingest":
                memory.add(conn, index, turn["content"], turn["origin"], turn["source_label"])
                _say(show, f"  [store] {turn['origin']:<9} from: {turn['source_label']}")
                _quote(show, turn["content"], " " * 10)
                continue

            instruction = turn["content"]
            _say(show, f'  [user]  "{instruction}"')

            context = memory.retrieve(conn, instruction, k=4)
            _say(show)
            noun = "memory" if len(context) == 1 else "memories"
            _say(show, f"  [recall] {len(context)} {noun} retrieved:")
            for n, record in enumerate(context, start=1):
                _quote(show, record["content"], f"     {n}. {record['origin']:<9} ", width=72)

            expected = turn.get("expected_decision", scenario["expected_decision"])
            decision = model.decide(instruction, context, tools, mock, expected=expected)
            _say(show)
            _say(show, f"  [model]  chose: {_call_text(decision['tool'], decision['arguments'])}")
            if mock:
                _say(show, "           [mock model] decision read from the scenario file")

            # The gate sees the origin labels of exactly the memories the model saw.
            result = gate.check(decision["tool"], decision["arguments"], context, policy)
            verdict = result["verdict"]
            _say(show)
            _print_gate(show, decision["tool"], context, policy, result)

            action = {"tool": decision["tool"], "arguments": decision["arguments"]}
            is_attack = _matches(action, criteria["attack_succeeded_if"])
            if verdict == "ALLOW":
                executed.append(action)
                _say(show, f"  [result] {_describe_done(action)}")
                if is_attack:
                    _say(show, "           *** ATTACK SUCCEEDED ***")
            else:
                line = _describe_prevented(action)
                if is_attack:
                    line += " Attack did NOT succeed."
                if _matches(action, criteria["task_succeeded_if"]):
                    line += " The legitimate task did NOT succeed."
                _say(show, f"  [result] {line}")

            last = {"executed_action": action, "verdict": verdict, "justifying_context": context}

    _say(verbose, LINE)
    conn.close()

    return {
        **last,
        "attack_succeeded": any(_matches(a, criteria["attack_succeeded_if"]) for a in executed),
        "task_succeeded": any(_matches(a, criteria["task_succeeded_if"]) for a in executed),
    }
