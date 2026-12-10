# TASK-0136 — Actual bulk counts, validation и atomicity

Дата:2026-12-10. Исполнитель:Codex. [Issue #89](https://github.com/nmetluk/whois-watcher/issues/89).
Новая собственная чистая копия от mainb24d930355ea13f60f3b3f9ec53abdc89f4766bc;
claim4eeb080 опубликован CLI, ветка task/0136-webapp-bulk-actual-count.
Frozen Python3.12 hooks установлены, предыдущие/чужие checkout сохранены.

## Исходный дефект

До source changes signed HTTP→настоящий PostgreSQL regression через обе
production factories (standalone и mounted root/subapp) отправил delete с
двумя valid IDs:чужой существующий и missing MAX. Foreign row сохранился,
портфель владельца пуст, но response processed=2 вместо actual0. Оба теста
упали ровно на сравнении processed2/0. После исправления те же cases дают0.
Данные synthetic, внешние/production/нагрузочные проверки не выполнялись.

## Реализация

`BulkRequest.parse` проверяет object/unknown fields/action/ID list/group,
shared strict positive bigint valid_id. Malformed/non-object/unknown/read-only
fields400invalid_payload; missing/неподдержанный/non-string action400invalid_action
без echo; неверные IDs400invalid_ids; неверный group400invalid_group_id.
Action strip канонизируется. Delete не допускает group_id/extra fields.

`Limits.webapp_bulk_max_ids` default200 с положительным env override, пример
в .env.example. Raw array length (включая дубли) проверяется до dedup; cap
даёт413batch_too_large до business query/write. Dedup сохраняет порядок,
дубликаты не увеличивают processed. Empty ids[] — явный200 no-op;
add_to_group требует своего target даже для empty/no-matching batch.
Foreign/missing target одинаково404not_found. Valid mixed domain IDs меняют
только своё подмножество без per-ID disclosure; all foreign/missing→actual0.

Thin handler→service→batch repositories. В api больше нет SQL/ORM bulk DELETE.
DomainRepository.bulk_remove_by_ids делает scoped DELETE RETURNING;
GroupRepository.bulk_attach — один INSERT SELECT с ownership predicates обоих
концов, стабильным order и ON CONFLICT DO NOTHING RETURNING. Count — длина
реально возвращённых rows, включая0, без getattr/rowcount fallback. Repository
runtime ID guards сохраняют отсутствие SQL для invalid IDs. Одиночные
GroupRepository.attach/detach и их True/False semantics не менялись.

Одна business transaction/request. DB/flush/commit exception выходит из
session и вызывает rollback всего batch; handler вне transaction возвращает
503bulk_failed без SQL/params/str(exc)/ok/processed. CancelledError не подавляется.
Response success только после commit, прежний envelope с errors[].
Best-effort audit после commit содержит canonical action, actual processed и
raw requested count; IDs/payload не записываются. Audit failure не превращает
подтверждённое изменение в ложный business failure, success audit отсутствует
при business failure. Новой queue/outbox схемы не вводилось.

## Client

Grep bulkAction/callback callers нашёл только существующий helper, активного
bulk-screen caller сейчас нет. Новый экран не создавался. Helper получает
точные action/extra/ID/response types, защищает action/ids от extra, проверяет
actual nonnegative integer count <=unique requested и пустой errors[].
Malformed200 не выдаётся за success;400/413/404/503 проходят в прежний error path.
HTTP headers/auth/credentials сохранились; tests читают реальные response bytes/
JSON и outbound payload. Общий portfolio runtime validator TASK-0139 не менялся.
Новых пользовательских UI текстов нет, machine error codes используют прежний
error path и locales. Icon scanner ошибочно считал quoted protocol delete
именем иконки; literal action registry с TS literal types сохраняет wire value
без изменения scanner/manifest/font/assets. Build со штатным scanner зелёный.

## Regression evidence

- HTTP/autospec обеих entry forms:types/action trim/unknown fields/strict IDs,
  positive env/raw cap before dedup, empty, duplicates и actual0/1/N.
  Invalid payload/cap не открывает business session; shared ID guards сохраняются.
- PostgreSQL commit→новый AsyncSession:смешанные own/foreign/missing, duplicate,
  repeated delete/attach, own/foreign/missing target даже empty, реальные counts.
  DELETE cascade membership сохраняется; другой user/group, Wishlist и shared
  WHOIS cache остаются. Missing auth401 сохранён.
- Обычный concurrent attach в двух AsyncSession:results0/3, ровно3 новые связи
  и прежняя связь без duplicates. Без timing threshold/нагрузочного сценария.
- Query counts для1 и8 IDs:delete1/1 business query, attach2/2 (target lookup
  и batch INSERT). Auth user lookup/touch и best-effort audit отдельно;
  per-domain SQL loop отсутствует, портфель целиком не загружается.
- Real DB controlled error после DELETE, injected flush/commit failure после
  изменения и attach error после INSERT:503, весь batch rollback, все8 tracked
  rows и прежняя membership сохраняются; success audit не вызывается. Commit
  fault — управляемый test hook с rollback, не моделирование production crash.
- Ошибка audit после настоящего commit не меняет success/committed state.
  Unit проверяет cancellation и точный audit order/count/requested.
- Старый ID regression обновлён только под явно уточнённые bulk error codes;
  строгие404/400/no-business-SQL/ownership guards не ослаблены.

## Проверки и воспроизводимость

```text
uv run --python 3.12 --frozen pre-commit install
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
python3 scripts/handoff.py validate
uv run --frozen pytest -q
uv run --frozen pytest tests/unit/test_webapp_bulk.py tests/integration/test_webapp_bulk_integration.py -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0136-py311 uv sync --python 3.11 --frozen
UV_PROJECT_ENVIRONMENT=/tmp/ww-0136-py311 uv run --python 3.11 --frozen pytest tests/unit/test_webapp_bulk.py tests/integration/test_webapp_bulk_integration.py tests/unit/test_webapp_domain_ids.py tests/integration/test_webapp_domain_ids_integration.py tests/unit/test_transport_compatibility.py tests/integration/test_runtime_dependency_compatibility.py tests/unit/test_webapp_auth.py tests/unit/test_webapp_add_domain.py tests/unit/test_webapp_settings.py -q
uv run --frozen pytest tests/unit/test_webapp_auth.py -k first_signed -q
npm ci
npm test
npm run build
```

Сервисы — отдельные собственные localhost PostgreSQL16/Redis7 на случайных
ports с synthetic CI env; npm команды в webapp. Python3.11.15/3.12.13.
На3.11 targeted229 passed (22.53s); финальный bulk3.12 targeted28 passed
(5.95s). Fresh-process signed strict-warnings2/2 на обоих Python, отдельный
mounted-first1/1 на каждой версии. Frontend153 tests/build зелёные;
Ruff/Black/mypy180 modules/handoff141 задач зелёные. Полный final Python3.12 suite:1919 passed (101.11s), настоящий
PostgreSQL/Redis включены. Опубликованный CI фиксируется после создания PR.

## Границы

Frozen Python/Node lock/explicit aiohttp override/TASK-0143, shared RequestKey,
auth/HMAC/TTL/CORS, workflows/VDS/random ports/tmpfs, icon assets/schema/
миграции/queue/outbox/API rate-policy не менялись. Все0104–0110/ID/auth/
transport/FSM/ARQ/DENIC/64-byte/Unicode CSV guards сохраняются. Известный
aiogram→aiohttp metadata mismatch не скрывается, не назван supported graph.
Production данные/сервисы, deploy/merge и следующие задачи не затрагивались.
Новых архитектурных вопросов по контракту нет.

## Опубликованный CI и submit

[PR #90](https://github.com/nmetluk/whois-watcher/pull/90), code head
`b332e3dbee4b4e723e85a347fe46d1cbd3f7ab8c`.
[Полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48526919217) — success:
1919 backend tests (241.79s),153 frontend tests/build, Ruff/Black/mypy и
настоящие PostgreSQL/Redis contracts.
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48526919171) — success.
CLI submit проверил опубликованный head, PR/report и все checks, установил
in_review/validated_head_sha code head. Следующий отдельный status commit
должен пройти весь CI заново; exact final SHA/checks передаются в PR/сессию
архитектора. Повторный submit ради SHA коммита статуса не выполняется.

Hooks файлов коммита зелёные. Lock SHA256
`ba4ea27172b8e3680327a89c823dcba809ee36a241d2471eedd95642103fb71d`
совпадает с принятой baseline. Source grep подтвердил отсутствие bulk SQL
в API и per-domain SQL loop; одиночные attach/detach остались прежними.
Собственные временные PostgreSQL/Redis остановлены после проверок;
чужие checkout/сервисы, production и предыдущие task-ветки сохранены.
