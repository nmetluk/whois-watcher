# AUDIT-2026-12-11 — WebApp remediation / tooling

**Аудитор:** Codex, отдельная независимая сессия TASK-0146 / [Issue105](https://github.com/nmetluk/whois-watcher/issues/105).
**Audited origin/main:** `3fed1e84256feeb0ea9fe1be40e27f6de0b056e6`, собственный fetch.
Product/tooling baseline включает merge PR104 `1073f1e8a5037ce6e57376760b02ca271deace23`.
Clean clone `/tmp/ww-task-0146-auditor`, claim `9e1ad5d`, ветка
`task/0146-audit-webapp-remediation-tooling`. Исходная и чужие рабочие копии не изменялись.

## Приёмка и отдельные исправления — 2026-12-11

Аудит принят архитектором в [PR106 review](https://github.com/nmetluk/whois-watcher/pull/106#pullrequestreview-6289174994),
merge `b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`, CLI done подтвердил merge.
Приёмка отчёта сама по себе не означает исправление findings:
A146-01 → [TASK-0148](../tasks/TASK-0148-settings-active-limits.md) **закрыт в main**,
[PR108](https://github.com/nmetluk/whois-watcher/pull/108), merge
`105dcc454fd00c8f8707e88ecaba50e2adaccc27`, CI2140backend/380frontend зелёный;
A146-02 → [TASK-0149](../tasks/TASK-0149-telegram-sdk-subscription-cleanup.md)
**закрыт в main**, [PR110](https://github.com/nmetluk/whois-watcher/pull/110), merge
`410f2ec9fd2a7e4a63bc8d41ae88f74fa897730f`, CI2140backend/392frontend зелёный.
Оба low findings исправлены; новый freshness scope0113 этим аудитом не покрывается. Original audited SHA/вывод/evidence ниже сохранены; последующие
product SHA не объявляются проверенными автоматически. Production не обновлялся.

## Решение: GO для проверенного remediation scope

Новых critical/high/medium findings в рассмотренном scope не подтверждено.
F01…F08 исходного аудита независимо перепроверены по текущему коду и обычным
регрессиям; их прежнее закрытие и green CI не использованы как готовый вывод.
Подтверждены **два low residual findings** ниже. Они не блокируют приёмку
remediation/tooling, их дальнейшее назначение остаётся за архитектором.
Это не разрешение общего release TASK-0129, merge или production deploy.
План19рекомендаций/TASK-0111…0131, conditional TASK-0143/0147 сохраняются.

Аудит имеет audit/docs-only diff: исправлений продукта, lockfiles, схемы,
workflow и новых задач/Issue нет. Production readiness требует отдельно
назначенного release/mobile/ops review; future deploy/migration требует свежего
ручного verified pg_dump. Ничего на production не исполнялось.

## Метод и границы доверия

Прочитаны AGENTS/CLAUDE, handoff README/EXECUTOR/ACTIVE/STATE, task/Issue105,
workflow, исходный audit0134, спецификации/приёмки135…145 и conditional143/147.
Просмотрены соответствующие API/services/repositories/models/migration,
worker/publisher/writer paths, frontend contracts/hooks/screens/tests, CI и
deployment/runner policy. Исторический текст proposal в outbox-design.md
читается вместе с accepted ADR047, фактической реализацией и merge evidence,
а не как утверждение об отсутствии реализованного протокола.

Собственные проверки: синтетические ORM users/domains; localhost PostgreSQL16,
изолированный Redis7.4.7 без persistence, настоящий ARQ. Docker daemon локально
недоступен: использован отдельный native PG cluster и собранный официальный
Redis7 source, не production DSN или службы владельца. Тестовые WHOIS/Telegram
результаты подставлены штатными fixtures; transport compatibility использует
локальный aiohttp server. Telegram network/live WHOIS не вызывались.
Registry/advisory/source metadata и downloads инструментов — только supply-chain
evidence; live application/external-system probes не проводились.

Не запускались исторические experimental scripts, PoC, обходы защит, нагрузочные
или эксплуатационные эксперименты. Штатные bounded suites, включая существующие
SQL cardinality regressions, не являются latency/throughput benchmark.

## Новые findings

### A146-01 — settings теряет активные Limits приложения (low)

**Источник:** [api.py:231–235](https://github.com/nmetluk/whois-watcher/blob/3fed1e84256feeb0ea9fe1be40e27f6de0b056e6/src/bot/webapp/api.py#L231),
`_settings_operation` передаёт `get_limits()` в WebAppSettingsService. Factory
`create_webapp_app(limits=...)` сохраняет WEBAPP_LIMITS, которые используются
admission/bulk/import/add, но не settings DTO/validation. Сервис сам корректно
применяет переданный max_subdomain_check_interval_days.

**Обычная HTTP regression:** реальные ORM значения и autospec repositories из
test_webapp_settings.store; global limit100, app WEBAPP_LIMITS.max...=3.
PATCH /settings `{subdomainIntervalDays:4}` и PATCH /domain/23/settings
`{subdomain_check_interval_override:4}` дают200 и изменённые значения;
DTO сообщает limit100. Expected400 до update и DTO limit3. Оба assertions
на expected400 упали. Никаких foreign writes/DB bypass не наблюдалось.

**Impact:** injected app configuration не является единым источником policy;
при отличающихся limits UI и validation разрешают запрещённый этим app interval
или отвергают разрешённый. В обычной production factory без override оба объекта
происходят из get_limits(); production расхождение не подтверждено. Поэтому low,
а не новый API rate-limit/security bypass. F08 admission guard исправен.

**Направление:** выбирать limits из request.config_dict с тем же fallback, что
в остальных endpoints; покрыть GET/PATCH user/domain и mounted/standalone
factory с обоими направлениями отличия активных и глобальных limits. Текущие
settings tests подменяют только get_limits и не обнаруживают эту DI-ошибку.

### A146-02 — theme listener переживает React cleanup (low)

**Источник:** [telegram.ts:29](https://github.com/nmetluk/whois-watcher/blob/3fed1e84256feeb0ea9fe1be40e27f6de0b056e6/webapp/src/lib/telegram.ts#L29),
[App.tsx:50](https://github.com/nmetluk/whois-watcher/blob/3fed1e84256feeb0ea9fe1be40e27f6de0b056e6/webapp/src/App.tsx#L50).
syncTheme создаёт новый apply и вызывает onEvent('themeChanged', apply),
но не возвращает disposal; effect не возвращает cleanup. Это существующий
SDK integration residual, не регрессия нового useRead и не основание объявить
весь ESLint/lifecycle fix неработающим.

**Обычная regression:** настоящий App в StrictMode, fetch остаётся pending;
локальный SDK double с Set callbacks и onEvent/offEvent, без Telegram network.
После mount callbacks.size=2 вместо1, после unmount=2 вместо0. Оба soft
assertions одного теста упали; дублируются разные callback identities даже
при Set-dedup. У Telegram документирован [offEvent](https://core.telegram.org/bots/webapps#initializing-mini-apps).

**Impact:** лишние retained closures, повторная theme work и возможность вызова
старых setters после cleanup/remount в одном JS context. Для одного production
mount число подписок ограничено; mobile slowdown/пользовательский инцидент не
измерены, потому low. В тесте не утверждается поведение реального Telegram SDK.

**Направление:** вернуть cleanup, снимающий именно зарегистрированный apply,
и вернуть его из App effect; regression на StrictMode/unmount/remount с callback
count и event delivery. Нативный BackButton lifecycle рядом также следует
проверить при таком изменении; отдельный подтверждённый BackButton finding
этим аудитом не заявляется.

## Независимая матрица F01…F08

| Исходный finding | Текущая проверка и вывод |
|---|---|
| F01 dependencies | Frozen runtime/full inventories на3.11/3.12:60/92 packages,0known records. aiohttp3.14.5 вне двух исходных affected ranges; transport/root/subapp/auth/FSM/ARQ regressions проходят. Known metadata143 не скрыт. |
| F02 bulk | Strict object/action/ID contract; scoped RETURNING counts без rowcount fallback, duplicate/foreign/missing/repeated actions, group ownership, rollback и post-commit audit. Реальные PG/HTTP regressions проходят, zero остаётся zero. |
| F03 ID bounds | parse_id до conversion/SQL, ASCII1…19digits/positive int64; valid_id исключает bool. Detail/delete используют scoped repository. Mounted/standalone invalid/missing/foreign и DB ownership tests проходят. |
| F04 DB↔queue | T-C-I одна caller-owned transaction, publication после commit; SQL cache+receipt, fencing/recovery/pacing, actual Job/None/result и cancellation проверены ниже. Прежнего enqueue-before-commit transactional path в reviewed writers не найдено. |
| F05 portfolio DTO | Runtime tracked/wishlist discriminated contract, real producer fixtures и malformed/empty/retry/late/StrictMode RU/EN regressions проходят. Невалидный200 не становится здоровым empty. Это не распространено автоматически на весь legacy detail DTO. |
| F06 import SQL | Один owner lock/count; bounded chunks, actual-created IDs mapped by name, input order, parent cache policy и per-subscription intents. SQL growth зависит от chunks, не одной add_for_user на строку. Малые deterministic tests/rollback/concurrency проходят. |
| F07 lint/lifecycle | ESLint --max-warnings=0 реально включён в CI; локально lint0,380tests/build наNode22/26. Current request/revision/unmount guard и keyed domain forms проверены. A146-02 остаётся вне coverage нынешних SDK mocks. |
| F08 admission | Auth→Redis admission→body/business, typed error429/503/Retry-After/no-store, no automatic replay/refund; Lua сначала валидирует оба budgets, затем пишет. Shared real Redis/TTL/decline/corruption/failure/recovery и active admission Limits проходят. A146-01 относится к settings, не admission. |

## ADR047 / архитектура / source paths

WhoisIntentRepository хранит source/подписку/target identity, не произвольный
payload; FK/CHECK/unique/indexes и cascade opt-out проверяются на PostgreSQL.
Ready intent виден publisher только после commit. DomainService, WebApp add/
import/Wishlist и bot add/whois/subdomain/all/Wishlist move/download используют
новую mutation transaction. Warm tracked expiry не создаёт лишний intent,
новая Wishlist создаёт intent даже warm; duplicate проверяется до quota.
Download stage получает actual inserted IDs и только cold parents; transient
daily counter/FSM/hints выполняются после commit и не являются durability source.

Publisher берёт короткую SQL lease, Redis RPC выполняется вне DB lock;
reconciliation проверяет actual function/args/score/status, Job/None/kept result
не заменяют SQL completion. Epoch/token/time fencing защищает поздний publisher
и consumer; parent mutex снимается compare-delete по nonce. Cache success/fail
и completed receipt записываются вместе, stale receipt не пишет cache/fanout.
Running timeout/lease имеют запас60/120s. Source cancellation остаётся cancellation,
подтверждённый rollback и unknown COMMIT не смешиваются с durable success.

Проверены обычные реальные ARQ worker/Job/None, missing/kept jobs, lost reply,
expired/competing publishers, stale consumers, parent busy, ownership cascade,
retention/cache pin, migration catalog/round-trip/downgrade refusal. Download
initial head сериализован на batch; slot frozen once, defer/expiry согласованы,
restart rebases только unpublished tail, canceled ordinal holes пропускаются.
Healthy5s tick может подготовить несколько будущих slots с spacing>=1s;
это не global lookup SLA или обещание устранить весь overdue worker backlog.

FollowupHint хранит versioned user+original под parent key; reader принимает
legacy identities без угадывания children, перед send перечитывает текущую
owned subscription. Реальные RU/EN original banner и отсутствие foreign/
unsubscribed delivery покрыты тестами. Hint storage, fanout и Telegram delivery
остаются best-effort после receipt; exactly-once Telegram delivery и historical
backfill не заявляются. Ops snapshot агрегирован и ограничен whitelist полей,
confirmed/superseded/errors различаются; health cooldown/shared fallback не
приравнивает attempted publication к успеху. Disposable Redis ops не source of truth.

## Import / reads / CSV / frontend

Import parser/SQL chunk path сохраняет IDN/PSL offline validation, duplicates
и original position/order; один owner lock защищает quota от concurrent imports
и single adds. ON CONFLICT RETURNING order не используется; intents создаются
на actual created cold subscriptions, shared parent не coalesces subscriptions.
Failure после первого chunk откатывает весь batch T/C/I; unknown commit и retry
не создают второй intent. Invalid/limit summary — обычные partial input outcomes,
а не успешный результат DB failure. Все I остаются после post-commit publisher failure.

Portfolio/read repositories применяют scoped predicates/order/count до LIMIT,
stable ties, batch caches, original SSL/DNS/email и parent WHOIS. SQL health
согласован с Python formatter, UTC/null/aggregate conditions покрыты real PG
tests. Bounded ORM output не доказывает O(1) SQL cost; независимого production
EXPLAIN/latency SLA здесь нет. CSV body caps/read_chunk/parsing в thread,
logical records/control characters/formula prefix и реальный renderer→standard
reader→parser покрыты tests. Дополнительно CR/LF/CRLF внутри benign note дали
3passed: ложная гипотеза о расщеплении record не стала finding.

Frontend: request-owned errors/retry, retained query/file/drafts, pending guards,
no background retry, old/unmounted completion suppression, keyed domain settings/
groups, latest callbacks/revision, page correction и scroll restoration покрыты
настоящими App/fetch tests. Settings saved language не затирается late bootstrap.
Runtime portfolio fixtures идут от real Python producer, а не только hand-made
JSON. Оставшийся legacy detail any/schema modernization не объявлен выполненным.

## Чувствительность регрессий

Только в собственной временной копии, последовательно по одному guard,
с восстановлением исходных bytes в finally и проверкой отсутствия product diff:

1. useRead cleanup active=false временно заменён active=true. Два existing
   RU/EN StrictMode tests упали именно на stale malformed200, который создал
   alert поверх актуальной страницы. После восстановления2passed.
2. Убран один receipt validity conditional в lock_receipt. Existing stale
   consumer failure test упал на `cache.fail_count == 0`: actual1, то есть stale
   worker записал failure. После восстановления оба success/failure cases проходят.
   Первый запуск обоих mutated cases также дал success-case KeyError(sync_redis)
   из неполного downstream mock context; это падение не считается доказательством
   нужного cache assertion. Failure-case перепроверен отдельно с той же точной
   причиной assertion failure.

Это выборочные проверки качества guards, не исчерпывающий mutation score.
Дополнительные expected-behavior tests findings ниже существовали только
временно; product/tests в audit PR не меняются.

## Локальные проверки этой сессии

| Проверка | Результат |
|---|---|
| Python3.11.15 frozen unit suite |1946passed,116.09s|
| Python3.11 selected9 integration modules, PG16/Redis7 |145passed,19.25s|
| Python3.12.13 frozen полный suite, PG16/Redis7 |2123passed,148.89s|
| Fresh-process -W error transport/auth на3.11/3.12 |17passed на каждой версии|
| Node26.0.0/npm11.12.1 strict ci/ls/lint0/tests/build/icons |380passed; install/ls/lint/build success|
| Node22.24.0/npm10.9.9 strict ci/lint0/tests/build/icons |380passed; install/lint/build success|
| Ruff / Black --check / mypy strict |passed|
| Hooks pre-commit --all-files |passed|
| handoff validate / diff --check |passed;144tasks|
| Additional expected behavior tests |settings2failed (A146-01), theme1failed/2assertions (A146-02), CSV3passed|

Node22 взят из официального release archive; SHA256 сверён с SHASUMS256:
`f9ae3f7a1f6b2824904a30a5c9bb0b9cd9ef0d8fbc1f1c9545adaa5bc8f071b8`.
Native macOS arm64 проверки не подменяют LinuxCI/Windows/mobile.

## Fresh dependency inventories / первичные metadata

[Машиночитаемый inventory](../../docs/sessions/2026-12-11_task-0146-inventory.json)
содержит actual dependency versions, raw scoped audit outputs, hashes exports/
locks и17 первичных exact-version metadata responses (PyPI/registry.npmjs.org).
Frozen universal requirements exports проверены pip-audit отдельно под3.11 и3.12,
без deps resolver/update. Full и runtime scopes не смешаны.

| Scope | Packages / entries | Known raw records | Dedup advisory IDs |
|---|---:|---:|---:|
| Python3.11 runtime / full |60 /92|0 /0|0 /0|
| Python3.12 runtime / full |60 /92|0 /0|0 /0|
| npm full audit |245metadata total|0|0|
| npm omit-dev |5runtime lock entries (+root)|0|0|

npm omit-dev metadata всё ещё показывает полный dependency total245: это не
245runtime packages. Runtime closure React/ReactDOM/scheduler/PT Sans/material-symbols
отделена от build/dev. Zero known-feed records не означает отсутствие unknown
рисков, incidents или невозможность эксплуатации вообще. Hatchling build-system,
isolated hooks и CI actions не входят в эти project exports.

Primary [GHSA-6mq8-rvhq-8wgg](https://github.com/advisories/GHSA-6mq8-rvhq-8wgg)
и [GHSA-24c4-3p7v-29cm](https://github.com/advisories/GHSA-24c4-3p7v-29cm)
перечитаны через GitHub advisory API: affected<=3.13.2 и<=3.14.3,
patched3.13.3/3.14.4; lock aiohttp3.14.5 вне обоих. Текущая primary metadata
обоих даёт high (исторический severity текст не принят без проверки).
Exact PyPI aiogram3.22 metadata требует aiohttp<3.13; uv pip check на3.11/3.12
даёт единственный этот expected mismatch. Root override остаётся явным,
graph не назван upstream-supported. Pytest9.1.1/cap<9.2 и AnyIO4.14.2
сохранены; cleanup143/147 conditional/open/unassigned, здесь не исполняется.
Node exact engines/peers проверены strict install/ls; новый major/floor не введён.

## Handoff / CI / операции / ограничения

handoff.py использует stdlib/pathlib/UTF8/subprocess arrays/timeouts, запрещает
небезопасные session paths/symlink, проверяет clean main/fetch/branch/dependencies
при claim и exact SHA/PR/non-draft/check-runs+statuses с pagination при submit.
Tests CLI проходят в full suite. Claim этой сессии опубликован, submit требует
отдельного status commit и повторного полного CI; done/self-merge не выполняются.

YAML reviewed: contents:read, persist-credentials:false, fork-hosted fallback,
VDS gating, bounded timeouts15/20/5/10min, случайные localhost ports, tmpfs512/64MiB,
pytest-docker CI fixture не стартует второй Compose. ESLint lint0 — обязательный
шаг WebApp build. YAML routing не security boundary: постоянный self-hosted runner
сохраняет residual risk; require approval all external contributors — отдельный
репозиторный control. Live approval settings/runner filesystem/secrets/policy
этой сессией не проверялись. VDS smoke workflow не менялся и отдельно не запускался.
Version tags actions/images/hooks не объявляются immutable pinning.

Настоящего Windows run, Telegram Android/iPhone, native file/clipboard/download/
safe-area smoke, live nginx/production, restore drill и independent EXPLAIN нет.
Существующие history/freshness/ICS/undo/e2e/release tasks не считаются выполненными.
Новые findings не исправлены и не превращены в задачи этой сессией.
Точные PR/current-head и final-status CI ссылки передаются в session/PR/Issue105;
последующие product SHA не покрываются этим audited main автоматически.

Канонический handoff SHA3fed1e8 независимо проверен через GitHub: полный
[CI48653242081](https://github.com/nmetluk/whois-watcher/actions/runs/48653242081)
и [Handoff48653242133](https://github.com/nmetluk/whois-watcher/actions/runs/48653242133)
завершились success. Это отдельно от обязательного CI собственного audit PR.

## Повторение evidence

Frozen setup и localhost PG/Redis env — как в tests/integration/conftest.py,
только отдельные собственные services. Не использовать .env владельца.

```text
uv sync --frozen --python 3.11
uv run --frozen pre-commit install
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/integration/test_whois_intents.py tests/integration/test_whois_intent_diagnostics.py tests/integration/test_webapp_import_batch.py tests/integration/test_webapp_bulk_integration.py tests/integration/test_webapp_domain_ids_integration.py tests/integration/test_webapp_rate_limits_integration.py tests/integration/test_webapp_transfer_integration.py tests/integration/test_webapp_portfolio_integration.py tests/integration/test_webapp_reads_integration.py -q
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
uv run --frozen pre-commit run --all-files
npm --prefix webapp ci --ignore-scripts --engine-strict --strict-peer-deps
npm --prefix webapp ls --all
npm --prefix webapp test
npm --prefix webapp run lint
npm --prefix webapp run build
npm --prefix webapp audit --json
npm --prefix webapp audit --omit=dev --json
uv run --frozen python scripts/handoff.py validate
git diff --check
```

Дополнительные ordinary expected-behavior tests findings приведены ниже для
воспроизводимости; это текст evidence, не изменение product test suite.

```python
"""Temporary bounded audit checks; removed before audit-only publication."""
import csv
import io

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_LIMITS, WEBAPP_USER
from src.config.limits import Limits
from src.db.models import UserDomain
from src.services.csv_io import render_user_csv
from tests.unit.test_webapp_settings import make_user, store  # noqa: F401


@pytest.mark.parametrize("separator", ["\r", "\n", "\r\n"])
def test_csv_note_record_boundary(separator):
    row = UserDomain(domain="ordinary.example.com", note="line one" + separator + "line two")
    data, count = render_user_csv([(row, None)])
    records = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    assert count == 1
    assert len(records) == 2
    assert len(records[1]) == 8
    assert records[1][7] == row.note


@pytest.mark.parametrize("path,patch", [
    ("/settings", {"subdomainIntervalDays": 4}),
    ("/domain/23/settings", {"subdomain_check_interval_override": 4}),
])
async def test_settings_uses_active_limits(store, path, patch):
    @web.middleware
    async def identity(request, handler):
        request[WEBAPP_USER] = make_user()
        return await handler(request)
    app = web.Application(middlewares=[identity])
    app[WEBAPP_LIMITS] = Limits(max_subdomain_check_interval_days=3)
    app.add_routes(api.routes)
    async with TestClient(TestServer(app)) as client:
        response = await client.patch(path, json=patch)
        body = await response.json()
        assert response.status == 400, body
```

```tsx
import { StrictMode } from 'react';
import { expect, it, vi } from 'vitest';
import { render } from '@testing-library/react';
import App from './App';

it('releases the SDK theme subscription across StrictMode cleanup and unmount', () => {
  const callbacks = new Set<() => void>();
  const onEvent = vi.fn((name: string, callback: () => void) => {
    if (name === 'themeChanged') callbacks.add(callback);
  });
  const offEvent = vi.fn((name: string, callback: () => void) => {
    if (name === 'themeChanged') callbacks.delete(callback);
  });
  vi.stubGlobal('Telegram', { WebApp: { colorScheme: 'light', onEvent, offEvent } });
  vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})));
  try {
    const view = render(<StrictMode><App /></StrictMode>);
    expect.soft(callbacks.size).toBe(1);
    view.unmount();
    expect.soft(callbacks.size).toBe(0);
  } finally { vi.unstubAllGlobals(); }
});
```
