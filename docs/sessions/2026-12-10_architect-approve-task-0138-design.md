# TASK-0138 — повторный design gate пройден, назначена фаза 2

Дата: 2026-12-10. Роль: архитектор. Issue #95 / существующий draft PR #96.
Проверен docs head `8b13e381ce12b621b8f6a2efc9067ddfa45b80b8`.
[Решение review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282855725),
[design](https://github.com/nmetluk/whois-watcher/blob/8b13e381ce12b621b8f6a2efc9067ddfa45b80b8/docs/outbox-design.md),
[session исполнителя](https://github.com/nmetluk/whois-watcher/blob/8b13e381ce12b621b8f6a2efc9067ddfa45b80b8/docs/sessions/2026-12-10_task-0138-pacing-design-revision.md).

Ровно 7 docs/handoff paths против merged main ba46f19; product/schema/tests/
config/locks/workflows неизменны. PR open/draft, task claimed, validated_head_sha
отсутствует. [Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48578047157)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48578047136)
подтверждены API/логами: 1991 backend passed (260.55s), 337 frontend passed,
PostgreSQL/Redis/lint/types/build success. Локально на pinned docs checkout
validate141/relative links/diff check прошли; после проверки возврат на main.
Frozen ARQ0.28 _defer_until/score/expiry/Job.info/status source сверены.
Новые DDL/protocol/concurrency runtime tests на gate не исполнялись.

P2 закрыт в конкретном design: header UUID/count, ordinal/size, immutable
initial eligibility и current-epoch reservation отдельно от mutable backoff.
Serial unconfirmed head одной batch и SQL future slot до RPC + ARQ defer
сохраняют initial score spacing при healthy tick5 и delayed writer commit.
Restart назначает future slots только unpublished tail, confirmed prefix
не переносится. SQL atomically freeze/advance cursor/count/anchor; batch→I
lock order, epoch/token CAS и consumer-before-mark оговорены. Stale/noop
transport jobs допустимы, processed receipt/lookup completion не выдумывается.
Global lookup SLA/сглаживание всех previously-published overdue jobs не обещаны.

Cancellation clarification закрыта: pre/in/post-commit после bounded cleanup
сохраняется исходный CancelledError; ordinary commit_unknown503, confirmed
rollback и known commit+publisher failure разделены, без automatic replay.
Ранее согласованные per-subscription/no-coalescing/receipt/FK/retention/
cutover-only/no-backfill/caller coverage/Wishlist/failed move/pending решения
сохранены. Отсутствие runtime proof явно отделено от приёмки проекта.

Разрешена фаза 2 в той же task/branch/PR: product implementation по design,
одна additive revision двух таблиц от актуального head и её выполнение только
на собственных временных dev/CI PostgreSQL, bounded synthetic PostgreSQL/Redis/
ARQ tests по design5.1/10, RU/EN UI/bot contracts и минимальные worker hooks.
Каноническое назначение опубликовано в TASK/ACTIVE/STATE. ADR047 можно отметить
accepted-design со ссылкой на review, но код ещё не принят.

Task claimed, PR draft до готовности; non-draft/submit только после кода,
session и полного зелёного CI, затем отдельный status SHA снова проходит CI
и передаётся на архитектурное ревью. PR не слит, done не выставлен, F04 open.
Производственные данные/службы не читались и не менялись, deploy/migration
production не выполнялись и не поручены. Остальные tasks/guards/locks/override/
VDS/assets и release/fresh verified pg_dump gate сохранены.
