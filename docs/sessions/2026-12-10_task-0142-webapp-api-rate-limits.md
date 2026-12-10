# TASK-0142 — shared WebApp API admission

Дата:2026-12-10. Исполнитель:Codex. [Issue #93](https://github.com/nmetluk/whois-watcher/issues/93).
Новая собственная чистая копия от main `327a25c30243d9752e09496b4feff49dcae7f2d9`.
Frozen Python3.12 hooks установлены; CLI claim `34e4741` опубликован в
`task/0142-webapp-api-rate-limits`. Прежние и чужие checkout сохранены.
Полный контракт TASK/AGENTS/CLAUDE/handoff/ACTIVE/STATE/Issue прочитан.

## Исходный дефект и результат

В исходном api.py после auth/CORS был лишь Optional rate limit hook comment,
без HTTP admission. Bot throttling/общие portfolio quotas не защищали эти
API attempts. Новый signed factory regression проверяет fail-closed503 при
отсутствии Redis. При временном удалении только нового middleware из factory
он падает по точной причине `assert 404 == 503`: запрос принят до прежнего
invalid-ID handler. Это воспроизведение отсутствовавшего gate, не ошибка
mock/config/auth. Source восстановлен в finally; мутации не опубликованы.

После успешного initData auth/user load/touch/create работает отдельный
middleware до body parsing/business session/queue/audit. Берётся только
request[WEBAPP_USER].id. HMAC/TTL/401/identity/middleware auth order не менялись.

Generic GET/HEAD→read120/60s; POST/PATCH/PUT/DELETE→write30/60s. Named matched
POST add/Wishlist делят add100/3600s; POST import расходует import5/86400s
за запрос/файл; GET/HEAD export дополнительно расходует export5/60s. Никаких
per-URL/query/domain counters, raw substring matching или import per-row
add accounting. Accepted invalid payload/404/405/501/queue failure остаются
attempts. OPTIONS и root health/static/webhook исключены с прежними routing/
auth/CORS outcomes. HEAD responses имеют пустое тело.

Все новые read/write/export counts/windows/timeout/unavailable retry в positive
Limits/env. Active WEBAPP_LIMITS важнее global getter. Root public factory
дополнен необязательным limits= и передаёт тот же active Limits subapp и
transport cap; это убрало старый monkeypatched wrapper из bulk/ID fixture.
Полная конфигурация и policy: [docs/webapp-rate-limits.md](../webapp-rate-limits.md),
ADR043 и .env.example обновлены. Нулём limiter не отключается.

## Redis / атомарность / lifecycle

Root кладёт существующий borrowed Redis[str] (decode_responses=True) в typed
WEBAPP_REDIS до mount. Subapp создаёт один RedisApiRateLimiter на application;
не создаёт/не закрывает pool на request. Root остаётся владельцем close.
ARQ/FSM и их lifecycle не менялись. Standalone принимает явный redis=;
rate_limiter= допускает typed application/test DI. Missing default Redis —503,
без memory fallback или production bypass.

Namespace webapp:rate:v1:<user>:<class> отделён от bot counters/FSM/ARQ, не
содержит initData/domain/query/notes. Одна EVAL операция обрабатывает максимум
два бюджета. Все arguments/key types/canonical integer counters/обязательные
TTL читаются и валидируются до первой записи. В том числе отклоняется `01`:
он выглядит числом в Lua, но непригоден для Redis INCR; нельзя сначала
создать generic key и лишь потом получить runtime error на narrow key.
Lua rollback не предполагается. Script result также проверяется на точную
форму/тип, без bool/string/coercion.

Fixed TTL начинается с первого admitted request каждого класса. Existing
INCR сохраняет TTL; отказ не продлевает TTL и не списывает никакой другой
budget. Retry-After = ceil(max TTL исчерпанных budgets /1000), минимум1s на
границе истечения. Малые тесты управляют PEXPIRE только собственных keys;
проверки TTL/ceil используют before/after bounds, не performance threshold.

429rate_limited и503rate_limit_unavailable имеют no-store/positive Retry-After;
unavailable retry default5s, operation timeout default1s. При Redis missing/
down/timeout/script error/bad state/result gate закрыт, handler не выполняется.
Raw Redis exception/address/SQL/initData в ответ не попадают. Cancellation
не подавляется. При неоднозначном сетевом результате counter мог быть списан;
нет refund/повторного EVAL/автоматического HTTP mutation replay. EVAL не
зависит от local SHA cache, проверен после SCRIPT FLUSH.

App/client recreation на том же Redis продолжает те же counters. Потеря
Redis данных может сбросить окна; durable quotas/outbox не обещаются.
Production Redis configuration не менялась. Сетевой down regression использует
собственный bound-not-listening localhost socket, не внешний адрес/production.

## Frontend

requestResponse сохраняет status/code/validated positive Retry-After в ApiError;
машинные сообщения прежних callers остаются прежними (401 локализован как
раньше). Missing/malformed error JSON/header не даёт fake success/NaN.
Только точные429rate_limited и503rate_limit_unavailable показываются через
RU/EN presenter. Queue503 не подменяется limiter outage.

Передача reason в существующие owned error states охватывает portfolio,
dashboard/statistics/calendar/alerts и alert detail navigation, profile/settings,
groups/membership/domain settings, Wishlist, add, import/export и domain
refresh/subdomain add. Boolean-only states больше не теряют rate metadata;
field-specific error maps сохранены с отдельным reason. Presenter использует
текущую/saved locale при render, без глобального banner/toast в fetch layer.
Необязательный background saved-language bootstrap App по-прежнему не
создаёт отдельного глобального error state; owned screen requests показывают
свой guarded retry.

Input/File/query/filter/sort/group/page/form сохраняются, pending освобождается;
нет false added/saved/deleted/download success. Retry — только явное действие,
без timer/automatic mutation resubmit. Existing generation/unmount guards
сохранены; local domain refresh/subdomain add также имеют guarded error/retry.
Detail DTO/portfolio strict reader/backend wire не переписывались. В CORS
добавлен только expose Retry-After рядом с Content-Disposition; origins/
credentials/method policy прежние.

## Проверки

- 65 новых backend cases: positive/env config; все registered method/route
  families на standalone/mounted signed factories; independent literal expected
  budgets (не вызов той же classification function как oracle); HEAD/body,
  query/unmatched/405/TRACE/OPTIONS, active/global caps обоих направлений,
  missing/invalid/expired auth401 без limiter/business calls, absence of body/
  business session/queue/audit при429/503. Auth lookup допускается и проверен.
- Реальный собственный Redis7: N/N+1, user/class isolation, два clients/apps,
  recreated app/client, bounded3 concurrent admissions приcap1, no partial
  debit, admitted/denied TTL не sliding, ceil/max retry/window recovery, later
  key wrong-type/float/negative/text/huge/leading-zero/no-TTL states до write,
  invalid script args/result, cold/SCRIPT FLUSH path, controlled timeout/
  script error и настоящий localhost connection failure/recovery.
- Полный frozen Python3.12 PostgreSQL/Redis suite:1991 passed (112.48s).
  После добавления explicit HEAD/retained-window assertions те же65 rate tests
  повторно прошли (8.83s); production source не менялся.
- Frozen Python3.11:71 целевой test (65 rate + producer/transport/FSM/ARQ)
  passed (8.61s). Fresh-process signed strict-warnings gates:2/2 отдельно на
  Python3.11.15 и3.12.13, с явным typed admitted DI в старых auth fixtures.
- Frontend337 tests/20 files и build/tsc/icon check зелёные. Новые60 cases:
  actual Response bytes/headers/code/status/Retry-After/error JSON, RU/EN read
  screen families, add/Wishlist input/manual retry/no false success, import
  File и настоящий export Blob/download, settings/domain prefs/groups/membership
  drafts, App saved locale, query/page/late/unmount guards. Прежние277 сохранены.
- Ruff/Black/mypy182 source modules, handoff validate141 задач, diff check зелёные.
  Первый full run выявил несовместимый старый wrapper factory в11 bulk/ID
  cases; wrapper заменён явным root limits=, все98 bulk/ID/rate targeted tests
  и последующий full1991 прошли. Failures не скрывались ослаблением assertions.

Основные воспроизводимые команды (synthetic CI env/свои PostgreSQL16/Redis7):

```text
uv run --python 3.12 --frozen pre-commit install
uv run --frozen pytest -q
uv run --frozen pytest tests/unit/test_webapp_rate_limits.py tests/integration/test_webapp_rate_limits_integration.py -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0142-py311 uv run --python 3.11 --frozen pytest tests/unit/test_webapp_rate_limits.py tests/integration/test_webapp_rate_limits_integration.py tests/unit/test_portfolio_wire_fixtures.py tests/unit/test_transport_compatibility.py tests/integration/test_runtime_dependency_compatibility.py -q
uv run --frozen pytest tests/unit/test_webapp_auth.py -k first_signed -q
npm --prefix webapp ci
npm --prefix webapp test
npm --prefix webapp run build
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
python3 scripts/handoff.py validate
```

Старые business fixtures явно inject `admitted_limiter()` с autospec Protocol;
conftest/global middleware bypass или skip отсутствует. Новые signed/Redis
gates защищают реальные public factories, production dependency и порядок.
Все callers новых optional factory signatures найдены через rg и проверены.

## Границы и evidence публикации

Сохранены0104–0110/portfolio whitespace issuer/DENIC/legacy echo/bulk actual
counts/active Limits/ID/RequestKey/auth/transport/FSM/ARQ/Unicode CSV guards.
Python/Node locks/workflows/VDS/tmpfs/random ports/schema/migrations/icon assets/
HMAC/TTL/origins не менялись. Явный aiohttp override/TASK-0143 сохраняет прежнее
честное metadata exception; upstream-supported graph не объявляется.

Lock SHA256:
uv.lock `ba4ea27172b8e3680327a89c823dcba809ee36a241d2471eedd95642103fb71d`;
webapp/package-lock.json `1d54c6e378b0ae1149ce48c70a2d62a56ab4bcdae5ec166a1de05f320aae8c1d`.

Только обычные bounded synthetic локальные tests. Production/external/load/
Telegram-network/mobile проверки, deploy/PR merge/следующие задачи не выполнялись.
Новая схема/outbox/rate perimeter/auth optimization/import performance не
проектировались. Архитектурных вопросов по утверждённому контракту нет.
Опубликованный code CI/submit/final exact SHA evidence фиксируется после push.

## Опубликованный CI и submit

[PR #94](https://github.com/nmetluk/whois-watcher/pull/94), code head
`84b8be232af836f8ef435cc53368490b65fe84b3`.
[Полный code CI](https://github.com/nmetluk/whois-watcher/actions/runs/48557463533)
success:1991 backend tests (251.74s),337 frontend tests/build,lint/types;
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48557463603) success.
CLI submit проверил PR/session/все checks именно этого head и записал
in_review/validated_head_sha. Следующий отдельный status commit должен
пройти полный CI; его SHA/checks передаются в PR/сессию архитектора без
повторного submit ради SHA коммита статуса.

Hooks коммита зелёные. Собственные temporary PostgreSQL/Redis остановлены
после проверок, чужие checkout/сервисы сохранены. Merge/deploy не выполнялись.
