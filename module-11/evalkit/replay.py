"""The evalkit replay server: an OpenAI-compatible /v1/chat/completions
endpoint that serves recorded real-model completions from the fixture store,
resolved by explicit key. No model calls, no third-party dependencies,
byte-identical responses for every student.

The key is carried in the request body's extra "evalkit" field (SupportMate
sends it on every call): {prompt_version, app_version, conversation_id, turn,
run_index}, combined with the request's "model". Real endpoints ignore that
extra field, so the same app code runs unchanged in every mode.

New in the Module 2 copy (tracing needs both):

- Recorded usage is returned in the standard OpenAI response shape
  (prompt_tokens / completion_tokens / total_tokens), so clients that read
  `response.usage` work identically against this server and a real endpoint.
- Each response carries an extra top-level "evalkit" field with the record's
  recorded "latency_ms" and "ts", when the pack has them. Real endpoints
  never send this field; the instrumented app uses it, in replay mode only,
  to give trace spans the recorded latency as their duration. Per the pack's
  provenance record, those token counts are ESTIMATES and latencies are
  SIMULATED - the labels travel with the pack, and any use of these values
  must keep them.

Run it from the lab root:

    uv run python -m evalkit.replay [--fixtures data/fixtures] [--port 8090]
"""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from evalkit.store import FixtureStore


class ReplayHandler(BaseHTTPRequestHandler):
    store: FixtureStore

    def log_message(self, fmt, *args):  # keep terminal output quiet and stable
        pass

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "recorded_completions": len(self.store.records)})
        else:
            self._send(404, {"error": {"message": f"unknown path {self.path}"}})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._send(404, {"error": {"message": "the replay server only implements POST /v1/chat/completions"}})
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except (ValueError, TypeError):
            self._send(400, {"error": {"message": "request body is not valid JSON"}})
            return
        meta = body.get("evalkit") or {}
        key = {
            "model": body.get("model"),
            "prompt_version": meta.get("prompt_version", "v1"),
            "app_version": meta.get("app_version", "v1"),
            "conversation_id": meta.get("conversation_id"),
            "turn": meta.get("turn", 1),
            "run_index": meta.get("run_index", 0),
        }
        try:
            rec = self.store.get(**key)
        except KeyError as e:
            self._send(404, {"error": {"message": str(e), "type": "fixture_not_found"}})
            return

        usage = None
        if rec.get("usage"):
            usage = {
                "prompt_tokens": rec["usage"]["input_tokens"],
                "completion_tokens": rec["usage"]["output_tokens"],
                "total_tokens": rec["usage"]["input_tokens"] + rec["usage"]["output_tokens"],
            }
        extra = {k: rec[k] for k in ("latency_ms", "ts") if rec.get(k) is not None}
        payload = {
            "id": f"replay-{key['conversation_id']}-{key['turn']}-{key['run_index']}",
            "object": "chat.completion",
            "created": 0,  # constant: replay responses are deterministic
            "model": rec["key"]["model"],
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": rec["completion"]},
                "finish_reason": "stop",
            }],
            "usage": usage,
        }
        if extra:
            payload["evalkit"] = extra
        self._send(200, payload)

    def _send(self, code: int, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    parser = argparse.ArgumentParser(description="evalkit replay server")
    parser.add_argument("--fixtures", default="data/fixtures", help="fixture pack directory")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()

    ReplayHandler.store = FixtureStore(args.fixtures)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), ReplayHandler)
    print(f"evalkit replay server on http://127.0.0.1:{args.port}/v1 "
          f"({len(ReplayHandler.store.records)} recorded completions from {args.fixtures})",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
