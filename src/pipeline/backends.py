"""Model backends. Inference never leaves localhost.

Each backend sets `last_call` after complete(): what the server reported for that call (served model, finish
reason, token usage, whether reasoning text came back). The pipeline adds it to the item's internal record.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class ReplayBackend:
    """Serves recorded raw model outputs keyed by item_id. Used by `make check`; loads no model."""

    def __init__(self, recording: str | Path):
        data = json.loads(Path(recording).read_text(encoding="utf-8"))
        self.meta = data["meta"]
        self.responses: dict[str, Optional[str]] = data["responses"]
        self.last_call: dict = {}

    def complete(self, item_id: str, messages: list[dict]) -> Optional[str]:
        if item_id not in self.responses:
            raise KeyError(f"no recorded response for {item_id}")
        self.last_call = {"backend": "replay"}
        return self.responses[item_id]


class LlamaServerBackend:
    """OpenAI-compatible llama-server on localhost (llama.cpp `llama-server`).

    With `schema`, output is constrained by llama.cpp's JSON-Schema grammar (response_format json_schema)."""

    def __init__(self, url: str, decoding: dict, timeout: float = 300, schema: Optional[dict] = None):
        host = urllib.parse.urlparse(url).hostname
        if host not in LOCAL_HOSTS:
            raise ValueError(f"inference must stay on localhost, got {host!r}")
        self.url = url.rstrip("/") + "/v1/chat/completions"
        self.decoding = decoding
        self.timeout = timeout
        self.schema = schema
        self.last_call: dict = {}

    def request_body(self, messages: list[dict]) -> dict:
        body = {"messages": messages, **self.decoding}
        if self.schema is not None:
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "prediction", "schema": self.schema}}
        return body

    def complete(self, item_id: str, messages: list[dict]) -> Optional[str]:
        body = json.dumps(self.request_body(messages)).encode()
        req = urllib.request.Request(self.url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            resp = json.loads(r.read())
        choice = resp["choices"][0]
        msg = choice.get("message") or {}
        served = resp.get("model")   # llama-server reports the local model path; keep the file name only
        self.last_call = {"backend": "llama", "served_model": Path(served).name if served else None,
                          "finish_reason": choice.get("finish_reason"), "usage": resp.get("usage"),
                          "reasoning_returned": bool(msg.get("reasoning_content"))}
        return msg.get("content")

    def count_tokens(self, text: str) -> int:
        """Token count by the served model's own tokenizer (llama-server /tokenize, localhost). Used by MR 10."""
        url = self.url.rsplit("/v1/", 1)[0] + "/tokenize"
        req = urllib.request.Request(url, data=json.dumps({"content": text}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return len(json.loads(r.read())["tokens"])
