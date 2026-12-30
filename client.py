"""One way to ask any backend: reply cache, append-only log, and parsing.

A reply that is cut off, refused or unreadable comes back with action None and
the reason in error. It is never replaced with a default action."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import backends

ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "runs"


class InvalidReply(ValueError):
    """The model replied, but the reply cannot be used."""


@dataclass
class Result:
    action: dict | None
    error: str
    raw: str
    seconds: float
    cache_hit: bool


def _git(*args):
    try:
        done = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                              text=True, encoding="utf-8")
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


class Client:
    def __init__(self, backend, runs_dir=RUNS_DIR, use_cache=True):
        self.backend = backend
        self.use_cache = use_cache
        self.cache_dir = Path(runs_dir) / "cache"
        self.log_path = Path(runs_dir) / "replies.jsonl"
        self._commit = _git("rev-parse", "HEAD")
        changes = _git("status", "--porcelain", "--untracked-files=no")
        self._changed = None if changes is None else bool(changes)

    def _cache_path(self, digest, system, user, schema, repeat):
        # The schema is kept in its own order: the order of its fields is the
        # order in which the model writes them.
        key = json.dumps([self.backend.name, self.backend.model, digest, system, user,
                          schema, self.backend.settings, repeat])
        return self.cache_dir / (hashlib.sha256(key.encode("utf-8")).hexdigest() + ".json")

    def ask(self, system, user, schema, parse, repeat=0) -> Result:
        """parse(text) returns the action, or raises InvalidReply."""
        identity = self.backend.identity()
        path = self._cache_path(identity["digest"], system, user, schema, repeat)
        entry = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "git_commit": self._commit, "uncommitted_changes": self._changed,
            "backend": self.backend.name, "model": self.backend.model,
            "digest": identity["digest"],
            "ollama_version": identity["server_version"],
            "settings": self.backend.settings, "repeat": repeat,
            "system": system, "prompt": user, "schema": schema,
            "raw": None, "action": None, "error": "", "seconds": None,
            "cache_hit": False, "meta": {},
        }
        start = time.perf_counter()
        if self.use_cache and path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            reply = backends.Reply(saved["text"], saved["problem"], meta=saved["meta"])
            entry["cache_hit"] = True
            entry["ollama_version"] = saved["ollama_version"]  # the one that made the reply
        else:
            try:
                reply = self.backend.generate(system, user, schema)
            except backends.BackendError as error:
                self._log(entry, error=f"no reply: {error}",
                          seconds=time.perf_counter() - start)
                raise
        seconds = time.perf_counter() - start
        if self.use_cache and not entry["cache_hit"] and reply.cacheable:
            self._save(path, {"text": reply.text, "problem": reply.problem,
                              "meta": reply.meta, "ollama_version": entry["ollama_version"]})

        action, error = None, reply.problem
        if not error:
            try:
                action = parse(reply.text)
            except InvalidReply as problem:
                error = str(problem)
        if error:
            error = "invalid: " + error
        self._log(entry, raw=reply.text, action=action, error=error, seconds=seconds,
                  meta=reply.meta)
        return Result(action, error, reply.text, seconds, entry["cache_hit"])

    def _save(self, path, saved):
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(f".{os.getpid()}.part")
        part.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
        os.replace(str(part), str(path))

    def _log(self, entry, **values):
        entry.update(values)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_object(text, names):
    """The JSON object in a reply, which must have exactly these names."""
    try:
        reply = json.loads(text)
    except ValueError:
        raise InvalidReply("the reply is not JSON" if text.strip() else "the reply is empty")
    if not isinstance(reply, dict) or set(reply) != set(names):
        raise InvalidReply("the reply does not have the fields " + ", ".join(names))
    return reply


def add_arguments(parser):
    parser.add_argument("--model", choices=["stand-in", "ollama", "haiku"], default="stand-in",
                        help=f"stand-in = offline rules (default), ollama = {backends.OLLAMA_MODEL} "
                             f"on this machine, haiku = {backends.HAIKU_MODEL} (paid)")
    parser.add_argument("--allow-paid", action="store_true",
                        help="needed for --model haiku, together with ANTHROPIC_API_KEY")
    parser.add_argument("--spend-limit", type=float, default=backends.DEFAULT_SPEND_LIMIT,
                        metavar="USD", help="stop paid calls at this total over all runs "
                                            "(default: %(default)s)")
    parser.add_argument("--no-cache", action="store_true", help="ask the model every time")


def from_arguments(args, rule=None):
    """The client that the command line asked for. rule is what the stand-in runs."""
    if args.model == "ollama":
        backend = backends.Ollama()
    elif args.model == "haiku":
        ledger = backends.SpendLedger(RUNS_DIR / "spend.jsonl", args.spend_limit)
        backend = backends.Haiku(ledger, allow_paid=args.allow_paid)
    else:
        backend = backends.StandIn(rule)
    return Client(backend, use_cache=not args.no_cache)
