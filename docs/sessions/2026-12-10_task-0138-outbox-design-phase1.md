# TASK-0138 — фаза1, proposed ADR/schema gate

Дата:2026-12-10, исполнитель Codex. [Issue #95](https://github.com/nmetluk/whois-watcher/issues/95).
Inspected/fetched main `2c1a17e549ad000322d4782dd94ad7106fd9e1a5`, clean собственный
clone; hooks frozen Python3.12 установлены; claim `947ae88` опубликован CLI в
`task/0138-webapp-queue-commit-boundary`. Прежние и чужие checkout сохранены.
Полный TASK/AGENTS/CLAUDE/handoff README/ACTIVE/STATE/EXECUTOR/Issue прочитаны.

## Результат первой фазы

[ADR047 proposed](../decisions.md#047-durable-whois-check-intent-на-dbqueue-boundary-task-0138)
и [детальный design](../outbox-design.md). Номер047 проверен по свежему main:
последний ADR046. Рекомендуется один reviewable вариант: per-subscription
WHOIS intent без cross-intent coalescing, с SQL processing receipt.
DDL существует только в Markdown, новая schema не создавалась.

Inventory построен через rg по DomainService/WhoisFacade constructors,
add_for_user/enqueue_check/check_domain enqueue/bulk_add/bulk_ensure/create_task
и чтение каждого caller. Указаны настоящие owner S, rows/cache/order/statuses,
parent/original identity, cold/warm/duplicates, proposed I/публикация/response.
Собственного list-add caller не найдено: list service read-only, последующие
WHOIS follow действия принадлежат whois._track. Не выдумывается несуществующий
callback. Bot download post-commit create_task включён в обязательную миграцию
writer paths, не оставлен исключением. Direct scheduler/notification refresh/
sync refresh и независимые subsystem tasks явно отделены с ограничением гарантий.

Основные source pointers:

- src/db/session.py:get_session — commit после yield/rollback/close;
  src/services/domains.py:add_for_user — duplicate до квоты, warm expiry cache
  added, иначе parent ensure/enqueue до commit;
- src/services/webapp_wishlist.py:add — new Wishlist всегда enqueue parent,
  включая warm, duplicate до quota; bot/handlers/wishlist.py:_add_to_wishlist
  отличается quota-before-duplicate/original cache/warm no-enqueue;
- src/bot/handlers/{add_remove,whois,subdomains,wishlist,download,list_domains}.py —
  все mutations/read constructors, callbacks, move removal и volatile download;
- src/bot/webapp/api.py и services/webapp_transfer.py — transaction scopes,
  counters/controlled errors, required queue DI; API rate_limits.py отдельно;
- src/tasks/check_domain.py — parent lock skip return, cache commit внутри
  success/failure helpers до notification fanout; arq_config.py — startup/
  cron registration/job_timeout60/keep_result0;
- frozen installed ARQ0.28.0 connections.py:enqueue_job и jobs.py:info/status —
  реальный None также от result key/WatchError, status не SQL receipt.

Новых runnable experiments/tests/source changes нет. ARQ source прочитан из
установленного frozen окружения, внешние запросы к registry/WHOIS/Telegram/
production не выполнялись. `uv run --frozen alembic heads` (не upgrade) дал
единственный `20261206_mute_ip_same_ns`. Миграционный head не угадывался.

## Конкретные решения на архитектурное review

1. Durable at-least-once **попытка**: success либо persisted WhoisError+receipt
   в одном SQL commit; не обещание свежего успеха/Telegram delivery. Redis Job/
   None/result и parent-lock skip не ack. Разные subscribers не coalesce,
   повторы lookup допустимы, overhead/tradeoff названы явно.
2. Схема одной таблицы с typed fields/FK/CHECK/unique/partial indexes; cancellation
   при deletion, parent pin/RESTRICT, только terminal retention7d; **нет backfill**
   исторически потерянных ephemeral jobs, cutover-only новая гарантия.
3. Bounded publisher/startup cron, leases/epoch CAS, stable job IDs/actual None
   reconciliation, SQL cache+receipt hooks и consumer fencing; Redis loss/expiry/
   crash windows не стирают accepted intent. Backoff не dead-letter drop.
4. Coverage всех transactional writers, bot download actual inserted IDs и
   persisted pacing1s, bot Wishlist parent/duplicate/warm alignment, failed move
   не удаляет Wishlist. Original DNS/SSL/email и subscription identity сохранены.
5. Прежние statuses/import counters и честный pending UX. API admission503 до
   business write не меняется; publisher failure после commit — иной слой.
   Неизвестный DB commit outcome предлагается отличать code commit_unknown и
   честным RU/EN сообщением от confirmed rollback/publisher outage; новый code
   требует этого gate, не реализован. Дальнейшие touch list/migration/rollout/downgrade и deterministic test matrix
   заданы конкретно, без схемы history/outbox для уведомлений.

Все решения остаются proposed; открытые вопросы/ссылка добавлены в STATE без
смены очереди/ACTIVE/статусов чужих задач. Запрашивается review перечисленного
варианта, не повторное согласование уже принятой durable intent гарантии.

## Проверки и gate

Локально: handoff validate, относительные Markdown links, diff/scope check и
hooks. Полный CI существующего baseline (PostgreSQL/Redis1991 backend и337
frontend/build) проверяется на опубликованном актуальном SHA. Новая схема
не исполняется даже локально; CI использует только прежние migrations/tests.
Точные PR/CI evidence добавляются после публикации, task остаётся claimed.

Изменяемые пути только docs/{decisions,outbox-design,sessions}, собственные
TASK0138/INDEX через CLI и разрешённый STATE proposal note. Product src/webapp/
config/models/repos/publisher/worker/tests/migrations/scripts/locks/workflows/
VDS/auth/rate/assets неизменны. Только synthetic examples. Production/external/
load/Telegram-network/mobile/schema execution/deploy/self-merge не выполнялись.

**Остановка на gate обязательна по каноническому task:** «Оставить task claimed;
не выполнять submit ... и не начинать migration/product changes». После явного
решения архитектора продолжение в том же task/branch/PR; второго claim/PR нет.
Это не завершение TASK-0138 и не разрешение на миграцию.

## Публикация design gate

Единственный [draft PR #96](https://github.com/nmetluk/whois-watcher/pull/96).
CLI status claimed записал PR/session без submit/in_review/done. Все артефакты
опубликованы, product paths не менялись (diff к inspected main содержит
только docs/decisions.md, docs/outbox-design.md, этот session и handoff
TASK0138/INDEX/STATE). Последний metadata/docs commit проверяется полным CI;
точный SHA/CI evidence даётся в PR/Issue #95 и архитекторскую сессию, без
дополнительных commit ради самоссылки на свой SHA. На gate остаёмся claimed.
