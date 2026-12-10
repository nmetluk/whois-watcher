# Gate review TASK-0138 — направление согласовано, pacing требует revision

Дата:2026-12-10. Роль:архитектор. Draft PR #96 / Issue #95.
Проверен docs head `ebb4cf607f84639bc422c6ac35f09bb471a58450`.
[Review/решения](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282255119),
[проект](https://github.com/nmetluk/whois-watcher/blob/ebb4cf607f84639bc422c6ac35f09bb471a58450/docs/outbox-design.md).
Схема/протокол ещё не одобрены для migration/implementation. Draft не слит,
task claimed/ADR proposed, F04 open. Это review документов, не готового outbox.

Прочитаны весь ADR047/design/session, DDL/constraints/indices, caller matrix,
publisher/consumer/receipt/lease/crash/retention/rollout/downgrade/test plans.
Сверены get_session commit ordering, DomainService/WhoisFacade/Wishlist/
download/move paths, check_domain cache helpers/lock/fanout/timeout/scheduler/
cache cleanup. Frozen ARQ0.28 enqueue_job/status source прочитан независимо:
None также от result key/WatchError, Redis status не SQL processing receipt.

Ровно6 docs/handoff paths изменены, product/schema/tests/locks/workflows
не менялись, validated_head_sha не выставлен. [Baseline CI](https://github.com/nmetluk/whois-watcher/actions/runs/48569213885)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48569213841)
подтверждены checks/логами:1991 backend,337 frontend, PostgreSQL/Redis/lint/
types/build success. Локально handoff validate141/diff check прошли. Новые
runtime/concurrency/Redis/TLS/production experiments не запускались: ниже
статический counterexample к proposed protocol, не production incident.

Согласованы основные решения пяти групп: per-subscription/no-coalescing,
completion=actual attempt success/error + cache/receipt atomic commit, не
Telegram/exactly-once; FK opt-out/parent pin/RESTRICT/terminal retention7d/
no historical backfill с cutover-only ограничением старых NULL next_check_at;
epoch/token fencing/Job-vs-None reconciliation/minimal hooks как направление;
все transactional bot/download paths, actual RETURNING IDs/Wishlist parent/
duplicate/warm alignment/сохранение W при failed move; прежние statuses/
counters и honest pending/opt-in commit_unknown без request-history table.
Общий get_session и API admission TASK-0142 не переписываются/не обходятся.
Additive migration/drain-safe downgrade допустимы только после concrete gate.

P2: DB due timestamps t+index*1s + publisher tick5s/batch20/concurrency4 не
сохраняют первоначальное разнесение download jobs. При коротком commit t+0.2
первый tick t+5 получает offsets0…5 уже due и enqueue без ARQ defer: несколько
parents eligible одновременно. Long commit усиливает эффект. Нынешний helper
после commit задаёт _defer_by=index*1s. Нужен concrete durable batch/eligibility
plan с persisted identity/ordinal/anchor отдельно от mutable lease/retry
timestamp, DDL/transitions/restart/reconcile и будущими tests. Глобальный
lookup rate-limit/новый SLA/устранение всего overdue worker backlog не требуются.

Cancellation clarification: неизвестный commit outcome не разрешает подавить
CancelledError в обычный503/CommitUnknownError. После cleanup сохранить
cancellation control flow, diagnostic context без ложного rollback/success/
replay. Distinguish cancellation до/во время commit, confirmed rollback,
ambiguous commit и known commit+publisher failure в протоколе/test plan.

Результат опубликован в review, task/STATE/ACTIVE: продолжить только docs
первой фазы в том же draft PR/claim/ветке, обычный merge main, новый session/
current SHA CI и повторный gate. Принципы повторно согласовывать не нужно.
Код/новые миграции/experiments/submit/in_review/done/merge/deploy не разрешены.
Остальная очередь/guards/locks/override/VDS/schema/assets сохранены,
production не обновлялся.
