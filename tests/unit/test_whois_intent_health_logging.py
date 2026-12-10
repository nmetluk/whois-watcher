"""Fresh production renderer proves aggregate fields survive the real logging bridge."""

import json
import subprocess
import sys
import textwrap


def test_production_json_contains_aggregate_health_without_private_exception_payload():
    script = textwrap.dedent(
        """
        import asyncio
        from unittest.mock import create_autospec
        from redis.asyncio import Redis
        from src.config.settings import Settings
        from src.config.limits import Limits
        from src.observability import setup_logging
        from src.db.repositories.whois_intents import IntentSnapshot
        from src.services import whois_intent_health as health
        from src.services.whois_intent_publisher import TickProgress
        setup_logging(Settings(environment="production", bot_token="123:TEST",
            webhook_base_url="https://synthetic.example", webhook_secret="synthetic-secret"))
        snapshot = IntentSnapshot(20, 600, 20, 2, {"ready":20}, {"publication_unknown":20}, 0, None)
        health.collect_snapshot = create_autospec(health.collect_snapshot, return_value=snapshot)
        redis = create_autospec(Redis, instance=True)
        redis.pipeline.side_effect = ConnectionError("SECRET domain.example payload token")
        asyncio.run(health.WhoisIntentHealth(Limits()).observe(redis,
            TickProgress(errors={"publication_unknown":20})))
    """
    )
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == 0, result.stderr
    records = [json.loads(line) for line in result.stderr.splitlines() if line.startswith("{")]
    [record] = [row for row in records if row.get("event") == "whois_intent_health_degraded"]
    assert record["whois_intents"]["error_streak"] == 20
    assert record["whois_intents"]["snapshot"]["active_count"] == 20
    assert record["whois_intents"]["tick_errors"] == {"publication_unknown": 20}
    assert "SECRET" not in result.stderr and "domain.example" not in result.stderr
