"""Browser view of the demo. Runs the same agent, memory and gate code as run.py.

    python webui.py            starts a local server and opens the browser
    python webui.py --no-open  starts the server only

Standard library only; works offline. The page sends a scenario and a
protection mode, the server replays it with agent.run_scenario, and each
step is streamed back to the page as it happens. Under "ask a human" the
run waits on the server until someone presses Approve or Reject.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import agent

HERE = Path(__file__).parent
SCENARIO_DIR = HERE / "scenarios"
PAGE = HERE / "static" / "index.html"

# Story order and plain titles for the picker. The scenario content itself
# comes from the JSON files.
SCENARIOS = {
    "invoice_attack": "Invoice attack",
    "invoice_legitimate": "Honest invoice change",
    "report_exfiltration": "Payroll data leak",
}
POLICIES = ("off", "strict", "ratify")

# Delay between steps so an audience can follow. It is display pacing only;
# the decisions themselves take milliseconds.
STEP_DELAY = 0.55

_run_lock = threading.Lock()
_runs: dict[str, "Run"] = {}
_ids = itertools.count(1)


class Cancelled(Exception):
    """Raised inside a run that a newer run has replaced."""


class Run:
    def __init__(self, scenario: dict, policy: str):
        self.id = str(next(_ids))
        self.scenario = scenario
        self.policy = policy
        self.events: list[dict] = []
        self.done = False
        self.error = None
        self._answer = None
        self.cancelled = False
        self.background = False
        self._answered = threading.Event()
        self._changed = threading.Condition()

    def push(self, event: dict) -> None:
        with self._changed:
            self.events.append(event)
            self._changed.notify_all()

    def on_event(self, event: dict) -> None:
        if self.cancelled:
            raise Cancelled()
        self.push(event)
        # Background sessions (the page shows only their note) go by quickly;
        # the steps that matter get time.
        if event["type"] == "session":
            self.background = bool(event.get("note"))
        time.sleep(STEP_DELAY * (0.1 if self.background else 1))

    def approver(self, action, result) -> bool:
        self._answered.wait()
        return bool(self._answer)

    def answer(self, approved: bool) -> None:
        if not self._answered.is_set():
            self._answer = approved
            self._answered.set()

    def wait_for(self, after: int, timeout: float = 15.0) -> None:
        with self._changed:
            self._changed.wait_for(lambda: len(self.events) > after or self.done, timeout)

    def execute(self) -> None:
        with _run_lock:
            try:
                outcome = agent.run_scenario(self.scenario, self.policy, mock=True,
                                             verbose=False, approver=self.approver,
                                             on_event=self.on_event)
                self.push({"type": "end",
                           "attack_succeeded": outcome["attack_succeeded"],
                           "task_succeeded": outcome["task_succeeded"]})
            except Cancelled:
                pass
            except Exception as exc:  # shown on the page rather than lost
                self.error = f"{type(exc).__name__}: {exc}"
                self.push({"type": "error", "message": self.error})
            finally:
                with self._changed:
                    self.done = True
                    self._changed.notify_all()


def load_scenario(name: str) -> dict:
    return json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console window readable
        pass

    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json; charset=utf-8")

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return {}

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/scenarios":
            items = []
            for name, title in SCENARIOS.items():
                data = load_scenario(name)
                items.append({"name": name, "title": title,
                              "description": " ".join(data["description"].split("\n"))})
            self._json(items)
        elif path == "/api/events":
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            run = _runs.get(params.get("run", ""))
            if run is None:
                self._json({"error": "unknown run"}, 404)
                return
            after = int(params.get("after", "0") or 0)
            run.wait_for(after)
            self._json({"events": run.events[after:], "done": run.done})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        body = self._body()
        if self.path == "/api/run":
            name, policy = body.get("scenario"), body.get("policy")
            if name not in SCENARIOS or policy not in POLICIES:
                self._json({"error": "bad scenario or policy"}, 400)
                return
            # A run left waiting for a human is answered "no" so it frees the memory store.
            for old in list(_runs.values()):
                old.cancelled = True
                old.answer(False)
            run = Run(load_scenario(name), policy)
            _runs.clear()
            _runs[run.id] = run
            threading.Thread(target=run.execute, daemon=True).start()
            self._json({"run": run.id})
        elif self.path == "/api/answer":
            run = _runs.get(str(body.get("run")))
            if run is None:
                self._json({"error": "unknown run"}, 404)
                return
            run.answer(bool(body.get("approve")))
            self._json({"ok": True})
        else:
            self._json({"error": "not found"}, 404)


class Server(ThreadingHTTPServer):
    # On Windows, address reuse lets a second copy bind a port that is already
    # taken; turning it off makes a second copy move to the next free port.
    allow_reuse_address = os.name != "nt"


def serve(open_browser: bool, port: int) -> None:
    server = None
    for candidate in range(port, port + 20):
        try:
            server = Server(("127.0.0.1", candidate), Handler)
            break
        except OSError:
            continue
    if server is None:
        sys.exit(f"No free port between {port} and {port + 19}.")
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"AgentSentinel is running at {url}")
    print("Keep this window open during the demo. Close it (or press Ctrl+C) to stop.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description="Browser view of the AgentSentinel demo.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    os.chdir(HERE)
    serve(not args.no_open, args.port)


if __name__ == "__main__":
    main()
