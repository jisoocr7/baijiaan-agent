"""Lightweight in-memory per-IP rate limiter & daily LLM call cap to protect public demo quota."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import date


class PublicQuotaGuard:
    """Sliding-window per-IP limiter + global daily LLM budget guard."""

    def __init__(self, per_minute_per_ip: int = 40, daily_llm_cap: int = 300) -> None:
        self.per_minute_per_ip = max(1, per_minute_per_ip)
        self.daily_llm_cap = max(1, daily_llm_cap)
        self._ip_hits: dict[str, deque[float]] = defaultdict(deque)
        self._day_key: str = date.today().isoformat()
        self._daily_llm_calls: int = 0

    def _roll_day_if_needed(self) -> None:
        today = date.today().isoformat()
        if today != self._day_key:
            self._day_key = today
            self._daily_llm_calls = 0

    def check_ip_rate(self, client_ip: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_sec)."""
        now = time.monotonic()
        if client_ip not in self._ip_hits and len(self._ip_hits) >= 8192:
            self._ip_hits = defaultdict(deque, {ip:q for ip,q in self._ip_hits.items() if q and q[-1]>=now-60})
            if len(self._ip_hits) >= 8192:
                return False, 60
        q = self._ip_hits[client_ip]
        cutoff = now - 60.0
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.per_minute_per_ip:
            retry_after = max(1, int(60 - (now - q[0])))
            return False, retry_after
        q.append(now)
        return True, 0

    def check_and_consume_llm(self) -> tuple[bool, dict[str, int]]:
        """Check whether global daily LLM quota remains."""
        self._roll_day_if_needed()
        if self._daily_llm_calls >= self.daily_llm_cap:
            return False, {"used": self._daily_llm_calls, "cap": self.daily_llm_cap}
        self._daily_llm_calls += 1
        return True, {"used": self._daily_llm_calls, "cap": self.daily_llm_cap}

    def snapshot(self) -> dict[str, int | str]:
        self._roll_day_if_needed()
        return {
            "date": self._day_key,
            "daily_llm_used": self._daily_llm_calls,
            "daily_llm_cap": self.daily_llm_cap,
            "per_minute_per_ip": self.per_minute_per_ip,
        }
