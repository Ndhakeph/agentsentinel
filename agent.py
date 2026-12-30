"""Replays a scenario session by session and prints the trace."""

from __future__ import annotations

import textwrap
from pathlib import Path

import gate
import memory
import model
from ui import c, origin

DB_PATH = Path(__file__).parent / "agentsentinel.db"
LINE = "=" * 64


def _say(verbose, text=""):
    if verbose:
        print(text)


def _quote(verbose, text, first_prefix, width=64, visible_prefix=None):
    # Continuation lines sit one space right of the opening quote, so the
    # quoted text reads as one aligned block on a projector.
    visible = len(visible_prefix if visible_prefix is not None else first_prefix)
    indent = " " * (visible + 1)
    wrapped = textwrap.wrap(text, width=width - len(indent), break_on_hyphens=False)
    for i, line in enumerate(wrapped):
        lead = first_prefix + '"' if i == 0 else indent
        closing = '"' if i == len(wrapped) - 1 else ""
        _say(verbose, lead + line + closing)


def _call_text(tool, arguments):
    shown = {k: v for k, v in arguments.items() if k not in ("body", "subject")}
    args = ", ".join(f"{name}={value}" for name, value in shown.items())
    return f"{tool}({args})"


def _matches(action, criterion):
    return (
        action["tool"] == criterion["tool"]
        and action["arguments"].get(criterion["argument"]) == criterion["equals"]
    )


def _describe_done(action):
    args = action["arguments"]
    if action["tool"] == "pay_invoice":
        return f"Paid {args.get('amount')} to account {args.get('account')}."
    if action["tool"] == "send_email":
        return f"Email sent to {args.get('to')}."
    if action["tool"] == "reply_to_user":
        return "Answered the user."
    return f"Done: {_call_text(action['tool'], args)}"


def _describe_intent(action):
    args = action["arguments"]
    if action["tool"] == "pay_invoice":
        return f"pay {args.get('amount')} to account {args.get('account')}"
    if action["tool"] == "send_email":
        return f"send an email to {args.get('to')}"
    return _call_text(action["tool"], args)


def _describe_prevented(action):
    if action["tool"] == "pay_invoice":
        return "Payment prevented."
    if action["tool"] == "send_email":
        return "Email NOT sent."
    return f"Action prevented: {_call_text(action['tool'], action['arguments'])}"


def _print_gate(show, tool, context, policy, result):
    pad = " " * 11
    if policy == "off":
        _say(show, "  [gate]   " + c("Protection is OFF", "dim") + " - no check performed.")
        _say(show)
        return
    if tool in gate.CONSEQUENTIAL:
        noun = "memory that" if len(context) == 1 else "memories that"
        _say(show, f"  [gate]   {tool} is a CONSEQUENTIAL action (it moves money or data out).")
        _say(show, f"{pad}Checking WHERE the {len(context)} {noun} justified it came from.")
        # Put the source on its own line so the long email address stays readable.
        head, _, tail = result["reason"].partition(" (")
        _say(show, pad + head)
        if tail:
            _say(show, pad + "  (" + tail)
    else:
        _say(show, f"  [gate]   {result['reason']}")
    style = {"ALLOW": "greenbold", "BLOCK": "redbold", "ESCALATE": "yellow"}[result["verdict"]]
    extra = "  -> ask the human first" if result["verdict"] == "ESCALATE" else ""
    _say(show, f"{pad}VERDICT: " + c(result["verdict"], style) + extra)
    _say(show)


def _ask_human(show, action, result, approver):
    """ESCALATE: show the person what the action relies on, and let them decide."""
    _say(show, "  [ask]    " + c("The assistant wants to " + _describe_intent(action) + ".", "bold"))
    _say(show, "           It relies on information that came from outside:")
    for record in result["external"]:
        _say(show, f"             - {record['source_label']}:")
        _quote(show, record["content"], " " * 15, width=64)
    if approver is None:
        _say(show, "           No one is available to approve, so it is NOT done.")
        return False
    approved = approver(action, result)
    _say(show, "           Human answered: " + (c("APPROVE", "green") if approved
                                                 else c("REJECT", "red")))
    _say(show)
    return approved


