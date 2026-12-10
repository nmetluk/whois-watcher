# TASK-0137 — Strict domain IDs и scoped detail/delete

Дата:2026-12-10. Исполнитель:Codex. [Issue #87](https://github.com/nmetluk/whois-watcher/issues/87).
Новая собственная чистая копия от main367eb8f6d3c3dd08ff8854a2d4b688f5007b6fc4;
claim7e6af58 опубликован через CLI. Ветка task/0137-webapp-domain-id-range.
Предыдущие/чужие checkout сохранены, hooks установлены frozen Python3.12.

## Исходный дефект и результат

До source changes обычный synthetic HTTP→PostgreSQL regression
`test_overflow_path_never_binds_postgres` воспроизвёл4 отказа:GET/DELETE,
standalone и production mounted root/subapp factories, signed initData,
ID9223372036854775808. Каждый ответ500 вместо404; asyncpg DataError:
`value out of int64 range`. Это локальная функциональная регрессия, не внешняя
проверка/нагрузочный сценарий. После исправления те же четыре cases проходят.

Общий `database_ids.parse_id` проверяет decoded path:1..19 ASCII decimal
characters до int(), затем `valid_id`1..2^63-1. Без sign/float/Unicode цифр.
Shared runtime validator принимает int и отвергает bool/float/string/None/
overflow; TypeGuard сохраняет точную типизацию callers. `group_fields`
реэкспортирует прежние публичные valid_id/MAX_ID без второй реализации;
portfolio group query использует тот же parser с прежними error outcomes.

GET/DELETE domain, GET/PATCH domain settings, legacy toggle и group membership
проверяют path до business session. Invalid path404 с прежним JSON error shape
соответствующего endpoint; foreign/missing404 остаются неразличимы. Вложенный
path group_id проверяется тем же parser, JSON group_id — strict validator.
User settings GET/POST/PATCH и auth policy не менялись.

`bulk.ids`:object/list, каждый positive bigint int, без bool/float/string
coercion и без пропуска плохих элементов; invalid400 до business SQL.
Nested bulk group_id также проверяется без coercion. Валидные existing calls
сохранены. Action/schema/count/cap/transaction redesign и processed=0 fallback
не менялись, F02 не закрывается:это TASK-0136.

Detail/DELETE lookup перенесены в scoped DomainRepository.get_by_id,
tracked subdomain membership — в existing bulk_existing_for_user.
Remove_by_id/update_owned_settings/get_by_id runtime guards отвергают invalid
ID без SQL. Сигнатуры не менялись, все src callers просмотрены через rg.
DELETE возвращает success после выхода из transaction/commit, False deletion
даёт404, removal/commit error не маскируется ok. Остальной bulk SQL остаётся
следующей задаче, новый ORM путь в handlers не добавлен.

## Regression evidence

Новые unit/HTTP tests используют настоящие standalone/mounted factories,
реальные ORM DTO и spec/autospec boundaries. Проверены0/MAX/MAX+1,
19-digit overflow/20-digit/80-digit ordinary invalid,20-char leading-zero
строка, negative/sign/fraction/exponent/Unicode digits/malformed path.
19-char valid leading-zero ID допускается контрактом. Invalid пути не
открывают business session; domain/cache queries не выполняются. JSON object/
list/types и mixed IDs не пропускаются/не приводятся, invalid не вызывает SQL.

PostgreSQL tests используют commit→новый AsyncSession и actual signed auth:

- MAX owned detail/settings/toggle и DELETE, foreign/missing/repeat404,
  nested ownership обоих концов связи; missing auth401 даже на invalid ID.
- DTO name/registrar/groups/rawWhoisSample/subdomains сохранены, positive ID;
  WHOIS от registrable parent, SSL/DNS/email от original subdomain, tracked
  subdomain marker scoped владельцем (чужой tracked не раскрывается).
- Committed DELETE удаляет запись и FK membership; чужая запись того же
  домена, Wishlist, shared WHOIS cache и другой свой tracked сохраняются.
  Valid bulk foreign delete не получает доступ, valid own membership работает;
  ложный bulk processed fallback намеренно не закреплён как исправленный.
- Direct repository invalid int/bool/float/string/None calls:0SQL по engine
  before_cursor_execute; autospec unit проверяет те же runtime guards.
- Unit remove False и removal/commit exceptions не возвращают fake success.

Все новые tests — обычные небольшие synthetic данные, без production/external
lookup, Telegram API, exploitation или resource-exhaustion tests.

## Проверки

```text
uv run --python 3.12 --frozen pre-commit install
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
python3 scripts/handoff.py validate
uv run --frozen pytest -q
uv run --frozen pytest tests/unit/test_webapp_domain_ids.py tests/integration/test_webapp_domain_ids_integration.py -q
uv run --frozen pytest tests/unit/test_webapp_auth.py -k first_signed -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0137-py311 uv sync --python 3.11 --frozen
UV_PROJECT_ENVIRONMENT=/tmp/ww-0137-py311 uv run --python 3.11 --frozen pytest tests/unit/test_webapp_auth.py -k first_signed -q
npm ci
npm test
npm run build
```

Сервисы для backend — собственные временные PostgreSQL16/Redis7 на случайных
loopback ports, synthetic env как в CI. npm команды в webapp. Полный Python3.12 suite:1891 passed (99.53s), PostgreSQL/Redis включены.
Python3.11:201 targeted ID/PostgreSQL/transport/FSM/ARQ/auth/add/settings tests
passed (13.00s). Итоги опубликованного CI фиксируются после открытия PR.
Целевые новые regressions:26 passed; финальный Python3.12 ID+transport/FSM/ARQ
набор:30 passed (4.37s), включая ordinary owned delete дополнение. Fresh-process signed strict warnings:
2/2 на3.11 и3.12; mounted path дополнительно выполнен первым в отдельном
свежем процессе на каждой версии (1/1). Frontend146 tests/build зелёные; Ruff/Black/mypy179 modules/
handoff141 задач зелёные.

## Границы

Frozen Python graph/explicit aiohttp override/TASK-0143, shared RequestKey,
auth/HMAC/TTL/CORS, Node lock/workflows/VDS/random ports/tmpfs, icon assets,
DB schema/migrations/cleanup/queue/notifications не менялись. Все0104–0110,
DENIC/64-byte callbacks/Unicode CSV и transport/FSM/ARQ regressions сохраняются.
TASK-0144 dev residuals остаётся open; dependency security refresh не повторялся.
Production данные/сервисы, deploy/merge и следующие задачи не затрагивались.
Новых архитектурных вопросов по контракту нет.

## Опубликованный CI и submit

[PR #88](https://github.com/nmetluk/whois-watcher/pull/88), code head
`85648b1e1f87181b473b1b3d3e83297364b5693f`.
[Полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48519887732) — success:
1891 backend tests (212.09s),146 frontend tests/build, Ruff/Black/mypy,
настоящие PostgreSQL/Redis contracts.
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48519887785) — success.
CLI submit проверил опубликованный head, PR/report и все checks, установил
in_review/validated_head_sha code head. Следующий отдельный status commit
должен пройти весь CI заново; exact final SHA/checks передаются в PR/сессию
архитектора. Повторный submit ради SHA коммита статуса не выполняется.

Hooks файлов коммита зелёные. Python3.11.15/3.12.13; lock SHA256
`ba4ea27172b8e3680327a89c823dcba809ee36a241d2471eedd95642103fb71d`
совпадает с принятой baseline. Source get_by_id/update/remove signatures
сохранены; grep callers и оставшегося SQL подтвердил, что в API только
отложенный bulk SQL TASK-0136, detail/DELETE/subdomain query вынесены.
Собственные временные PostgreSQL/Redis остановлены после проверок;
чужие checkout/сервисы, production и предыдущая task-ветка сохранены.
