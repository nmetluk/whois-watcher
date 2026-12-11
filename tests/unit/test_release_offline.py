"""Actual aiogram method/model boundary for the mounted synthetic-only transport."""

import pytest
from aiogram.types import User

from src.config.limits import Limits
from tests.release.offline_entry import create_bot, lookup


async def test_offline_session_keeps_real_bot_models_and_closes_without_network():
    bot = create_bot("123456:owned-release-synthetic-token")
    try:
        me = await bot.get_me()
        assert isinstance(me, User) and me.is_bot and me.id == 123456
        assert await bot.set_webhook("https://owned.invalid/webhook", drop_pending_updates=True)
        assert await bot.delete_webhook(drop_pending_updates=False)
        assert await bot.set_my_commands([])
        message = await bot.send_message(123, "owned fixture")
        assert message.chat.id == 123 and message.text == "owned fixture"
        with pytest.raises(AssertionError, match="unplanned offline Telegram method"):
            await bot.get_chat(123)
    finally:
        await bot.session.close()


async def test_offline_whois_boundary_keeps_typed_data_and_rejects_nonfixture_names():
    result = await lookup("owned.example.com", limits=Limits())
    assert result.domain == "owned.example.com" and result.is_registered
    assert result.expires_at is not None and result.expires_at.utcoffset() is not None
    parent = await lookup("example.com", limits=Limits())
    assert parent.domain == "example.com" and parent.is_registered
    with pytest.raises(AssertionError, match="unplanned offline WHOIS domain"):
        await lookup("external.invalid")
