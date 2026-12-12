"""Actual aiogram method/model boundary for the mounted synthetic-only transport."""

import pytest
from aiogram.types import User

from src.config.limits import Limits
from tests.release.offline_entry import create_bot, lookup


@pytest.mark.parametrize("role", ["bot", "worker", "scheduler"])
def test_fresh_entry_patches_real_transport_aliases_once_without_network(role):
    import os
    import subprocess
    import sys

    source = """
import asyncio,runpy,sys
from unittest.mock import create_autospec
from tests.release.offline_entry import main
runner=create_autospec(runpy.run_module)
runpy.run_module=runner
role=sys.argv[1]
sys.argv=['offline',role]
main()
expected='src.main' if role=='bot' else 'src.worker'
runner.assert_called_once_with(expected,run_name='__main__')
assert sys.argv==[expected]+(['--scheduler'] if role=='scheduler' else [])
from src.whois import client
from src.tasks import check_domain
async def check():
    for fn in (client.lookup_domain,check_domain.lookup_domain):
        value=await fn('sub.example.com')
        assert value.domain=='sub.example.com' and value.registrar=='Owned synthetic registrar'
        try: await fn('sub.example.com',unexpected=True)
        except TypeError: pass
        else: raise AssertionError('signature guard lost')
asyncio.run(check())
"""
    env = {
        k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "LANG", "LC_ALL", "HOME")
    }
    env.update(
        BOT_TOKEN="123456:owned-release-synthetic-token",
        WEBHOOK_BASE_URL="https://owned.invalid",
        WEBHOOK_SECRET="owned-release-synthetic-secret",
        POSTGRES_PASSWORD="owned-release-synthetic-password",
        WHOIS_PROXY_ENABLED="false",
        RIR2LOCALDB_ENABLED="false",
        DNS_ENABLED="false",
        WEBAPP_HEALTH_ENABLED="false",
    )
    result = subprocess.run(
        [sys.executable, "-c", source, role], env=env, capture_output=True, timeout=30, text=True
    )
    assert result.returncode == 0, result.stderr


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


@pytest.mark.parametrize("kind", ["error", "cancel"])
def test_entry_failure_note_preserves_actual_exception_and_no_private_text(kind):
    import os
    import subprocess
    import sys

    source = r"""
import asyncio,json,runpy,sys
from unittest.mock import create_autospec
from tests.release.offline_entry import main
failure=asyncio.CancelledError('private sentinel') if sys.argv[1]=='cancel' else RuntimeError('private sentinel')
runner=create_autospec(runpy.run_module,side_effect=failure)
runpy.run_module=runner
sys.argv=['offline','worker']
try: main()
except BaseException as caught:
    assert caught is failure
    [raw]=caught.__notes__
    assert raw.startswith('OWNED_ROLE_FAILURE:') and 'private sentinel' not in raw
    value=json.loads(raw.removeprefix('OWNED_ROLE_FAILURE:'))
    assert set(value)=={'role','mainElapsedMs','processCpuMs','arqConnectTimeout'}
    assert value['role']=='worker' and value['arqConnectTimeout']==1
    assert value['mainElapsedMs']>=0 and value['processCpuMs']>=0
else: raise AssertionError('original failure swallowed')
print('SAME_FAILURE_WITH_BOUNDED_NOTE')
"""
    env = dict(os.environ, WHOIS_PROXY_ENABLED="false", RIR2LOCALDB_ENABLED="false")
    result = subprocess.run(
        [sys.executable, "-c", source, kind], env=env, capture_output=True, timeout=30, text=True
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert result.stdout.strip() == "SAME_FAILURE_WITH_BOUNDED_NOTE"
