"""Gemini answers 503 in bursts on the free tier: one more try inside the same time limit."""
import asyncio
import json

import httpx

from app.nlu import gemini


def _ok():
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps({"situation": "is_this_real"})}]}}]}
    return httpx.Response(200, json=body, request=httpx.Request("POST", "https://x"))


class FakeClient:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), 0

    async def post(self, *a, **k):
        self.calls += 1
        x = self.answers.pop(0)
        if isinstance(x, Exception):
            raise x
        return x


def _run(monkeypatch, answers, timeout=3.0):
    fake = FakeClient(answers)
    monkeypatch.setattr(gemini, "client", lambda: fake)
    try:
        return asyncio.run(gemini.generate_json("gemini-3.5-flash-lite", [{"text": "hi"}], {}, timeout)), fake.calls
    except Exception as e:
        return e, fake.calls


def test_a_busy_answer_gets_one_more_try(monkeypatch):
    busy = httpx.Response(503, request=httpx.Request("POST", "https://x"))
    out, calls = _run(monkeypatch, [busy, _ok()])
    assert calls == 2 and out["situation"] == "is_this_real"


def test_a_dropped_connection_gets_one_more_try(monkeypatch):
    out, calls = _run(monkeypatch, [httpx.ConnectError("reset"), _ok()])
    assert calls == 2 and out["situation"] == "is_this_real"


def test_only_one_more_try(monkeypatch):
    busy = lambda: httpx.Response(503, request=httpx.Request("POST", "https://x"))
    out, calls = _run(monkeypatch, [busy(), busy(), _ok()])
    assert calls == 2 and isinstance(out, httpx.HTTPStatusError)


def test_no_second_try_without_time_for_it(monkeypatch):
    busy = httpx.Response(429, request=httpx.Request("POST", "https://x"))
    out, calls = _run(monkeypatch, [busy, _ok()], timeout=0.5)
    assert calls == 1 and isinstance(out, httpx.HTTPStatusError)


def test_a_bad_request_is_not_retried_as_busy(monkeypatch):
    out, calls = _run(monkeypatch, [_ok()])
    assert calls == 1
