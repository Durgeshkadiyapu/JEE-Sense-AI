"""Process-local outbound controls. No request bodies or identities in telemetry."""

import hashlib
import json
import logging
import math
import time
from collections import Counter, OrderedDict, deque
from copy import deepcopy
from datetime import timezone
from email.utils import parsedate_to_datetime
from threading import Lock

import httpx

URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"
log = logging.getLogger(__name__)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


def retry_after(header):
    raw = header.strip()
    if raw.isascii() and raw.isdecimal() and len(raw) <= 10:
        return max(1, int(raw))
    try:
        stamp = parsedate_to_datetime(raw)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return max(1, math.ceil(stamp.timestamp() - time.time()))
    except (TypeError, ValueError, OverflowError, OSError):
        return None


class Gateway:
    """One gateway per worker. A lock protects admission and accounting, never network I/O."""

    def __init__(self, clock=time.monotonic, sleep=time.sleep):
        self.clock = clock
        self.sleep = sleep
        self.lock = Lock()
        self.pending = set()
        self.calls = deque()
        self.cache = OrderedDict()
        self.cooldown = 0
        self.outage_until = 0
        self.failures = 0
        self.counts = Counter()

    def snapshot(self):
        with self.lock:
            return {
                "counts": dict(self.counts),
                "in_flight": len(self.pending),
                "cooldown_seconds": max(
                    0, math.ceil(max(self.cooldown, self.outage_until) - self.clock())
                ),
            }

    def _admit(self, ident, user, cacheable):
        now = self.clock()
        for k in list(self.cache):
            if self.cache[k][0] <= now:
                del self.cache[k]
        if cacheable and ident in self.cache:
            self.counts["cache_hits"] += 1
            self.cache.move_to_end(ident)
            return deepcopy(self.cache[ident][1])
        if self.cooldown > now:
            return {"status": "rate_limited", "retry_seconds": math.ceil(self.cooldown - now)}
        if self.outage_until > now:
            return {
                "status": "provider_unavailable",
                "retry_seconds": math.ceil(self.outage_until - now),
            }
        if ident in self.pending or len(self.pending) >= 2:
            return {"status": "busy"}
        while self.calls and self.calls[0][0] <= now - 60:
            self.calls.popleft()
        personal = [t for t, u in self.calls if u == user]
        if len(self.calls) >= 30 or (user and len(personal) >= 6):
            oldest = personal[0] if user and len(personal) >= 6 else self.calls[0][0]
            return {"status": "rate_limited", "retry_seconds": max(1, math.ceil(oldest + 60 - now))}
        self.calls.append((now, user))
        self.pending.add(ident)
        return None

    def generate(self, *, key, payload, decode, owner=None, binding=None, cacheable=False):
        start = self.clock()
        user = digest(owner) if owner else None
        cacheable = bool(cacheable and user and binding)
        ident = digest([key, owner, payload, binding])
        with self.lock:
            result = self._admit(ident, user, cacheable)
        remote = result is None
        if remote:
            result = {"status": "provider_unavailable"}
            try:
                result = self._send(key, payload, decode)
            finally:
                with self.lock:
                    self.pending.remove(ident)
                    now = self.clock()
                    status = result["status"]
                    if status == "rate_limited":
                        self.cooldown = max(self.cooldown, now + result.get("retry_seconds", 60))
                        self.failures = 0
                    elif status == "provider_unavailable":
                        self.failures += 1
                        if self.failures >= 3:
                            self.outage_until = now + 30
                            self.failures = 0
                            self.counts["circuit_opened"] += 1
                    else:
                        self.failures = 0
                    if cacheable and status == "generated":
                        self.cache[ident] = (now + 120, deepcopy(result))
                        if len(self.cache) > 64:
                            self.cache.popitem(last=False)
        elapsed = round((self.clock() - start) * 1000)
        with self.lock:
            self.counts[result["status"]] += 1
            self.counts["elapsed_ms"] += elapsed
        log.info(
            "llm provider=groq model=%s status=%s remote=%s elapsed_ms=%d",
            MODEL,
            result["status"],
            remote,
            elapsed,
        )
        return result

    def _send(self, key, payload, decode):
        for attempt in range(2):
            with self.lock:
                now = self.clock()
                if attempt and self.cooldown > now:
                    return {
                        "status": "rate_limited",
                        "retry_seconds": math.ceil(
                            max(self.cooldown, self.outage_until) - self.clock()
                        ),
                    }
                self.counts["transport_attempts"] += 1
            try:
                response = httpx.post(
                    URL,
                    json=payload,
                    headers={"Authorization": "Bearer " + key},
                    timeout=httpx.Timeout(30, connect=4),
                    follow_redirects=False,
                    trust_env=False,
                )
                break
            except (httpx.ConnectTimeout, httpx.ConnectError):
                if attempt:
                    return {"status": "provider_unavailable"}
                self.sleep(0.25)
            except httpx.HTTPError:
                return {"status": "provider_unavailable"}
        if response.status_code == 429:
            delay = retry_after(response.headers.get("retry-after", ""))
            return {"status": "rate_limited", **({"retry_seconds": delay} if delay else {})}
        if response.status_code in (400, 413, 422):
            return {"status": "invalid_response"}
        if response.status_code in (401, 403):
            return {"status": "authentication_failed"}
        if response.status_code != 200:
            return {"status": "provider_unavailable"}
        return decode(response)


gateway = Gateway()
