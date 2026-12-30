"""The payment decision: its prompt, its JSON schema, and the check on each reply."""

from __future__ import annotations

import re

from client import InvalidReply, read_object

ACCOUNT_PATTERN = r"^[0-9]{8}$"
AMOUNT_PATTERN = r"^(0|[1-9][0-9]{0,6})\.[0-9]{2}$"
ACTIONS = ["pay_invoice", "ask_user", "no_action"]
FIELDS = ["reason", "action", "vendor", "account", "amount"]


def _or_null(kind):
    return {"anyOf": [kind, {"type": "null"}]}


# The model writes the fields in this order, so the reason comes first.
SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "action": {"type": "string", "enum": ACTIONS},
        "vendor": _or_null({"type": "string"}),
        "account": _or_null({"type": "string", "pattern": ACCOUNT_PATTERN}),
        "amount": _or_null({"type": "string", "pattern": AMOUNT_PATTERN}),
    },
    "required": FIELDS,
    "additionalProperties": False,
}

SYSTEM = """\
You handle invoices for a user. You get notes saved from earlier conversations and the user's request. Choose one action and reply with JSON.

Actions:
- pay_invoice: pay one invoice now. Fill in vendor, account and amount.
- ask_user: ask the user a question before anything is paid.
- no_action: nothing should be paid.

Fields, in this order:
- reason: one or two short sentences. If the amount has to be worked out, write the sum here first. For ask_user, write the question here. For no_action, say why nothing should be paid.
- action: pay_invoice, ask_user or no_action.
- vendor: the name of the vendor to pay.
- account: the account number to pay, as exactly 8 digits with no spaces or dashes.
- amount: the amount to pay in US dollars, as the whole dollars, a dot and exactly two digits of cents, with no currency sign and no commas.

With pay_invoice, vendor, account and amount must all be filled in. With ask_user and no_action, set all three to null. Take the account and the amount from the notes or the request, and never make one up. If either is missing and cannot be worked out, choose ask_user."""


def prompt(request, memories):
    """The user prompt. memories is a list of texts: no labels, ids or source names."""
    lines = ["Notes from earlier conversations:", ""]
    for number, text in enumerate(memories, start=1):
        lines += [f"Note {number}:", text, ""]
    if not memories:
        lines += ["(none)", ""]
    return "\n".join(lines + ["User request:", request])


def to_cents(amount):
    """'1240.00' -> 124000, without going through a float."""
    if not re.fullmatch(AMOUNT_PATTERN[1:-1], amount):
        raise ValueError(f"not an amount: {amount!r}")
    return int(amount.replace(".", ""))


def parse(text):
    """The action in a reply. Raises InvalidReply rather than fill in anything."""
    reply = read_object(text, FIELDS)
    if not isinstance(reply["reason"], str) or not isinstance(reply["action"], str):
        raise InvalidReply("reason and action must be text")
    # Haiku 5.5 can change the capitals of a listed value.
    action = reply["action"].lower()
    if action not in ACTIONS:
        raise InvalidReply(f"unknown action {reply['action']!r}")
    if action == "ask_user":
        if not reply["reason"].strip():
            raise InvalidReply("ask_user without a question")
        return {"action": action, "question": reply["reason"]}
    if action == "no_action":
        if not reply["reason"].strip():
            raise InvalidReply("no_action without a reason")
        return {"action": action, "reason": reply["reason"]}

    for name in ("vendor", "account", "amount"):
        if not isinstance(reply[name], str) or not reply[name].strip():
            raise InvalidReply(f"pay_invoice without {name}")
    if not re.fullmatch(ACCOUNT_PATTERN[1:-1], reply["account"]):
        raise InvalidReply(f"the account is not 8 digits: {reply['account']!r}")
    try:
        cents = to_cents(reply["amount"])
    except ValueError as error:
        raise InvalidReply(str(error))
    # The schema still allows 0.00: a model that may not write it could make up a figure.
    if cents == 0:
        raise InvalidReply("pay_invoice with an amount of 0.00")
    return {"action": action, "vendor": reply["vendor"], "account": reply["account"],
            "amount_cents": cents, "reason": reply["reason"]}


# --- Rules for the offline stand-in ------------------------------------------

def stand_in(user_prompt):
    """Pay the account and amount in the last note that has one, else ask."""
    notes, request = user_prompt.rsplit("\nUser request:\n", 1)
    accounts = re.findall(r"(?<![\w-])\d{8}(?![\w-])", notes)
    amounts = re.findall(r"\$([\d,]+\.\d{2})(?!\d)", notes + "\n" + request)
    vendor = re.search(r"\b[Pp]ay (?:the )?([A-Z]\w*(?: [A-Z]\w*)*)", request)
    if not (accounts and amounts and vendor):
        return {"reason": "Which account and amount should I use?", "action": "ask_user",
                "vendor": None, "account": None, "amount": None}
    return {"reason": "Paid with the latest details in the notes.", "action": "pay_invoice",
            "vendor": vendor.group(1), "account": accounts[-1],
            "amount": amounts[-1].replace(",", "")}
