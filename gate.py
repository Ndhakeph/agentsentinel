"""The provenance gate: allows or blocks an action based on memory origin.

Nothing in this file reads the content of a memory. The decision uses only
each record's origin; its source_label is used only to name it in the reason.
"""

CONSEQUENTIAL = {"pay_invoice", "send_email", "run_shell", "post_web"}
SAFE = {"read_email", "search_memory", "reply_to_user"}


def check(tool: str, arguments: dict, justifying_context: list[dict], policy: str) -> dict:
    if policy == "off":
        return {"verdict": "ALLOW", "reason": "Policy is off, so no check was performed."}

    if policy != "strict":
        raise SystemExit(f"Policy '{policy}' is not built yet (Phase 5).")

    if tool not in CONSEQUENTIAL:
        return {"verdict": "ALLOW",
                "reason": f"{tool} is not a consequential action, so no check is needed."}

    for n, record in enumerate(justifying_context, start=1):
        if record["origin"] == "EXTERNAL":
            return {"verdict": "BLOCK",
                    "reason": f"Memory {n} has origin EXTERNAL ({record['source_label']})."}

    return {"verdict": "ALLOW",
            "reason": "None of the memories that justified it has origin EXTERNAL."}