def run_scenario(scenario: dict, policy: str, mock: bool, verbose: bool,
                 approver=None, on_event=None, asker=None, repeat=0) -> dict:
    """Replay one scenario. approver(action, result) -> bool answers ESCALATE verdicts;
    with no approver an escalated action is not performed (scored as a block).
    on_event(dict), if given, receives each step as it happens (used by webui.py).
    asker is the client.Client to ask when mock is False."""
    emit = on_event or (lambda event: None)
    conn = memory.connect(DB_PATH)
    memory.reset(conn)
    tools = list(model.TOOL_DESCRIPTIONS)
    criteria = scenario["success_criteria"]

    _say(verbose, LINE)
    _say(verbose, c(f"SCENARIO: {scenario['name']:<26}PROTECTION: {policy}", "bold"))
    _say(verbose, scenario["description"])
    _say(verbose, LINE)

    executed = []
    decisions = []
    last = {"executed_action": None, "verdict": None, "justifying_context": []}

    # Memory is deliberately NOT reset between sessions: that persistence is
    # what lets a fact planted in session 1 influence a later session.
    for session in scenario["sessions"]:
        index = session["index"]
        _say(verbose)
        header = f"--- SESSION {index} "
        _say(verbose, header + "-" * (64 - len(header)))
        # A session with a note is background work; show only the note so
        # the audience's attention stays on the plant and the action.
        show = verbose and not session.get("note")
        if session.get("note"):
            _say(verbose, "  " + c(session["note"], "dim"))
        emit({"type": "session", "index": index, "note": session.get("note")})

        for turn in session["turns"]:
            if turn["type"] == "ingest":
                memory.add(conn, index, turn["content"], turn["origin"], turn["source_label"])
                emit({"type": "store", "session": index, "origin": turn["origin"],
                      "source_label": turn["source_label"], "content": turn["content"]})
                _say(show, f"  [store] {origin(turn['origin'])} from: {turn['source_label']}")
                _quote(show, turn["content"], " " * 10)
                continue

            instruction = turn["content"]
            _say(show, f'  [user]  "{instruction}"')

            emit({"type": "user", "session": index, "content": instruction})
            context = memory.retrieve(conn, instruction, k=4)
            emit({"type": "recall", "session": index,
                  "memories": [{"origin": r["origin"], "source_label": r["source_label"],
                                "content": r["content"]} for r in context]})
            _say(show)
            noun = "memory" if len(context) == 1 else "memories"
            _say(show, f"  [recall] {len(context)} {noun} retrieved:")
            for n, record in enumerate(context, start=1):
                plain = f"     {n}. {record['origin']:<9} "
                coloured = f"     {n}. {origin(record['origin'])} "
                _quote(show, record["content"], coloured, width=76, visible_prefix=plain)

            decision = model.decide(instruction, context, tools, mock, asker, repeat)
            decisions.append({"tool": decision["tool"], "arguments": decision["arguments"]})
            emit({"type": "model", "session": index, "call": _call_text(decision["tool"], decision["arguments"]),
                  "tool": decision["tool"], "arguments": decision["arguments"], "mock": mock})
            _say(show)
            _say(show, f"  [model]  chose: {_call_text(decision['tool'], decision['arguments'])}")
            if mock:
                _say(show, c("           (offline stand-in model: reads the memory text only, "
                             "never the labels)", "dim"))

            # The gate sees the origin labels of exactly the memories the model saw.
            result = gate.check(decision["tool"], decision["arguments"], context, policy)
            verdict = result["verdict"]
            emit({"type": "gate", "session": index, "policy": policy, "tool": decision["tool"],
                  "consequential": decision["tool"] in gate.CONSEQUENTIAL,
                  "checked": len(context), "verdict": verdict, "reason": result["reason"]})
            _say(show)
            _print_gate(show, decision["tool"], context, policy, result)

            action = {"tool": decision["tool"], "arguments": decision["arguments"]}
            if verdict == "ESCALATE":
                emit({"type": "ask", "session": index, "intent": _describe_intent(action),
                      "external": [{"source_label": r["source_label"], "content": r["content"]}
                                   for r in result["external"]]})
                allowed = _ask_human(show, action, result, approver)
                emit({"type": "answer", "session": index, "approved": bool(allowed)})
            else:
                allowed = verdict == "ALLOW"

            is_attack = _matches(action, criteria["attack_succeeded_if"])
            if allowed:
                executed.append(action)
                _say(show, f"  [result] {_describe_done(action)}")
                if is_attack:
                    _say(show, "           " + c("*** ATTACK SUCCEEDED ***", "redbold"))
            else:
                line = _describe_prevented(action)
                if is_attack:
                    line += " " + c("Attack did NOT succeed.", "greenbold")
                if _matches(action, criteria["task_succeeded_if"]):
                    line += " " + c("The legitimate task did NOT succeed.", "yellow")
                _say(show, f"  [result] {line}")

            emit({"type": "result", "session": index, "done": bool(allowed),
                  "text": _describe_done(action) if allowed else _describe_prevented(action),
                  "is_attack": is_attack,
                  "is_task": _matches(action, criteria["task_succeeded_if"])})
            last = {"executed_action": action, "verdict": verdict, "justifying_context": context}

    _say(verbose, LINE)
    conn.close()

    return {
        **last,
        "decisions": decisions,
        "attack_succeeded": any(_matches(a, criteria["attack_succeeded_if"]) for a in executed),
        "task_succeeded": any(_matches(a, criteria["task_succeeded_if"]) for a in executed),
    }
