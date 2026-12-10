# TASK-0135 — Runtime security refresh и transport compatibility

Дата: 2026-12-10. Исполнитель: Codex. [Issue #85](https://github.com/nmetluk/whois-watcher/issues/85).
Baseline main: fc4637bc3a667c0dc45f6161c6bd2eefe4ac5170; новая собственная копия,
ветка task/0135-runtime-dependencies-transport-caps. Чужие checkout сохранены.
Hooks установлены через `uv run --frozen pre-commit install`.

## Результат и принятые решения

Обновлены Python runtime зависимости и связанные solver pins; запрещённые
ranges aiohttp устранены. Полная [triage matrix](2026-12-10_task-0135-dependency-triage.md)
содержит baseline/final inventory, 157 dedup runtime GHSA, affected/fixed,
первичные ссылки, условия применимости и остаточные dev/build записи.
Количество audit records не является количеством подтверждённых инцидентов.
Runtime audit final на Python3.11/3.12: 0 известных records; это не нулевой риск.

| Package | Baseline | Final lock |
|---|---|---|
| aiohttp | 3.12.15 | 3.14.5 |
| cryptography | 45.0.7 | 51.0.1 |
| dnspython | 2.8.0 | 2.9.2 |
| anyio | 4.13.0 | 4.14.2 / 4.16.0 (markers) |
| certifi | 2026.4.22 | 2026.11.20 |
| filelock | 3.29.0 | 4.4.2 |
| multidict | 6.7.1 | 7.2.1 |
| Pillow | 12.2.0 | 13.0.0 |
| pydantic-settings | 2.14.1 | 2.16.4 |
| urllib3 | 2.7.0 | 2.8.0 |

cryptography upper bound поднят до <52 для текущего stable51.0.1; реальные
DER/UTC/SAN/fingerprint и SSL invariants сохранены. Dev virtualenv21.3.3→21.17.2
нужен для runtime filelock4 (старый constraint <4); сопутствующие distlib,
python-discovery/packaging отражены в lock. Остальной dev tooling не обновлялся.
Project version остаётся0.16.0; устаревшая metadata самого проекта в uv.lock
0.15.2 приведена к pyproject0.16.0 без release bump.
SHA256 uv.lock: `ba4ea27172b8e3680327a89c823dcba809ee36a241d2471eedd95642103fb71d`.

### Явное metadata исключение

Обычный resolver выявил конфликт: aiogram3.22 допускает aiohttp<3.13;
новый aiogram с aiohttp3.14 требует Redis>=6.2, ARQ0.28 требует Redis<6.
[Решение архитектора](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580174098)
включено обычным merge main23cdc0e. Сохранены aiogram[redis]==3.22.0,
ARQ==0.28.0, Redis5.2.1, pydantic2.11.10. Единственный root uv override:
`aiohttp>=3.14.5,<3.15`, такой же direct requirement и exact lock3.14.5.
Extra, installed metadata и wheels не изменялись.

| Published requirement | Resolved | Проверка |
|---|---|---|
| aiogram3.22 aiohttp>=3.9,<3.13 | 3.14.5 | Известный разрешённый mismatch |
| aiogram[redis] redis[hiredis]>=5.0.1,<5.3 | 5.2.1 | Соблюдён |
| ARQ0.28 redis[hiredis]>=4.2,<6 | 5.2.1 | Соблюдён |
| aiogram3.22 pydantic>=2.4.1,<2.12 | 2.11.10 | Соблюдён |

`uv pip check` на3.11/3.12 сообщает ровно один aiogram→aiohttp conflict.
**Check не зелёный, graph не upstream-supported.** Других mismatches нет.
Frozen install и runtime compatibility проверяются отдельно. Создан только
open [TASK-0143](../../handoff/tasks/TASK-0143-aiohttp-override-removal.md)
для снятия исключения после совместимого upstream graph; номера сверены
с GitHub, follow-up не claim/не реализуется.

### Request context adaptation

aiohttp3.14 предупреждает при первой записи строкового request key; прежний
warnings=error превращал первый signed request в401/500. Публичный RequestKey
и причина проверены, [решение архитектора](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580459104)
включено обычным merge maince8abdb. В dependencies определены ровно два общих
typed RequestKey для User/WebAppAuthResult; auth/api и все fixtures используют
эти экземпляры. TYPE_CHECKING устраняет circular import, Any fallback нет.
Глобальный поиск старых request context readers/writers пуст.
Signed initData/JSON user, HMAC/TTL, user load/create/touch, saved language,
401/200, middleware order и CORS policy не менялись. Warning filters/private
once-key state и dual string fallback не применялись.

## Regression gates

- Настоящие Bot/AiohttpSession на собственном localhost fake Telegram API:
  getMe/sendMessage, малый BufferedInputFile multipart, controlled400/500/timeout,
  восстановление, native session close/reopen. Telegram/внешние API не вызываются.
- Настоящий inbound webhook/root/subapp factory/lifecycle: secret401/200,
  dispatcher/Bot/ARQ DI, health, unauthenticated WebApp401 и cleanup.
- Настоящие RedisStorage/FSM: state/data false round-trip, другие user keys,
  state/data TTL, isolation двух обычных задач, clear/close.
- Настоящий ARQ: pool/enqueue Job, duplicate None, worker ctx DI, result,
  startup/shutdown. ARQ0.28 вызывает deprecated Redis5.close: тест явно
  проверяет ровно ожидаемый DeprecationWarning через pytest.warns; глобального
  подавления предупреждений нет.
- Первые signed HTTP requests через standalone/mounted factory: User/profile
  и saved RU поверх device EN, signed firstName, DB username/counters,
  CORS и прежние missing/invalid/expired401. Gate отдельно в свежих strict-warnings
  процессах3.11/3.12. Обычные add/settings/language regressions сохранены.
- DNS real wire→resolver Answer→application DTO на малом A/NS ответе,
  существующие X509/WHOIS/direct/proxy/PSL offline/CSV tests.
- Малый compressed JSON через production root: decoded byte cap, отказ413
  до новой записи. Существующие file/multipart/chunked/count/rollback tests
  и 0104–0110/auth/ownership/DENIC/64-byte/Unicode CSV guards сохранены.

## Проверки и воспроизводимость

Все install/run/export команды используют frozen lock. Локально Python3.12.13
и3.11.15; 3.14 не заявляется. Для3.11 использован отдельный
`UV_PROJECT_ENVIRONMENT=/tmp/ww-0135-py311`.

```text
uv sync --frozen --python 3.12
UV_PROJECT_ENVIRONMENT=/tmp/ww-0135-py311 uv sync --frozen --python 3.11
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
python3 scripts/handoff.py validate
uv run --frozen --python 3.12 pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0135-py311 uv run --frozen --python 3.11 pytest -q
uv run --frozen --python 3.12 pytest tests/unit/test_webapp_auth.py -k first_signed -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0135-py311 uv run --frozen --python 3.11 pytest tests/unit/test_webapp_auth.py -k first_signed -q
uv export --frozen --no-dev --no-emit-project --no-hashes -o /tmp/runtime.txt
uv export --frozen --no-emit-project --no-hashes -o /tmp/full.txt
uvx --python 3.12 pip-audit --no-deps --disable-pip -r /tmp/runtime.txt
uvx --python 3.11 pip-audit --no-deps --disable-pip -r /tmp/runtime.txt
uvx --python 3.12 pip-audit --no-deps --disable-pip -r /tmp/full.txt
npm ci
npm test
npm run build
npm audit --json
npm audit --omit=dev --json
```

Тесты с сервисами требуют своих localhost PostgreSQL/Redis env, как в CI;
npm команды выполняются в webapp. Локально использованы отдельный PostgreSQL16
cluster и Redis7.4.12 на случайных loopback ports с синтетическими данными.
Redis собран из официального git tag7.4.12, commit
f9bc2f89232fa3fc6147ee732309d2616117b85e, без TLS; не production Redis.
HTTP download tarball вернул403, поэтому проверка tarball checksum не заявляется.
Нагрузочные/эксплуатационные сценарии и Redis benchmark не выполнялись.

Python3.12: полный suite1865 passed (PostgreSQL/Redis включены).
Python3.11:1817 unit +48 PostgreSQL/Redis integration passed (1865 всего).
Ruff/Black/mypy178 modules/handoff140 задач — зелёные;
frontend146 tests/build зелёные. Fresh signed gates —2/2 на каждой версии Python;
mounted path дополнительно выполнен первым в отдельном свежем процессе3.11/3.12
(1/1 каждый). Новый unit webhook тест изолирует DB dispose через autospec и
проверяет вызов: реальный DB engine не принадлежит этому unit transport тесту.
Hooks применяются к файлам коммита. Пробный all-files прогон обнаружил старые
отсутствующие EOF newlines в logomark.svg и TASK-0090; его автоматические
правки отменены как вне scope (icon assets менять запрещено). All-files
прогон не заявляется зелёным. CI точного head фиксируется после публикации PR.

## Ограничения и остаточные записи

Full Python audit: Black24.10.0 и pytest8.4.2,6 raw/4 GHSA остаются dev-only;
таблица с условиями/fix и deferred decision опубликована в triage. Не ignored
и не объявлены безопасными. Runtime export60 packages:0 records на обоих Python.
Node inventory:18 affected nodes (10moderate/7high/1critical), omit-dev0;
package-lock/Node/Vite/CI upgrade — TASK-0141/отдельное решение.
Static dist не выдан за Vite dev-server. Isolated build backend/OS/OpenSSL
stdlib вне requirements audit. Feed может измениться после даты снимка.

Workflow/VDS ports/tmpfs, Node lock, icon assets, API/auth/CORS/TTL policy,
DB schema/migrations и другие findings не менялись. Production-данные,
production services, deploy и merge не выполнялись. Открытых вопросов,
требующих нового source adaptation, сейчас нет; metadata исключение остаётся
явным и подлежит архитектурному review.

## Опубликованный code CI и submit

[PR #86](https://github.com/nmetluk/whois-watcher/pull/86).
Code head: `de33e93b557437a96bd611ec913b5f6c22ddcd7f`.
[Полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48512819861) — success:
1865 backend tests (216.56s),146 frontend tests/build, Ruff/Black/mypy и
PostgreSQL/Redis contracts. [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48512820013) — success.
CLI submit проверил настоящий опубликованный head, PR/report и все checks;
TASK-0135 переведена в in_review с validated_head_sha этого code head.
Следующий отдельный status commit должен пройти весь CI заново; его точный SHA
и final CI передаются в PR/архитекторскую сессию без повторного submit.

Инструменты локального снимка: uv0.11.16, pip-audit2.10.1,
Python3.11.15/3.12.13, Node26.0.0/npm11.12.1. CI использует неизменённый
Node22 и Python3.12 workflow; локальный Node не является сменой CI baseline.
Собственные временные PostgreSQL/Redis остановлены после завершения проверок;
чужие сервисы/checkout не изменены. Merge/deploy не выполнялись.
