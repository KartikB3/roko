"""Understanding with Claude Haiku: strict JSON through a forced tool call."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from ..config import settings
from ..http import client
from ..models import NLUResult
from .schema import SYSTEM, TOOL_SCHEMA, to_result, user_payload

URL = "https://api.anthropic.com/v1/messages"


async def parse(text: str, *, expecting: Optional[str], now: datetime, context: dict) -> NLUResult:
    body = {
        "model": settings.nlu_model,
        "max_tokens": 600,
        # Haiku 5.5 thinks by default, and a forced tool call needs thinking off (allowed at
        # effort high or below). It also rejects non-default temperature.
        "thinking": {"type": "disabled"},
        "system": [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        "tools": [{"name": "record_understanding", "description": "Record what the caller said.", "input_schema": TOOL_SCHEMA}],
        "tool_choice": {"type": "tool", "name": "record_understanding"},
        "messages": [{"role": "user", "content": user_payload(text, expecting=expecting, now=now, context=context)}],
    }
    headers = {"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"}
    r = await client().post(URL, json=body, headers=headers, timeout=settings.nlu_timeout_s)
    r.raise_for_status()
    data = r.json()
    usage = data.get("usage", {})
    for block in data.get("content", []):
        if block.get("type") == "tool_use":
            res = to_result(block.get("input", {}), "haiku", expecting)
            res.fields["_usage"] = {"in": usage.get("input_tokens", 0), "out": usage.get("output_tokens", 0)}
            return res
    raise ValueError("no tool_use block in response")
