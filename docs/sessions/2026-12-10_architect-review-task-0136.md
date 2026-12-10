# Ревью TASK-0136 — active app bulk limit

Дата:2026-12-10. Роль:архитектор. PR #90 / Issue #89.
Проверен final head `9b70eadbd7d73ad4399339fdfa0bded96735eb9b`,
validated code `b332e3dbee4b4e723e85a347fe46d1cbd3f7ab8c`.
[Review с P2](https://github.com/nmetluk/whois-watcher/pull/90#pullrequestreview-6278470511).
PR не принят, merge не выполнялся.

Прочитаны source diff, session и новые tests: strict request contract,
RETURNING actual counts, scoped batch DELETE/INSERT SELECT/ON CONFLICT,
transaction/rollback, post-commit best-effort audit и client validation.
В этих частях блокирующих замечаний не найдено. Старые одиночные group
semantics сохранены; frontend helper не требует нового экрана.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48528201771)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48528201830)
подтверждены checks/логами:1919 backend,153 frontend, PostgreSQL/Redis,
Ruff/Black/mypy/build success. Локально независимо повторены32 bulk/ID unit
tests и7 frontend bulk fetch-boundary tests. Полный PostgreSQL/Redis suite
локально архитектором не повторялся.

## P2 — bulk handler игнорирует Limits приложения

Public create_webapp_app(settings=..., limits=...) сохраняет active Limits
в WEBAPP_LIMITS. Другие handlers читают request.config_dict, но bulk_actions
передаёт в BulkRequest.parse результат global get_limits(). Обычный localhost
HTTP repro с autospec repositories/session и тестовой identity middleware:

| Factory | Active cap | Global cap | IDs | Фактический результат |
|---|---|---|---|---|
| standalone | 1 | 200 | [1,2] | 200, processed0, business session открыта |
| mounted /api/webapp | 1 | 200 | [1,2] | 200, processed0, business session открыта |

Требуется413batch_too_large до business query/write. Это обычная проверка
конфигурационного контракта, без настоящей БД/внешних систем/нагрузки;
production default cap по этому repro не объявляется сломанным. Обратное
различие active/global может ошибочно запрещать допустимый batch.

Исправление: active Limits из request.config_dict/WEBAPP_LIMITS, fallback
только при отсутствии app config. Нужны HTTP tests обеих конфигураций на
обоих entry forms через публичный аргумент limits=, с no-business-session/
no-audit при413. Нынешний test monkeypatch global getter после создания app
маскирует ошибку. Env/default/raw-before-dedup и прочие guards сохраняются.

Review опубликован в PR; task/STATE/ACTIVE фиксируют продолжение того же
PR #90/ветки task/0136-webapp-bulk-actual-count. CLI in_review → claimed,
обычный merge main, новый session, code CI → submit → status commit → CI
конечного SHA → повторное review. Нового claim/PR/назначения TASK-0139 нет.
App code архитектором не менялся. Production deploy/миграций/данных нет;
locks/override/RequestKey/auth/workflows/VDS/schema и очередь сохраняются.
