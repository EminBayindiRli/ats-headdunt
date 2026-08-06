"""Bagli bir HTTP kaynagi yok, ama altyapinin dogru calistigi dogrulanir."""

import time

import httpx
import pytest

from app.transport.ratelimit import (
    TokenBucket,
    backoff_delay,
    request_with_retry,
    retry_after_seconds,
)


@pytest.mark.asyncio
async def test_token_bucket_limits_rate():
    bucket = TokenBucket(rate=50, capacity=2)
    started = time.monotonic()
    for _ in range(5):
        await bucket.acquire()
    elapsed = time.monotonic() - started
    # Ilk 2 token bedava, kalan 3'u 50/sn hizinda ~0.06sn surer
    assert elapsed >= 0.05


def test_backoff_grows_and_is_capped():
    assert backoff_delay(0, base=1, cap=100) <= 1
    assert backoff_delay(5, base=1, cap=8) <= 8
    assert backoff_delay(3, base=1, cap=100) >= 4 / 2


def test_retry_after_parses_seconds():
    response = httpx.Response(429, headers={"retry-after": "2.5"})
    assert retry_after_seconds(response) == pytest.approx(2.5)


def test_retry_after_absent_returns_none():
    assert retry_after_seconds(httpx.Response(429)) is None


@pytest.mark.asyncio
async def test_retries_on_429_then_succeeds():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        response = await request_with_retry(
            client, "GET", "https://example.test/x"
        )

    assert response.status_code == 200
    assert calls["n"] == 2


@pytest.mark.asyncio
async def test_does_not_retry_on_404():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        response = await request_with_retry(
            client, "GET", "https://example.test/x"
        )

    assert response.status_code == 404
    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_gives_up_after_max_attempts():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503, headers={"retry-after": "0"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        response = await request_with_retry(
            client, "GET", "https://example.test/x", max_attempts=3
        )

    assert response.status_code == 503
    assert calls["n"] == 3
