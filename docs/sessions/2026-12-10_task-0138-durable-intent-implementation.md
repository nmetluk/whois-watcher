# TASK-0138 — фаза 2: durable WHOIS intent, реализация

Дата: 2026-12-10. Исполнитель: Codex. Та же ветка
`task/0138-webapp-queue-commit-boundary`, [PR #96](https://github.com/nmetluk/whois-watcher/pull/96),
[Issue #95](https://github.com/nmetluk/whois-watcher/issues/95).

Прочитаны актуальные AGENTS/CLAUDE, handoff README/ACTIVE/STATE/task и
[разрешение фазы 2](https://github.com/nmetluk/whois-watcher/issues/95#issuecomment-7591123638).
Main `e2fb581e0f762169530582913d4ce67d4c7553d0` интегрирован обычным merge
`1c5b3b4c88aaf0ba907512693d95eef48934eaa2`. Новый claim/PR не создавался;
предыдущие и чужие checkout сохранены. ADR047 отмечен accepted-design по
[gate review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282855725);
это не приёмка реализации. F04 остаётся open до архитектурного review.

## Что реализовано

- Две согласованные таблицы intent/download header одной additive revision
  `20261210_whois_intents` от фактического head `20261206_mute_ip_same_ns`.
  CHECK/unique/FK/partial indexes соответствуют принятому DDL. Downgrade
  отказывает при active intent или незавершённом initial download cursor.
- Typed writer DI в DomainService/shared Wishlist service. Subscription/cache/
  intent разделяют AsyncSession; новые insert-returning-created методы не
  меняют прежние repository bool/count APIs. Повторный duplicate check и quota
  под user row lock; duplicate прежде quota, один intent на actual creation.
- Все mutation callers из design matrix: WebApp add/import/Wishlist; bot add,
  WHOIS track, subdomain track/track_all, Wishlist add/move, download confirm.
  Тёплый tracked cache со сроком не требует intent; новый Wishlist требует
  parent intent даже с тёплым кэшем. Failed move сохраняет Wishlist.
- Download сохраняет actual-created rows в исходном порядке, только холодные
  parent checks; без `create_task` publisher hook. Batch/ordinal/size и current
  epoch eligibility durable. Один unconfirmed head, future ARQ `_defer_until`,
  eligibility+600s minimum TTL, атомарные freeze/cursor/count/anchor.
- Publisher на существующем ARQ worker/cron/startup: bounded claim/RPC,
  SQL lease/token/epoch CAS, stable job ID и public Job.info/status reconciliation.
  Actual Job, None/live payload и kept results различаются; потеря Redis job
  или terminal result без receipt требует новой эпохи. Unknown RPC не replay.
- Consumer загружает identity/domain из SQL, stale epoch/token — noop; cache
  success/WhoisError и receipt фиксируются одной transaction. Parent mutex
  использует UUID nonce + compare-delete. Busy lock не означает completion.
  GC учитывает intent targets; terminal retention ограничена configured batch.
- Opt-in mutation session использует прежний sessionmaker; общий get_session
  сохранён. Confirmed DB failure даёт rollback, неоднозначный COMMIT — typed
  `503 commit_unknown`, CancelledError после bounded cleanup пробрасывается.
  Publisher outage после durable commit сохраняет pending, без fake rollback.
- RU/EN bot pending больше не обещает WHOIS через минуту. UI показывает typed
  commit_unknown через существующие owned error states, сохраняет input/File,
  не меняет counters на success и не повторяет mutation автоматически.
  TASK-0142 admission остаётся перед body/business SQL, отдельно от publisher.

Direct scheduler/refresh exceptions сохранены. Нет coalescing/history/backfill,
Telegram delivery guarantee или обещания глобального lookup SLA/сглаживания
ранее опубликованного overdue backlog. Runtime/Node locks, override/TASK-0143,
workflows/VDS, assets, auth/HMAC/TTL/CORS, rate policy не изменены.

## Проверки и evidence

Только собственные временные PostgreSQL16/Redis7 на случайных loopback ports,
синтетические данные и offline lookup substitutes. Новая миграция исполнена
только здесь; production/external/Telegram-network/load/deploy не выполнялись.

- Python3.12 frozen полный backend: **2046 passed**, включая migration round-trip,
  принятые 0104–0110/auth/rate/bulk/ID/portfolio/CSV/DENIC/callback guards.
  После этого отдельно проверены independent batches и partial publisher outage;
  итоговый набор/точный опубликованный SHA дополнительно проверяет GitHub CI.
- Итоговый целевой mutation/intent набор на3.12: **57 passed**.
- Python3.11 frozen transport/FSM/ARQ + mutation/intent gates: **59 passed**.
  Fresh-process first signed strict-warnings: **2 passed** отдельно на3.11 и3.12.
- Frontend: **345 passed**, production build и icon check прошли; locks/assets
  не изменены. Включены реальные Response/code/status и RU/EN screen/App
  сохранение input/File и явный retry после commit_unknown.
- Ruff, Black, mypy strict (**187 source files**) прошли; handoff validate
  **141 tasks**, diff whitespace чист. Hooks установлены.
- Full pre-commit all-files выявил два уже существовавших отсутствующих EOF:
  `design/webapp/v1/app/ds/logomark.svg` и чужой TASK-0090. Изменения hook к ним
  отменены, чтобы сохранить assets/очередь вне scope. Остальные all-files hooks
  прошли; перед commit применяются hooks только к изменённым файлам.

Основной новый gate: [реальные PostgreSQL/Redis/ARQ tests](../../tests/integration/test_whois_intents.py)
и [mutation cancellation/outcome tests](../../tests/unit/test_whois_mutation_session.py).
Детерминированные SQL clock/lease transitions и barriers проверяют:

| Граница | Доказательство |
|---|---|
| Writer | До commit invisible/no Redis; rollback T/C/I; concurrent duplicate, quota, IDN/parent; все bot writers и WebApp HTTP |
| COMMIT | Реальный COMMIT + потеря reply: новый Session видит T/I, signed standalone/mounted HTTP503; explicit retry не создаёт второй I |
| Cancellation | До/во время/после commit; исходный CancelledError, bounded stalled cleanup, separate confirmed SQL error |
| Publication | Actual Job, реальный None queued/deferred/in_progress, kept success/failure без receipt, Redis loss и lost reply; partial second RPC outage |
| Fencing | Competing SQL claims, expired lease/reclaimed token, late CAS0/stale epoch, mutex busy/new nonce и replay after completion |
| Receipt | Настоящий Worker и cache success/WhoisError; rollback обоих в настоящих branches; stale consumer не пишет cache/failure/receipt |
| Download | 5s virtual tick/long commit, future scores ≥1s apart, TTL, independent batches, reservation crash/rebase, ordinal holes, consumer-before-mark/count once |
| Schema/lifecycle | Catalog FK/CHECK/index checks, active downgrade refusal, subscription cascade, parent RESTRICT/pin, terminal-only retention |
| Admission | Настоящий signed Redis admission прежде stored pending; publisher ломается после commit. Missing admission прежний503/no business session |

Необходимость расширять согласованную схему/семантику не возникла. Открытых
архитектурных вопросов по этой реализации нет. До полного зелёного code CI
задача claimed, PR draft; затем стандартные ready/submit/status commit/final
exact-SHA checks. Результаты CI будут закреплены ниже при handoff.

## Сдача после зелёного code CI

Code head **`d27fffeaa7473667925a51ecd00b8f3c32941244`**:
[полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48588924600)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48588924722) — success.
Полный GitHub pytest: **2048 passed**; frontend: **345 passed**, build зелёный;
PostgreSQL/Redis, Ruff/Black/mypy входят в этот CI. Последняя проверка именно
опубликованного кода на Python3.11: **61 passed** transport/FSM/ARQ/intent.

PR #96 переведён в ready после этих checks. CLI submit подтвердил published
session/PR/зелёный code head и записал `validated_head_sha=d27fffe...`,
статус **in_review**. Этот отдельный status/evidence commit требует полного
CI нового SHA; submit ради SHA коммита статуса не повторяется. Финальные SHA/
checks закрепляются в [Issue95](https://github.com/nmetluk/whois-watcher/issues/95)
и PR после проверки, перед передачей архитектору. Self-merge/done/deploy нет.
