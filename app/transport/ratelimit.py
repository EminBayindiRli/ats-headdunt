"""HTTP tabanli kaynaklar icin hiz sinirlama ve yeniden deneme altyapisi.

Bu modul su an KULLANILMIYOR — projede bagli bir HTTP kaynagi yok. Burada
bulunmasinin sebebi, ileride bir saglayici baglandiginda yazilmasi gereken
en sikici ve en cok hata yapilan parcanin hazir olmasidir. Yeni bir
`CandidateSource` yazan kisi bunlari kullanir, sifirdan yazmaz.

Kullanim:

    limiter = TokenBucket(rate=5, capacity=10)   # saniyede 5 istek
    async with httpx.AsyncClient() as client:
        response = await request_with_retry(
            client, "GET", url, limiter=limiter
        )
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass, field

import httpx

#: Yeniden denenecek HTTP durum kodlari.
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


@dataclass
class TokenBucket:
    """Klasik token bucket. `rate` token/saniye, `capacity` tepe kapasite."""

    rate: float
    capacity: float
    _tokens: float = field(init=False)
    _updated: float = field(init=False)
    _lock: asyncio.Lock = field(init=False, default_factory=asyncio.Lock)

    def __post_init__(self) -> None:
        self._tokens = self.capacity
        self._updated = time.monotonic()

    async def acquire(self, amount: float = 1.0) -> None:
        """Yeterli token birikene kadar bekler."""
        async with self._lock:
            while True:
                now = time.monotonic()
                self._tokens = min(
                    self.capacity,
                    self._tokens + (now - self._updated) * self.rate,
                )
                self._updated = now

                if self._tokens >= amount:
                    self._tokens -= amount
                    return

                deficit = amount - self._tokens
                await asyncio.sleep(deficit / self.rate)


def backoff_delay(attempt: int, base: float = 0.5, cap: float = 30.0) -> float:
    """Jitter'li ustel geri cekilme suresi (saniye)."""
    exponential = min(cap, base * (2**attempt))
    return random.uniform(exponential / 2, exponential)


def retry_after_seconds(response: httpx.Response) -> float | None:
    """Sunucunun `Retry-After` basligini saniyeye cevirir."""
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        from datetime import datetime, timezone

        target = parsedate_to_datetime(raw)
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        return max(0.0, (target - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


async def request_with_retry(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    limiter: TokenBucket | None = None,
    max_attempts: int = 5,
    **kwargs,
) -> httpx.Response:
    """Hiz sinirina uyarak istek atar, gecici hatalarda yeniden dener.

    429 gelirse sunucunun `Retry-After` degerine uyar; yoksa jitter'li
    ustel geri cekilme uygular. Kalici hatalarda (4xx) hemen dondurur.
    """
    last_error: Exception | None = None

    for attempt in range(max_attempts):
        if limiter is not None:
            await limiter.acquire()

        try:
            response = await client.request(method, url, **kwargs)
        except (httpx.TransportError, httpx.TimeoutException) as exc:
            last_error = exc
            if attempt == max_attempts - 1:
                raise
            await asyncio.sleep(backoff_delay(attempt))
            continue

        if response.status_code not in RETRYABLE_STATUS:
            return response

        if attempt == max_attempts - 1:
            return response

        delay = retry_after_seconds(response) or backoff_delay(attempt)
        await asyncio.sleep(delay)

    if last_error is not None:  # pragma: no cover
        raise last_error
    raise RuntimeError("request_with_retry: beklenmeyen durum")
