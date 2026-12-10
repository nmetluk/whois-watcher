"""Explicit admission DI for tests of unrelated WebApp business contracts."""

from unittest.mock import create_autospec

from src.services.webapp_rate_limits import Admission, ApiRateLimiter


def admitted_limiter():
    limiter = create_autospec(ApiRateLimiter, instance=True)
    limiter.admit.return_value = Admission()
    return limiter
