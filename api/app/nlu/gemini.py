"""Understanding with Gemini: the backup when Claude is slow or down."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from ..config import settings
from ..http import client
from ..models import NLUResult
from .schema import SYSTEM, TOOL_SCHEMA, to_result, user_payload

BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def thinking_config(model: str) -> dict:
    if model.startswith("gemini-3"):
        return {"thinkingLevel": "low"}
    if model.startswith("gemini-2.5"):
        return {"thinkingBudget": 0}
    return {}


async def generate_json(model: str, parts: list, schema: dict, timeout: float, system: Optional[str] = None) -> dict:
    """Call generateContent and return the parsed JSON object. Retries once without extras on a 400."""
    gen = {"temperature": 0, "responseMimeType": "application/json", "responseJsonSchema": schema}
    tc = thinking_config(model)
    if tc:
        gen["thinkingConfig"] = tc
    body = {"contents": [{"role": "user", "parts": parts}], "generationConfig": gen}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    headers = {"x-goog-api-key": settings.gemini_api_key}
    url = f"{BASE}/{model}:generateContent"
    r = await client().post(url, json=body, headers=headers, timeout=timeout)
    if r.status_code == 400:
        gen.pop("thinkingConfig", None)
        gen.pop("responseJsonSchema", None)
        r = await client().post(url, json=body, headers=headers, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought"))
    out = json.loads(text)
    out["_usage"] = data.get("usageMetadata", {})
    return out


async def parse(text: str, *, expecting: Optional[str], now: datetime, context: dict) -> NLUResult:
    data = await generate_json(settings.nlu_fallback_model,
                               [{"text": user_payload(text, expecting=expecting, now=now, context=context)}],
                               TOOL_SCHEMA, settings.nlu_timeout_s, system=SYSTEM)
    usage = data.pop("_usage", {})
    res = to_result(data, "gemini", expecting)
    res.fields["_usage"] = {"in": usage.get("promptTokenCount", 0), "out": usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)}
    return res
