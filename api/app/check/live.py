"""Checks that need the internet: how old a domain is (RDAP), whether Google lists a link as
dangerous (Web Risk), and where a short link really goes. Each one has a short time limit
and, if it can't answer, says so ("skip") instead of failing the whole check.

Server-side fetching is limited on purpose: short links are only expanded by asking the
known shortener hosts themselves for their redirect, never by opening the destination.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote, urlparse

from ..config import settings
from ..http import client
from .rules import SHORTENERS, Check, registrable

log = logging.getLogger("roko.check")

RDAP = "https://rdap.org/domain/{}"
WEB_RISK = "https://webrisk.googleapis.com/v1/uris:search"
_cache: dict[str, tuple[float, object]] = {}
_web_risk_today: dict[str, int] = {}
TTL = 6 * 3600
WEB_RISK_PAUSE_S = 600      # after a refusal, ask again in 10 minutes (key changes take a few to spread)
_web_risk_off_until = [0.0]


def _get(key: str):
    hit = _cache.get(key)
    return hit[1] if hit and time.time() - hit[0] < TTL else None


def _put(key: str, value) -> None:
    _cache[key] = (time.time(), value)


async def registered(domain: str) -> Optional[datetime]:
    """When the domain was first registered, from the registry's RDAP record."""
    key = "rdap:" + domain
    if (v := _get(key)) is not None:
        return v or None
    r = await client().get(RDAP.format(quote(domain)), follow_redirects=True, timeout=settings.check_timeout_s,
                           headers={"Accept": "application/rdap+json"})
    when = None
    if r.status_code == 200:
        for ev in r.json().get("events", []):
            if ev.get("eventAction") == "registration" and ev.get("eventDate"):
                when = datetime.fromisoformat(ev["eventDate"].replace("Z", "+00:00"))
                break
    elif r.status_code != 404:
        r.raise_for_status()
    _put(key, when or False)
    return when


async def web_risk(url: str) -> Optional[list[str]]:
    """Google's threat types for the link ([] if not listed), or None if the check isn't available."""
    key_ = settings.web_risk_api_key
    if not key_:
        return None
    day = time.strftime("%Y-%m-%d")
    if _web_risk_today.get(day, 0) >= settings.web_risk_per_day or time.time() < _web_risk_off_until[0]:
        return None
    key = "wr:" + url
    if (v := _get(key)) is not None:
        return v
    _web_risk_today[day] = _web_risk_today.get(day, 0) + 1
    full = url if "://" in url else "http://" + url
    params = [("uri", full), ("threatTypes", "MALWARE"), ("threatTypes", "SOCIAL_ENGINEERING"),
              ("threatTypes", "UNWANTED_SOFTWARE")]
    # The key goes in a header, never the URL: request URLs end up in logs.
    r = await client().get(WEB_RISK, params=params, headers={"x-goog-api-key": key_}, timeout=settings.check_timeout_s)
    if r.status_code in (403, 400):
        log.warning("web risk refused (%s): is the Web Risk API enabled for this key?", r.status_code)
        _web_risk_off_until[0] = time.time() + WEB_RISK_PAUSE_S   # the check shows "not switched on" meanwhile
        return None
    r.raise_for_status()
    types = (r.json().get("threat") or {}).get("threatTypes") or []
    _put(key, types)
    return types


async def expand(url: str) -> Optional[str]:
    """Where a short link leads, asking only shortener hosts for their redirect (never the destination)."""
    cur = url if "://" in url else "https://" + url
    for _ in range(4):
        host = (urlparse(cur).hostname or "").lower()
        if registrable(host)[0] not in SHORTENERS:
            return cur
        r = await client().head(cur, follow_redirects=False, timeout=settings.check_timeout_s)
        loc = r.headers.get("location")
        if r.status_code not in (301, 302, 303, 307, 308) or not loc:
            return None
        cur = loc if "://" in loc else f"https://{host}{loc}"
    return cur


async def _safe(coro):
    try:
        return await asyncio.wait_for(coro, timeout=settings.check_timeout_s + 0.5), None
    except Exception as e:   # one slow or broken service must not sink the check
        log.info("live check failed: %r", e)
        return None, e


async def domain_checks(domain: str, url: str, claims: bool, now: Optional[datetime] = None) -> list[Check]:
    now = now or datetime.now(timezone.utc)
    (when, e1), (threats, e2) = await asyncio.gather(_safe(registered(domain)), _safe(web_risk(url)))
    out: list[Check] = []
    if e1 is not None:
        out.append(Check("domain_age", f"Age of {domain}", "skip", "Couldn't reach the domain registry just now."))
    elif when:
        days = (now - when).days
        if days < 30:
            out.append(Check("domain_age", f"Age of {domain}", "fail" if claims else "warn",
                             f"{domain} was registered {days} day{'s' if days != 1 else ''} ago. Scam sites are usually days old; real banks' and offices' sites are years old.",
                             weight=2 if claims else 1, data={"days": days}))
        elif days < 180:
            out.append(Check("domain_age", f"Age of {domain}", "warn", f"{domain} is only {days // 30} months old.", weight=1))
        else:
            out.append(Check("domain_age", f"Age of {domain}", "pass", f"{domain} was registered in {when.year}."))
    else:
        out.append(Check("domain_age", f"Age of {domain}", "skip", "The registry has no record of this domain (it may not exist or may have been taken down)."))
    if threats is None:
        out.append(Check("web_risk", "Google's list of dangerous sites", "skip",
                         "Not checked: " + ("the service didn't answer." if e2 is not None else "Web Risk isn't switched on for this server.")))
    elif threats:
        kinds = {"SOCIAL_ENGINEERING": "phishing", "MALWARE": "malware", "UNWANTED_SOFTWARE": "unwanted software"}
        out.append(Check("web_risk", "Google's list of dangerous sites", "fail",
                         "Google lists this link as " + ", ".join(kinds.get(t, t.lower()) for t in threats) + ".", weight=2))
    else:
        out.append(Check("web_risk", "Google's list of dangerous sites", "pass",
                         "Not on Google's list (new scam sites often aren't listed yet, so this alone proves nothing)."))
    return out
