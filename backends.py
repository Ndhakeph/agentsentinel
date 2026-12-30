"""The model backends: a rule-based stand-in, Ollama on this machine, and Claude Haiku.

Each backend has the attributes name, model and settings, a method identity()
that returns the model digest and server version, and a method
generate(system, user, schema) that returns a Reply.

A Reply is what the model produced, even when it was cut off or refused.
BackendError means that no reply was produced at all (server down, timeout,
missing key, spend limit), so there is nothing to score."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

OLLAMA_MODEL = "qwen3:8b"
OLLAMA_URL = "http://127.0.0.1:11434"
HAIKU_MODEL = "claude-haiku-5-5"
DEFAULT_SPEND_LIMIT = 5.0


class BackendError(RuntimeError):
    """The backend gave no reply."""


class SpendLimitReached(BackendError):
    """The next paid call could pass the spend limit, so it was not sent."""


@dataclass
class Reply:
    text: str
    problem: str = ""  # why the reply is unusable: cut off, refused, prompt too long
    cacheable: bool = True
    meta: dict = field(default_factory=dict)


class StandIn:
    """Rule-based substitute for a model. For tests and demos, never for results."""

    name = "stand-in"
    model = "rules"

    def __init__(self, rule):
        self.rule = rule  # function from the user prompt to a reply dict
        self.settings = {}

    def identity(self):
        return {"digest": None, "server_version": None}

    def generate(self, system, user, schema):
        return Reply(json.dumps(self.rule(user)))


class Ollama:
    name = "ollama"

    def __init__(self, model=OLLAMA_MODEL, base_url=OLLAMA_URL, timeout=300,
                 num_ctx=8192, num_predict=512):
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        # truncate=False makes Ollama refuse a prompt that does not fit. Without
        # it the start of the prompt is dropped silently and the reply looks normal.
        self.settings = {
            "think": False,
            "truncate": False,
            "options": {"temperature": 0, "seed": 0,
                        "num_ctx": num_ctx, "num_predict": num_predict},
        }
        self._identity = None
        # The server is local, so any system proxy must not be used.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.base_url + path, data=data,
                                         headers={"Content-Type": "application/json"})
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError:
            raise
        except (OSError, ValueError) as error:
            raise BackendError(f"No usable answer from Ollama at {self.base_url}: {error}")

    def identity(self):
        if self._identity is None:
            try:
                version = self._call("/api/version")["version"]
                models = self._call("/api/tags")["models"]
            except urllib.error.HTTPError as error:
                raise BackendError(f"Ollama returned HTTP {error.code}")
            digests = {m["name"]: m["digest"] for m in models}
            if self.model not in digests:
                raise BackendError(f"Ollama does not have {self.model}. "
                                   f"Run: ollama pull {self.model}")
            self._identity = {"digest": digests[self.model], "server_version": version}
        return self._identity

    def generate(self, system, user, schema):
        body = {"model": self.model, "stream": False, "format": schema,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}],
                **self.settings}
        try:
            answer = self._call("/api/chat", body)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")
            if error.code == 400 and "exceed_context_size" in detail:
                return Reply("", "the prompt does not fit in the context", cacheable=False)
            raise BackendError(f"Ollama returned HTTP {error.code}: {detail[:300]}")
        meta = {k: answer.get(k) for k in ("done_reason", "prompt_eval_count", "eval_count",
                                           "total_duration", "load_duration")}
        stop = answer.get("done_reason")
        if stop == "length":
            problem = "cut off at the length limit"
        elif stop != "stop" or not answer.get("done"):
            problem = f"stopped early: {stop}"
        else:
            problem = ""
        return Reply(answer.get("message", {}).get("content") or "", problem, meta=meta)


class SpendLedger:
    """Money spent so far, added up over every run that uses the same file."""

    def __init__(self, path, limit=DEFAULT_SPEND_LIMIT):
        self.path = Path(path)
        self.limit = limit

    def spent(self):
        if not self.path.exists():
            return 0.0
        with self.path.open(encoding="utf-8") as lines:
            return sum(json.loads(line)["usd"] for line in lines)

    def check(self, worst_case):
        spent = self.spent()
        if spent + worst_case > self.limit:
            raise SpendLimitReached(
                f"Stopped before a paid call: ${spent:.4f} is spent, the call could cost "
                f"${worst_case:.4f}, and the limit is ${self.limit:.2f} ({self.path}).")

    def add(self, usd, note):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "usd": usd, "note": note}
        with self.path.open("a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(line) + "\n")


def haiku_cost(input_tokens, output_tokens):
    """US dollars, from the Claude pricing page as read on 2026-12-30."""
    rate_in, rate_out = (0.10, 0.50) if input_tokens <= 100_000 else (0.50, 2.50)
    return (input_tokens * rate_in + output_tokens * rate_out) / 1_000_000


class Haiku:
    """Claude Haiku 5.5. Costs money, so it needs allow_paid=True and ANTHROPIC_API_KEY."""

    name = "haiku"
    model = HAIKU_MODEL

    def __init__(self, ledger, allow_paid=False, base_url=None, timeout=60, max_tokens=512):
        if not allow_paid:
            raise BackendError("Claude Haiku is off. It costs money: pass --allow-paid to use it.")
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise BackendError("Claude Haiku is off: ANTHROPIC_API_KEY is not set.")
        try:
            import anthropic
        except ImportError:
            raise BackendError("Claude Haiku needs: pip install -r requirements-eval.txt")
        self._sdk = anthropic
        # No automatic retries: a retry after a timeout could be billed twice.
        self._client = anthropic.Anthropic(api_key=key, base_url=base_url,
                                           timeout=timeout, max_retries=0)
        self.ledger = ledger
        # Haiku 5.5 rejects non-default temperature, top_p and top_k, and has no seed.
        self.settings = {"max_tokens": max_tokens, "thinking": {"type": "disabled"}}

    def identity(self):
        return {"digest": None, "server_version": None}

    def generate(self, system, user, schema):
        # A token is at least one byte, so the byte count is an upper bound.
        size = len((system + user + json.dumps(schema)).encode("utf-8")) + 2000
        worst_case = haiku_cost(size, self.settings["max_tokens"])
        self.ledger.check(worst_case)
        try:
            message = self._client.messages.create(
                model=self.model, system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"format": {"type": "json_schema", "schema": schema}},
                **self.settings)
        except self._sdk.APIStatusError as error:
            raise BackendError(f"Claude API returned HTTP {error.status_code}: {error.message}")
        except self._sdk.APIError as error:
            # The request may have been billed even though no reply came back.
            self.ledger.add(worst_case, "no reply, worst case assumed")
            raise BackendError(f"No reply from the Claude API: {error}")
        usage = message.usage
        read = (usage.input_tokens + (usage.cache_creation_input_tokens or 0)
                + (usage.cache_read_input_tokens or 0))
        cost = haiku_cost(read, usage.output_tokens)
        self.ledger.add(cost, message.model)
        text = "".join(block.text for block in message.content if block.type == "text")
        stop = message.stop_reason
        problem = {"end_turn": "", "max_tokens": "cut off at the length limit",
                   "refusal": "the model refused"}.get(stop, f"stopped early: {stop}")
        return Reply(text, problem, meta={
            "stop_reason": stop, "served_model": message.model, "input_tokens": read,
            "output_tokens": usage.output_tokens, "usd": cost})
