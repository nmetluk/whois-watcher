# TASK-0138 — docs revision pacing/cancellation, повторный gate

Дата:2026-12-10, исполнитель Codex. Тот же claim/ветка
`task/0138-webapp-queue-commit-boundary`, [draft PR #96](https://github.com/nmetluk/whois-watcher/pull/96).
[Канонический review](https://github.com/nmetluk/whois-watcher/issues/95#issuecomment-7590232616),
[PR review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282255119).
Прочитаны обновлённые ACTIVE/STATE/полный TASK/архитекторский отчёт. Main
`ba46f19f9b6f65b2118f682674604488f2e263f9` интегрирован обычным merge `54310b7`,
без conflicts/force push/нового claim/PR. Предыдущие и чужие checkout сохранены.

## P2 — исправление конкретного протокола

Старый design сохранял лишь creator next_attempt_at=t+ordinal*1s. При commit0.2
и first tick5 offsets0…5 уже due, parallel enqueue без ARQ defer схлопывает
initial spacing. Это **статический counterexample**, не runtime/prod incident;
новых runnable experiments/tests не запускалось.

[Обновлённый design5.1](../outbox-design.md) задаёт один вариант:

- Минимальный download batch header плюс прежние per-subscription intents.
  Immutable UUID/count/ordinal/size, confirmed anchor/ordinal, last slot/cursor;
  per-epoch dispatch eligibility и frozen initial eligibility отдельно от
  mutable next_attempt_at/leases. DDL/CHECK/composite FK/unique/indices явные.
- Batch+actual created cold I пишутся в том же writer S; ordinals идут по
  исходному parsed input, не unordered RETURNING/cache parents. N=0 без header.
  Только batch dispatcher выпускает unconfirmed head; обычный discovery его
  исключает. Initial stream одной batch serial, до4 разных batches/ordinary
  операций concurrent, общий bounded20 RPC/tick. Это не global lookup limiter.
- Каждый current-epoch slot до RPC persisted в SQL: max(SQL now rounded ms+1s,
  last confirmed slot+ordinal gap*1s), затем `_defer_until` и TTL не раньше
  eligibility+600s. Healthy tick5 даёт scores6,7,8…, а long commit32/tick35 —
  36,37,38…, не прежние просроченные0…N. Next_attempt_at не является score.
- Actual Job либо validated live None и consumer-before-mark атомарно freeze
  initial slot/advance cursor/count/anchor. Все two-row operations batch→I,
  short SQL locks, network вне SQL lock. Cancellation holes/indexed skip и
  header retention/downgrade refs определены.
- Restart после accepted prefix сохраняет его slots; новый unpublished tail
  rebases от now+1s, не burst. При reservation без actual job — reconcile,
  retire epoch/CAS до новой future reservation. Late old publisher/consumer
  не меняют новую epoch/slot/cursor/cache. None/kept results не processing ack.
- Уже подтверждённая transport работа может overdue после worker downtime;
  её recovery не выдаётся за новый global pacing/lookup start SLA. Отсутствие
  harmless stale/noop transport jobs не обещается. В design есть diagrams и
  будущая deterministic matrix для healthy5s/delayed commit/concurrency/restart/
  RPC-vs-mark/consumer races/reconcile/TTL/holes.

## Cancellation clarification

Opt-in get_whois_mutation_session не подавляет CancelledError: bounded necessary
cleanup, затем bare raise исходной cancellation. До commit rollback; во время
commit diagnostic outcome может быть unknown, но не ordinary CommitUnknownError/
503. После known commit durable I остаётся, отмена не делает fake rollback.
Отдельно ordinary disconnect/controlled timeout→commit_unknown, confirmed DB
rollback→DB failure и known commit+publisher failure→stored pending. Никакого
automatic replay. Общий get_session остальных callers не переписывается.
Эти случаи разделены в protocol/crash matrix/future tests, не только в prose.

## Что сохраняется и что просим review

Пять основных направлений уже согласованы, повторного решения по ним не
запрашиваем: per-subscription/no-coalescing, attempt+cache/SQL receipt,
FK opt-out/RESTRICT/retention/no historical backfill, полный writer coverage/
Wishlist alignment/failed move preservation, honest pending/opt-in unknown
commit и отдельный TASK-0142 admission. ADR047 остаётся proposed; поправки
не означают schema gate passed/разрешение первой migration.

На повторном gate: конкретные pacing DDL/transitions/epoch/anchor/cursor,
initial-vs-recovery граница и cancellation propagation/matrix. Точные ссылки
PR/текущего SHA/CI и ответ на review публикуются в Issue95 и PR body.

## Проверки и ограничения

Handoff validate/relative links/diff/scope/hooks, затем full baseline CI
финального docs SHA (1991 backend/337 frontend/build). Это прежние tests/
migrations; новая предложенная схема не исполнялась. Runtime tests нового
pacing не заявляются: только future matrix и static protocol reasoning.

Изменения только ADR/design/новый session/свой CLI metadata+INDEX и необходимая
STATE proposal note. Product src/webapp/config/models/repos/publisher/worker/
schema/migrations/tests/scripts/locks/workflows/VDS/auth/rate/assets неизменны.
Свой task оставлен claimed, PR draft, ADR proposed, F04 open. Submit/in_review/
done не выполнялись. Production/external/load/Telegram-network/schema execution/
deploy/self-merge и следующие задачи не назначались и не выполнялись.

После полного CI proposal передаётся архитектору, затем остановка до явного
решения в Issue/PR. Реализация возможна только в том же task/branch/PR после
отдельного gate approval.
