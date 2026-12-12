"""Approved Q114-07: lazy registration and real rendering retain their call model."""

import asyncio
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import create_autospec

import pytest
from aiogram import Bot
from PIL import Image

from src.config.settings import Settings
from src.services import charts
from src.tasks import daily_graph_report as report


def environment():
    value = {
        k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT")
    }
    value.update(
        BOT_TOKEN="123456:owned-release-synthetic-token",
        WEBHOOK_BASE_URL="https://owned.invalid",
        WEBHOOK_SECRET="owned-secret",
        POSTGRES_PASSWORD="owned-password",
        WHOIS_PROXY_ENABLED="false",
        RIR2LOCALDB_ENABLED="false",
        DNS_ENABLED="false",
        WEBAPP_HEALTH_ENABLED="false",
    )
    return value


def test_fresh_actual_worker_functions_cron_and_noop_paths_do_not_import_matplotlib():
    program = """
import asyncio,importlib.abc,sys
from unittest.mock import create_autospec
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,name,path=None,target=None):
        if name.split('.')[0]=='matplotlib':
            raise AssertionError('eager Matplotlib import during actual registration/noop')
sys.meta_path.insert(0,Block())
from src.tasks.arq_config import WorkerSettings
from src.tasks import daily_graph_report as report
from src.config.settings import Settings
assert report.daily_graph_report in WorkerSettings.functions
assert any(job.coroutine is report.daily_graph_report for job in WorkerSettings.cron_jobs)
assert WorkerSettings.job_timeout==60
async def check():
    report._collect_daily_series=create_autospec(report._collect_daily_series,side_effect=AssertionError('unexpected SQL'))
    await report.daily_graph_report({})
    report.get_settings=create_autospec(report.get_settings,return_value=Settings(admin_channel_id=-100123))
    await report.daily_graph_report({'bot':None})
    report._collect_daily_series.assert_not_called()
asyncio.run(check())
assert 'matplotlib' not in sys.modules
"""
    result = subprocess.run(
        [sys.executable, "-c", program],
        env=environment(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_fresh_first_import_backend_normal_and_fallback_stay_in_worker_thread():
    program = """
import asyncio,importlib.abc,importlib.machinery,sys,threading
from datetime import UTC,datetime
from io import BytesIO
from unittest.mock import create_autospec
from PIL import Image
main=threading.get_ident()
events=[]
class Watch(importlib.abc.MetaPathFinder):
    def find_spec(self,name,path=None,target=None):
        if name=='matplotlib':
            assert threading.get_ident()!=main,'Matplotlib imported on event loop'
            spec=importlib.machinery.PathFinder.find_spec(name,path)
            original=spec.loader
            class Loader:
                def create_module(self,spec): return original.create_module(spec)
                def exec_module(self,module):
                    original.exec_module(module)
                    use=module.use
                    def select(*args,**kwargs):
                        assert threading.get_ident()!=main
                        assert args[0]=='Agg'
                        events.append('Agg')
                        return use(*args,**kwargs)
                    module.use=create_autospec(use,side_effect=select)
            spec.loader=Loader()
            return spec
        if name=='matplotlib.pyplot':
            assert threading.get_ident()!=main
            assert 'Agg' in events,'pyplot imported before explicit Agg'
            events.append('pyplot')
sys.meta_path.insert(0,Watch())
from src.services.charts import render_daily_charts
assert 'matplotlib' not in sys.modules
series={k:[(datetime.now(UTC),i+1)] for i,k in enumerate(('lookups','active','new_domains','notifications'))}
async def check():
    png=await render_daily_charts(series,days=3)
    with Image.open(BytesIO(png)) as image:
        image.load()
        assert image.format=='PNG' and image.width>=1000 and image.height>=700
    import matplotlib.pyplot as plt
    assert plt.get_backend().lower()=='agg'
    foreign=plt.figure()
    save=plt.savefig
    captured=[]
    def capture(*args,**kwargs):
        assert threading.get_ident()!=main,'PNG work on event loop'
        fig=plt.gcf()
        captured.append(fig)
        if len(fig.axes)==4:
            assert [ax.get_title() for ax in fig.axes]==['Lookups / day','Active users / day','New domains / day','Notifications / day']
            assert [list(ax.lines[0].get_ydata()) for ax in fig.axes]==[[0,0,i] for i in (1,2,3,4)]
        return save(*args,**kwargs)
    plt.savefig=create_autospec(save,side_effect=capture)
    await render_daily_charts(series,days=3)
    tight=plt.tight_layout
    plt.tight_layout=create_autospec(tight,side_effect=ValueError('controlled normal rendering failure'))
    fallback=await render_daily_charts(series,days=3)
    with Image.open(BytesIO(fallback)) as image:
        image.load()
        assert image.format=='PNG' and image.width<1000
    assert len(captured)==2 and len(captured[0].axes)==4 and len(captured[1].axes)==1
    assert plt.get_fignums()==[foreign.number],'closed a foreign figure or leaked own normal/fallback'
    plt.close(foreign)
asyncio.run(check())
assert events.index('Agg')<events.index('pyplot')
"""
    result = subprocess.run(
        [sys.executable, "-c", program],
        env=environment(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_padding_days_and_duplicate_calendar_dates_are_preserved():
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    values = charts._ensure_14_days([(today, 2), (today + timedelta(hours=3), 5)], 3)
    assert [n for _, n in values] == [0, 0, 7]
    assert [day for day, _ in values] == [today - timedelta(days=i) for i in (2, 1, 0)]
    assert len(charts._ensure_14_days([], 14)) == 14


@pytest.mark.parametrize("kind", ["empty", "partial"])
async def test_real_png_decoding_for_empty_and_partial_series(kind):
    series = {key: [] for key in ("lookups", "active", "new_domains", "notifications")}
    if kind == "partial":
        series["active"] = [(datetime.now(UTC), 4)]
    png = await charts.render_daily_charts(series, days=4)
    with Image.open(BytesIO(png)) as image:
        image.load()
        assert image.format == "PNG" and image.width >= 1000 and image.height >= 700


async def test_cancelled_actual_report_does_not_send_after_render_thread_finishes(monkeypatch):
    import matplotlib.pyplot as plt

    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    original_save = plt.savefig

    def save(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        try:
            return original_save(*args, **kwargs)
        finally:
            finished.set()

    monkeypatch.setattr(plt, "savefig", create_autospec(original_save, side_effect=save))
    settings = Settings(_env_file=None, admin_channel_id=-100123)
    monkeypatch.setattr(
        report, "get_settings", create_autospec(report.get_settings, return_value=settings)
    )
    monkeypatch.setattr(
        report,
        "_collect_daily_series",
        create_autospec(report._collect_daily_series, return_value={}),
    )
    bot = create_autospec(Bot, instance=True)
    task = asyncio.create_task(report.daily_graph_report({"bot": bot}))
    try:
        assert await asyncio.to_thread(entered.wait, 10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not finished.is_set()  # Async cancellation did NOT establish thread death.
    finally:
        release.set()
        assert await asyncio.to_thread(finished.wait, 10)
    await asyncio.sleep(0)
    bot.send_photo.assert_not_awaited()
