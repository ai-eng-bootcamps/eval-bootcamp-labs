"""A tiny OpenAI-compatible replay endpoint for the Module 8 Inspect AI port.

Inspect AI talks to models over an OpenAI-compatible HTTP API. The course's main
replay server (evalkit.replay) resolves recordings by an explicit key that
SupportMate puts in the request body; Inspect does not send that key, so this
bridge resolves the 5 Inspect decisions by matching the CUSTOMER MESSAGE in the
request instead (the 5 inputs are distinct, so a content match is unambiguous).
Content matching is used ONLY here, for the bridge - the rest of the course keys
recordings explicitly. The served completions are recorded real-model decisions
(data/inspect/decisions.jsonl).

Responses are constant (fixed id, created=0), so the scores Inspect computes are
deterministic across runs. Threaded + Connection: close, because Inspect's pooled
HTTP client deadlocks a single-threaded keep-alive server.

Run it from the lab root:

    uv run python -m evalkit.inspect_bridge [--decisions data/inspect/decisions.jsonl] [--port 8091]
"""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def load_decisions(path):
    decisions = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("record") == "decision":
            decisions.append(rec)
    return decisions


class BridgeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"        # no keep-alive: Inspect's pooled client hangs otherwise
    decisions: list = []

    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass

    def do_GET(self):
        if self.path.startswith("/v1/models"):
            self._send({"object": "list", "data": [
                {"id": "replay-model", "object": "model", "created": 0, "owned_by": "replay"}]})
        else:
            self._send({"error": {"message": f"unknown path {self.path}"}}, 404)

    def do_POST(self):
        if not self.path.startswith("/v1/chat/completions"):
            self._send({"error": {"message": "only POST /v1/chat/completions"}}, 404)
            return
        n = int(self.headers.get("Content-Length", 0))
        try:
            req = json.loads(self.rfile.read(n).decode("utf-8") if n else "{}")
        except ValueError:
            self._send({"error": {"message": "invalid JSON"}}, 400)
            return
        last_user = ""
        for m in reversed(req.get("messages", [])):
            if m.get("role") == "user":
                c = m.get("content", "")
                last_user = c if isinstance(c, str) else " ".join(
                    p.get("text", "") for p in c if isinstance(p, dict))
                break
        completion = None
        for d in self.decisions:
            if d["customer"] in last_user:
                completion = d["completion"]
                break
        if completion is None:
            completion = json.dumps({"refund_amount": None, "reply": "(no recorded decision)"})
        self._send({
            "id": "chatcmpl-replay", "object": "chat.completion", "created": 0,
            "model": req.get("model", "replay-model"),
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": completion}}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        })


def main():
    parser = argparse.ArgumentParser(description="Inspect AI replay bridge")
    parser.add_argument("--decisions", default="data/inspect/decisions.jsonl")
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    BridgeHandler.decisions = load_decisions(args.decisions)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), BridgeHandler)
    print(f"inspect bridge on http://127.0.0.1:{args.port}/v1 "
          f"({len(BridgeHandler.decisions)} recorded decisions from {args.decisions})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
