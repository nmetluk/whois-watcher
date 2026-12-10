# TASK-0136 — исправление active app bulk cap после review

Дата:2026-12-10. Исполнитель:Codex. Тот же [PR #90](https://github.com/nmetluk/whois-watcher/pull/90),
Issue #89, ветка task/0136-webapp-bulk-actual-count. Нового claim/PR нет.
Main17991fc86e0a41184b2a9fafd03b69ba2a052675 интегрирован обычным merge;
через CLI status in_review→claimed. Чужие/предыдущие checkout сохранены.
[Review](https://github.com/nmetluk/whois-watcher/pull/90#pullrequestreview-6278470511).

## Причина P2 и исправление

На прежнем head9b70ead handler передавал global get_limits() в BulkRequest.parse,
игнорируя WEBAPP_LIMITS public factory. Прежний cap test подменял global getter
после создания приложения, поэтому не защищал контракт active app Limits.

Сначала добавлены четыре ordinary HTTP cases с различающимися caps через
public create_webapp_app(settings=..., limits=...). До source fix все четыре
падали:на standalone и mounted active1/global200 давал200 вместо413,
active200/global1 давал413 вместо200. Это локальные autospec HTTP tests,
не production/external/нагрузочный repro.

Bulk handler теперь читает request.config_dict/WEBAPP_LIMITS; get_limits()
вызывается только если app config отсутствует. Изменён только этот reader,
service/repositories/default cap/request/response/auth policy не переделывались.

## Fixture и regression evidence

Общая HTTP fixture создаёт настоящие Limits модели до создания app. Standalone
передаёт их напрямую public limits=. Mounted сохраняет настоящий webhook root:
autospec wrapper вызывает оригинальный public subapp factory с limits=.
Запись app state после создания/неограниченный MagicMock вместо Limits не используются.
Global getter — autospec с другим cap, устанавливается до создания factories.

| Entry | Active cap | Global cap | IDs | Итог |
|---|---:|---:|---|---|
| standalone | 1 | 200 | [1,2] | 413batch_too_large |
| mounted | 1 | 200 | [1,2] | 413batch_too_large |
| standalone | 200 | 1 | [1,2] | 200processed0 |
| mounted | 200 | 1 | [1,2] | 200processed0 |

При413 проверены отсутствие business session, SQL/domain calls и audit.
При200 проверены scoped batch call/правильный envelope/audit. В обоих
направлениях global getter не вызван:regression отвергает и eager fallback.
Отдельный пятый HTTP case без WEBAPP_LIMITS подтверждает lazy global fallback.
Прежняя raw-cap-before-dedup проверка теперь задаёт active cap2 через public
factory, а не меняет global getter после создания. Default/env/dedup/empty/
actual count/ownership/rollback guards сохранены. Direct cancellation fixture
содержит реальный typed app Limits context; CancelledError не подавляется.

## Проверки

```text
uv run --frozen pytest tests/unit/test_webapp_bulk.py tests/unit/test_webapp_domain_ids.py -q
uv run --frozen pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0136-py311 uv run --python 3.11 --frozen pytest tests/unit/test_webapp_bulk.py tests/unit/test_webapp_domain_ids.py tests/unit/test_webapp_auth.py -q
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
python3 scripts/handoff.py validate
npm test
npm run build
```

Сервисы — только собственные временные localhost PostgreSQL16/Redis7 на
случайных ports с synthetic CI env; npm команды в webapp. Python3.11/3.12
используют прежний frozen lock. Локально3.11:52 passed (4.25s), frontend153
passed/build. Ruff/Black/mypy180 modules/handoff141 задач зелёные.
Полный Python3.12 PostgreSQL/Redis suite:1924 passed (103.22s). Fresh-process
signed strict-warnings gates2/2 на3.11 и3.12. Опубликованный CI фиксируется ниже.

## Границы и передача

Существующий bulk service/batch SQL/RETURNING/count/transaction/post-commit audit,
helper/client и single group semantics не менялись. Lock/override/RequestKey/
ID/auth/HMAC/TTL/CORS/workflows/VDS/schema/icon assets и очередь сохранены.
Production/external/нагрузочные проверки, deploy/merge и TASK-0139 не выполнялись.
Новых вопросов по контракту нет. После code CI — submit с этим новым session,
отдельный status commit, весь CI конечного SHA и повторное review архитектора.

## Опубликованный code CI и повторный submit

Code head `2bcbaff512d4ebca65b78c200884fac6e7001f56`:
[полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48532329611) success —
1924 backend tests (223.29s),153 frontend tests/build, Ruff/Black/mypy и
настоящие PostgreSQL/Redis contracts.
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48532329519) success.
CLI submit с новым session проверил этот опубликованный head/PR/report/checks
и сохранил validated_head_sha code head. Далее отдельный status commit должен
пройти полный CI; exact final SHA/checks передаются в PR/сессию архитектора,
без повторного submit ради SHA коммита статуса.

Hooks файлов коммита зелёные. Собственные PostgreSQL/Redis повторного review
остановлены после локальных проверок; чужие сервисы/checkout не изменены.
Предыдущий отчёт сохранён как история, source/service/repositories/client
вне active Limits fix не переделывались. PR не мержился, deploy не выполнялся.
