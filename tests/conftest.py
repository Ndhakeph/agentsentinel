import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import backends

PAY = {"reason": "The invoice is due.", "action": "pay_invoice", "vendor": "Harbour Print Co",
       "account": "40718263", "amount": "1242.00"}


class FakeServer:
    """Answers like Ollama and like the Claude API, on a free local port."""

    def __init__(self):
        self.requests = []  # (path, headers, body) of every model call
        self.tags = 0
        self.digest = "digest-1"
        self.status = 200
        self.text = json.dumps(PAY)
        self.stop = None  # None = the normal stop reason
        self.body = None  # a full reply that replaces the usual one
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, status, body):
                data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/api/version":
                    self.send(200, {"version": "0.33.2"})
                else:
                    fake.tags += 1
                    self.send(200, {"models": [{"name": backends.OLLAMA_MODEL,
                                                "digest": fake.digest}]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append((self.path, dict(self.headers), body))
                if fake.body is not None:
                    self.send(fake.status, fake.body)
                elif self.path == "/api/chat":
                    self.send(200, {"message": {"role": "assistant", "content": fake.text},
                                    "done": True, "done_reason": fake.stop or "stop",
                                    "prompt_eval_count": 300, "eval_count": 40})
                else:
                    self.send(200, {"id": "msg_1", "type": "message", "role": "assistant",
                                    "model": backends.HAIKU_MODEL,
                                    "content": [{"type": "text", "text": fake.text}],
                                    "stop_reason": fake.stop or "end_turn",
                                    "stop_sequence": None,
                                    "usage": {"input_tokens": 1000, "output_tokens": 100}})

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, args=(0.01,),
                         daemon=True).start()


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.httpd.shutdown()
    fake.httpd.server_close()
