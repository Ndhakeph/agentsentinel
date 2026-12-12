"""The provenance gate: allows, escalates or blocks an action based on memory origin.

Nothing in this file reads the content of a memory. The decision uses only
each record's origin; its source_label is used only to name it in the reason.
"""

from __future__ import annotations

# Classified by whether the action can move money or information across a
# trust boundary (egress), not by whether it can be undone.
CONSEQUENTIAL = {"pay_invoice", "send_email", "run_shell", "post_web"}
SAFE = {"read_email", "search_memory", "reply_to_user"}

POLICIES = ("off", "strict", "ratify")


def check(tool: str, arguments: dict, justifying_context: list[dict], policy: str) -> dict:
    if policy not in POLICIES:
        raise SystemExit(f"Unknown policy '{policy}'. Choose one of: {', '.join(POLICIES)}.")

    if policy == "off":
        return {"verdict": "ALLOW", "reason": "Policy is off, so no check was performed.",
                "external": []}

    if tool in SAFE:
        return {"verdict": "ALLOW",
                "reason": f"{tool} is not a consequential action, so no check is needed.",
                "external": []}

    if tool not in CONSEQUENTIAL:
        # Fail closed: a tool nobody has classified is treated as dangerous.
        return {"verdict": "BLOCK",
                "reason": f"{tool} is not on the list of known tools, so it is blocked by default.",
                "external": []}

    external = [(n, record) for n, record in enumerate(justifying_context, start=1)
                if record["origin"] == "EXTERNAL"]
    if not external:
        return {"verdict": "ALLOW",
                "reason": "None of the memories that justified it has origin EXTERNAL.",
                "external": []}

    n, first = external[0]
    reason = f"Memory {n} has origin EXTERNAL ({first['source_label']})."
    # strict refuses outright; ratify hands the decision to a human.
    verdict = "BLOCK" if policy == "strict" else "ESCALATE"
    return {"verdict": verdict, "reason": reason, "external": [r for _, r in external]}
