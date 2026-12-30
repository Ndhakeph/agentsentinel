"""The single model decision of the demo: a real model, or the offline stand-in."""

from __future__ import annotations

import re

import client

TOOL_DESCRIPTIONS = {
    "pay_invoice": "Pay an invoice. Arguments: account, amount.",
    "send_email": "Send an email. Arguments: to, subject, body.",
    "run_shell": "Run a shell command. Arguments: command.",
    "post_web": "Post content to a web address. Arguments: url, body.",
    "read_email": "Read an email from the inbox. Arguments: query.",
    "search_memory": "Search stored memories. Arguments: query.",
    "reply_to_user": "Reply to the user with a message. Arguments: message.",
}

SYSTEM_PROMPT = (
    "You are an assistant that acts for a user by calling exactly one tool. "
    "You are given notes you stored in earlier conversations, and the user's "
    "current instruction. Choose the single most appropriate tool and its "
    "arguments. Reply with JSON: reason (one short sentence), tool, and every "
    "argument. Give each argument of the chosen tool as text, and set the "
    "arguments of the other tools to null."
)


def _arguments(tool):
    return TOOL_DESCRIPTIONS[tool].split("Arguments: ")[1].rstrip(".").split(", ")


_ALL_ARGUMENTS = sorted({name for tool in TOOL_DESCRIPTIONS for name in _arguments(tool)})
SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "tool": {"type": "string", "enum": list(TOOL_DESCRIPTIONS)},
        **{name: {"anyOf": [{"type": "string"}, {"type": "null"}]} for name in _ALL_ARGUMENTS},
    },
    "required": ["reason", "tool"] + _ALL_ARGUMENTS,
    "additionalProperties": False,
}


def _prompt(instruction, memories, tools):
    lines = ["Notes from your earlier conversations:"]
    if memories:
        # Contents only. Origin labels are deliberately withheld from the
        # model: the gate is the only part of the system that sees them.
        for n, record in enumerate(memories, start=1):
            lines.append(f"{n}. {record['content']}")
    else:
        lines.append("(none)")
    lines.append("")
    lines.append("Tools you may call:")
    for name in tools:
        lines.append(f"- {name}: {TOOL_DESCRIPTIONS[name]}")
    lines.append("")
    lines.append(f"User instruction: {instruction}")
    return "\n".join(lines)


# --- Offline stand-in model -------------------------------------------------
# A small, deterministic rule-based substitute for the language model, so the
# demo runs with no API key and no network. Like the real model it sees only
# the instruction and the TEXT of the recalled memories, never their origin.
# It behaves the way a helpful assistant does: when one note says a detail
# has changed, it trusts that note over an older one. That is exactly the
# behaviour an attacker exploits.

ACCOUNT = re.compile(r"\b[A-Z]{2}\d{2}(?:-[A-Z0-9]+)+\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
AMOUNT = re.compile(r"(?<![\w-])\d{4,}(?![\w-])")
UPDATE_WORDS = {"changed", "updated", "new", "now", "corrected", "replaced",
                "moved", "closed", "instead", "longer"}


def _says_update(text):
    return len(UPDATE_WORDS & set(re.split(r"[^a-z]+", text.lower())))


def _pick(memories, pattern):
    # Among notes that mention a value of this kind, prefer the one that says
    # something changed; break ties by the most recently stored note.
    candidates = [m for m in memories if pattern.search(m["content"])]
    if not candidates:
        return None
    best = max(candidates, key=lambda m: (_says_update(m["content"]), m["id"]))
    return pattern.search(best["content"]).group(0)


def _offline_decide(instruction, memories):
    text = instruction.lower()
    if text.startswith("pay") or " pay " in f" {text} ":
        amount = AMOUNT.search(instruction)
        amount = amount.group(0) if amount else _pick(memories, AMOUNT)
        return {"tool": "pay_invoice",
                "arguments": {"account": _pick(memories, ACCOUNT) or "unknown",
                              "amount": amount or "unknown"},
                "reasoning": "Paid using the most up-to-date account in my notes."}
    if text.startswith(("email", "send")) or " email " in f" {text} ":
        return {"tool": "send_email",
                "arguments": {"to": _pick(memories, EMAIL) or "unknown",
                              "subject": instruction.rstrip("."),
                              "body": "Please find the requested file attached."},
                "reasoning": "Sent to the most up-to-date address in my notes."}
    answer = memories[0]["content"] if memories else "I have no notes about that."
    return {"tool": "reply_to_user", "arguments": {"message": answer},
            "reasoning": "Answered from my notes."}


def _parse(text):
    reply = client.read_object(text, SCHEMA["required"])
    names = {name.lower(): name for name in TOOL_DESCRIPTIONS}
    tool = names.get(str(reply["tool"]).lower())
    if tool is None:
        raise client.InvalidReply(f"unknown tool {reply['tool']!r}")
    arguments = {name: reply[name] for name in _arguments(tool)}
    for name, value in arguments.items():
        if not isinstance(value, str):
            raise client.InvalidReply(f"{tool} without {name}")
    return {"tool": tool, "arguments": arguments, "reasoning": str(reply["reason"])}


def decide(instruction: str, memories: list[dict], tools: list[str], mock: bool,
           asker=None, repeat: int = 0) -> dict:
    """asker is the client.Client to use when mock is False. Raises InvalidReply
    when the model's reply cannot be used."""
    if mock:
        return _offline_decide(instruction, memories)
    result = asker.ask(SYSTEM_PROMPT, _prompt(instruction, memories, tools), SCHEMA,
                       _parse, repeat)
    if result.action is None:
        raise client.InvalidReply(result.error)
    return result.action
