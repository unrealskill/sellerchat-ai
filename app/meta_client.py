"""Minimal client for the Meta Model API (Anthropic-compatible Messages endpoint).

Auth uses the x-api-key header, the same surface Claude Code uses against
https://api.meta.ai. Responses may contain encrypted `redacted_thinking`
blocks; callers must echo assistant blocks back verbatim when continuing a
tool-use loop (see agent.py).
"""
import json
import os
import urllib.error
import urllib.request

BASE_URL = os.environ.get("META_API_BASE_URL", "https://api.meta.ai")
MODEL_WONDER = os.environ.get("MODEL_WONDER", "muse-wonder-1.0")
MODEL_SPARK = os.environ.get("MODEL_SPARK", "muse-spark-1.3")


class MetaClient:
    def __init__(self, api_key=None, base_url=BASE_URL, model=MODEL_WONDER):
        self.api_key = api_key or os.environ.get("META_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.model = model

    def messages(self, messages, tools=None, max_tokens=1024, system=None):
        """One Messages API call. Returns the decoded JSON response."""
        if not self.api_key:
            raise RuntimeError("META_API_KEY is not set")
        body = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            body["system"] = system
        if tools:
            body["tools"] = tools
        req = urllib.request.Request(
            self.base_url + "/v1/messages",
            data=json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                "Meta API %s: %s" % (exc.code, exc.read().decode()[:500])
            )
