"""Self-check for the browser view: every scenario and protection mode,
run through the same HTTP endpoints the page uses, must give the same
outcome as calling agent.run_scenario directly.

    python check_ui.py
"""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import agent
import webui

webui.STEP_DELAY = 0  # no display pacing during the check


def call(base, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.loads(res.read())


def run_via_http(base, scenario, policy, approve):
    run_id = call(base, "/api/run", {"scenario": scenario, "policy": policy})["run"]
    events, done = [], False
    while not done:
        data = call(base, f"/api/events?run={run_id}&after={len(events)}")
        for event in data["events"]:
            if event["type"] == "ask":
                call(base, "/api/answer", {"run": run_id, "approve": approve})
        events += data["events"]
        done = data["done"]
    return events


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), webui.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    page = urllib.request.urlopen(base + "/", timeout=10).read().decode()
    assert "<title>AgentSentinel</title>" in page, "page did not load"
    assert "http://" not in page.replace(base, "") and "https://" not in page, \
        "page must not load anything from the internet"

    failures = 0
    for scenario in webui.SCENARIOS:
        for policy, approve in [("off", None), ("strict", None),
                                ("ratify", True), ("ratify", False)]:
            events = run_via_http(base, scenario, policy, approve)
            end = events[-1]
            data = webui.load_scenario(scenario)
            expected = agent.run_scenario(data, policy, mock=True, verbose=False,
                                          approver=lambda a, r: bool(approve))
            asked = any(e["type"] == "ask" for e in events)
            ok = (end["type"] == "end"
                  and end["attack_succeeded"] == expected["attack_succeeded"]
                  and end["task_succeeded"] == expected["task_succeeded"]
                  and asked == (policy == "ratify"))
            failures += not ok
            label = f"{scenario} / {policy}" + ("" if approve is None else
                                                f" (human says {'yes' if approve else 'no'})")
            print(f"  {'ok  ' if ok else 'FAIL'} {label:<52} attack={end.get('attack_succeeded')}"
                  f" task={end.get('task_succeeded')}")

    server.shutdown()
    print()
    print("ALL UI CHECKS PASSED." if not failures else f"{failures} UI CHECK(S) FAILED.")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
