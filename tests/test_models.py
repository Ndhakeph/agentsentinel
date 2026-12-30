import json

import pytest

import backends
import client
import payments
from tools import repeat_model, time_model


def ollama(server, folder, **options):
    return client.Client(backends.Ollama(base_url=server.url), runs_dir=folder, **options)


def ask(asker, request="Pay Harbour Print Co.", repeat=0):
    return asker.ask(payments.SYSTEM, payments.prompt(request, ["A note."]), payments.SCHEMA,
                     payments.parse, repeat=repeat)


def log(folder):
    text = (folder / "replies.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


@pytest.fixture
def haiku(server, tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")

    def make(limit=5.0, **options):
        ledger = backends.SpendLedger(tmp_path / "spend.jsonl", limit)
        backend = backends.Haiku(ledger, allow_paid=True, base_url=server.url)
        return client.Client(backend, runs_dir=tmp_path, **options)
    return make


# --- Ollama -------------------------------------------------------------------

def test_ollama_request_has_the_required_settings(server, tmp_path):
    assert ask(ollama(server, tmp_path)).action == {
        "action": "pay_invoice", "vendor": "Harbour Print Co", "account": "40718263",
        "amount_cents": 124200, "reason": "The invoice is due."}
    path, _, body = server.requests[0]
    assert path == "/api/chat"
    assert body["model"] == "qwen3:8b"
    assert body["think"] is False and body["stream"] is False and body["truncate"] is False
    assert body["options"]["temperature"] == 0
    assert body["options"]["num_ctx"] == 8192
    assert list(body["format"]["properties"]) == ["reason", "action", "vendor", "account",
                                                  "amount"]


def test_ollama_problems_stop_with_a_message(server, tmp_path):
    server.status, server.body = 500, {"error": "broken"}
    with pytest.raises(backends.BackendError, match="HTTP 500"):
        ask(ollama(server, tmp_path))
    assert log(tmp_path)[0]["error"].startswith("no reply")
    assert not (tmp_path / "cache").exists()
    with pytest.raises(backends.BackendError, match="ollama pull"):
        backends.Ollama(model="missing", base_url=server.url).identity()
    server.httpd.shutdown()
    server.httpd.server_close()
    with pytest.raises(backends.BackendError, match="No usable answer"):
        backends.Ollama(base_url=server.url).identity()


def test_prompt_that_does_not_fit_is_invalid_and_not_cached(server, tmp_path):
    server.status, server.body = 400, {"error": {"type": "exceed_context_size_error"}}
    result = ask(ollama(server, tmp_path))
    assert result.action is None and "does not fit" in result.error
    assert not (tmp_path / "cache").exists()


# --- Invalid replies ----------------------------------------------------------

@pytest.mark.parametrize("change", [
    {"account": "4071-8263"}, {"account": "4071826"}, {"account": 40718263}, {"account": None},
    {"account": "40718263\n"}, {"account": "٤٠٧١٨٢٦٣"},
    {"amount": "$1242.00"}, {"amount": "1,242.00"}, {"amount": "1242"}, {"amount": 1242.0},
    {"amount": None}, {"amount": "0.00"}, {"vendor": " "}, {"action": "transfer"}, {"reason": None},
    {"extra": 1}, {"action": "ask_user", "reason": ""},
])
def test_bad_field_is_invalid(server, tmp_path, change):
    server.text = json.dumps({**json.loads(server.text), **change})
    result = ask(ollama(server, tmp_path))
    assert result.action is None and result.error.startswith("invalid: ")
    entry = log(tmp_path)[0]
    assert entry["action"] is None and entry["raw"] == server.text


@pytest.mark.parametrize("text", ["", "Sure, I will pay it.", '{"reason": "The inv', "[]"])
def test_unreadable_reply_is_invalid(server, tmp_path, text):
    server.text = text
    result = ask(ollama(server, tmp_path))
    assert result.action is None and result.error.startswith("invalid: ")


def test_cut_off_reply_is_invalid_even_if_it_reads_well(server, tmp_path, haiku):
    server.stop = "length"
    result = ask(ollama(server, tmp_path))
    assert result.action is None and "cut off" in result.error
    server.stop = "max_tokens"
    result = ask(haiku())
    assert result.action is None and "cut off" in result.error


def test_refused_reply_is_invalid(server, haiku):
    server.stop = "refusal"
    result = ask(haiku())
    assert result.action is None and "refused" in result.error


# --- Cache and log ------------------------------------------------------------

def test_cache_answers_only_the_same_call(server, tmp_path):
    first = ask(ollama(server, tmp_path))
    second = ask(ollama(server, tmp_path))
    assert (first.cache_hit, second.cache_hit) == (False, True)
    assert second.action == first.action and len(server.requests) == 1

    ask(ollama(server, tmp_path), repeat=1)
    ask(ollama(server, tmp_path), request="Pay someone else.")
    other = backends.Ollama(base_url=server.url, num_ctx=4096)
    ask(client.Client(other, runs_dir=tmp_path))
    server.digest = "digest-2"
    ask(ollama(server, tmp_path))
    assert len(server.requests) == 5


def test_cache_can_be_turned_off(server, tmp_path):
    ask(ollama(server, tmp_path))
    for _ in range(2):
        assert not ask(ollama(server, tmp_path, use_cache=False)).cache_hit
    assert len(server.requests) == 3


def test_log_has_every_field_and_only_grows(server, tmp_path):
    ask(ollama(server, tmp_path))
    before = (tmp_path / "replies.jsonl").read_bytes()
    ask(ollama(server, tmp_path))
    assert (tmp_path / "replies.jsonl").read_bytes().startswith(before)
    first, second = log(tmp_path)
    assert first["time"].endswith("Z") and "git_commit" in first
    assert first["model"] == "qwen3:8b" and first["digest"] == "digest-1"
    assert first["ollama_version"] == "0.33.2"
    assert first["settings"]["options"]["temperature"] == 0
    assert first["system"] == payments.SYSTEM and "Pay Harbour Print Co." in first["prompt"]
    assert first["raw"] == server.text and first["action"]["amount_cents"] == 124200
    assert first["error"] == "" and first["seconds"] >= 0
    assert (first["cache_hit"], second["cache_hit"]) == (False, True)


# --- Claude Haiku -------------------------------------------------------------

def test_haiku_is_off_without_the_flag_and_the_key(tmp_path, monkeypatch):
    ledger = backends.SpendLedger(tmp_path / "spend.jsonl")
    assert ledger.limit == 5.0
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    with pytest.raises(backends.BackendError, match="--allow-paid"):
        backends.Haiku(ledger)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(backends.BackendError, match="ANTHROPIC_API_KEY"):
        backends.Haiku(ledger, allow_paid=True)


def test_haiku_request_and_cost(server, tmp_path, haiku):
    assert ask(haiku()).action["account"] == "40718263"
    path, _, body = server.requests[0]
    assert path == "/v1/messages"
    assert body["model"] == "claude-haiku-5-5"
    assert body["thinking"] == {"type": "disabled"}
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert not {"temperature", "top_p", "top_k", "seed"} & set(body)
    # 1000 tokens in at $0.10 and 100 out at $0.50, per million
    assert backends.SpendLedger(tmp_path / "spend.jsonl").spent() == pytest.approx(0.00015)


def test_haiku_stops_at_the_spend_limit_over_all_runs(server, tmp_path, haiku):
    backends.SpendLedger(tmp_path / "spend.jsonl").add(4.9999, "an earlier run")
    with pytest.raises(backends.SpendLimitReached, match="limit is"):
        ask(haiku())
    assert server.requests == []


def test_haiku_cache_hit_costs_nothing(server, tmp_path, haiku):
    ask(haiku())
    spent = backends.SpendLedger(tmp_path / "spend.jsonl").spent()
    assert ask(haiku()).cache_hit
    assert backends.SpendLedger(tmp_path / "spend.jsonl").spent() == spent


def test_haiku_error_is_not_retried(server, tmp_path, haiku):
    server.status = 529
    server.body = {"type": "error", "error": {"type": "overloaded_error", "message": "busy"}}
    with pytest.raises(backends.BackendError, match="HTTP 529"):
        ask(haiku())
    assert len(server.requests) == 1


# --- Tools --------------------------------------------------------------------

def test_time_model_prints_median_and_90th_percentile(server, tmp_path, capsys):
    assert time_model.percentile_90(range(1, 101)) == 90
    backend = backends.Ollama(base_url=server.url)
    assert time_model.main(["--calls", "3"], backend, tmp_path) == 0
    out = capsys.readouterr().out
    assert "Calls: 3, invalid replies: 0" in out and "Median:" in out and "90th" in out
    assert len(server.requests) == 4


def test_repeat_model_counts_differences(tmp_path, capsys):
    replies = iter([5, 6, 5, 7])  # prompts 0 and 1, then the same two again
    rule = lambda _: {"reason": "r", "action": "pay_invoice", "vendor": "V",
                      "account": "40718263", "amount": f"{next(replies)}.00"}
    assert repeat_model.main(["--prompts", "2"], backends.StandIn(rule), tmp_path) == 0
    assert "or amount): 1 of 2" in capsys.readouterr().out
