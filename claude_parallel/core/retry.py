from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, Optional

import anthropic


class SessionError(Exception):
    pass


RETRYABLE = (
    anthropic.RateLimitError,
    anthropic.APIConnectionError,
    SessionError,
)

NON_RETRYABLE = (
    anthropic.AuthenticationError,
    anthropic.BadRequestError,
    anthropic.PermissionDeniedError,
)


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 2.0
    max_delay: float = 60.0
    jitter: bool = True


def _backoff_delay(attempt: int, policy: RetryPolicy) -> float:
    delay = min(policy.base_delay * (2 ** attempt), policy.max_delay)
    if policy.jitter:
        delay += random.uniform(0, delay * 0.2)
    return delay


async def run_with_retry(
    coro_factory: Callable[[], Coroutine[Any, Any, Any]],
    policy: RetryPolicy,
    on_retry: Optional[Callable[[int, float, Exception], None]] = None,
) -> Any:
    last_exc: Optional[Exception] = None

    for attempt in range(policy.max_attempts):
        try:
            return await coro_factory()
        except NON_RETRYABLE as exc:
            raise
        except RETRYABLE as exc:
            last_exc = exc
            if attempt + 1 >= policy.max_attempts:
                break
            delay = _backoff_delay(attempt, policy)
            if on_retry:
                on_retry(attempt + 1, delay, exc)
            await asyncio.sleep(delay)
        except Exception as exc:
            # Unknown errors: don't retry
            raise

    raise last_exc
