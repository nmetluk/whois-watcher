---
id: TASK-0138
title: WebApp: согласовать DB и queue commit boundary
status: done
milestone: webapp-audit-followup
adr: 047
area: code
depends_on: [TASK-0134, TASK-0142]
branch: task/0138-webapp-queue-commit-boundary
owner: codex
session: docs/sessions/2026-12-10_task-0138-review-fixes.md
pr: https://github.com/nmetluk/whois-watcher/pull/96
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/95
validated_head_sha: ae830f142133220bd5037830252429017aa9ab99
merge_commit: e95601305286d4224b2a1975802094184da7d5fc
---

# TASK-0138 — WebApp: согласовать DB и queue commit boundary

**Severity:** medium. **Основание:** [F04 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

DomainService и WebAppWishlistService ставят check_domain в Redis до
выхода get_session(), который коммитит после yield. В import из двух записей
первый enqueue успешен, второй падает: DB rollback происходит, уже состоявшийся
Redis side effect не отменяется. Рабочая гонка/ложная доставка не доказаны.

Сначала согласовать с архитектором гарантию DB↔queue/recovery (ADR при новой
схеме). TASK-0107 исключал новый outbox; аудит не назначает его молча.
Простой перенос enqueue после commit без recovery нарушает прежний rollback
контракт при queue failure. Решение должно охватить add/import/Wishlist и
повторный запуск, сохраняя canonical parent, idempotency и обычный ARQ None.

## Проверки и DoD

Реальные PostgreSQL+Redis: enqueue/commit ordering, DB commit failure,
queue failure после первого успешного enqueue, retry/dedup и recovery
согласованного механизма. Обычные deterministic regression tests; worker
не должен зависеть от незакоммиченных rows. Сверить всех callers.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Архитектурное решение по гарантии — 2026-12-10

F04 принят как порядок вызовов до commit и потенциальный DB↔queue gap по коду.
Обычный mock enqueue=None означает допустимую дедупликацию ARQ; он не доказывает
созданную Redis job. Реальные race/crash/recovery должны проверяться отдельно.
Это уточнение доказательства не устраняет проблему общей atomicity двух систем.

Целевая гарантия — **durable intent + eventual at-least-once**, без обещания
exactly-once между PostgreSQL и Redis. Намерение check_domain фиксируется в той
же DB транзакции, что add/import/Wishlist; публикация только после commit,
с идемпотентной идентичностью и восстановлением после restart/Redis failure.
При DB rollback нет committed intent и publisher не публикует его. Внешние
задания не должны требовать незакоммиченные rows. Все callers DomainService/
Wishlist и canonical registrable parent должны быть перечислены в ADR.

Для реализации разрешено **спроектировать transactional outbox** отдельным
ADR внутри этой задачи; конкретная таблица/state/dedup/leases/retention,
publisher/cron/startup recovery и migration рассматриваются архитектором
в Issue/PR до реализации первой миграции. Это не history/events TASK-0111:
не хранить WHOIS snapshots/контакты/notes, не объединять subsystem redesign.
Прежний запрет outbox в scope TASK-0107 этим разрешением на проектирование
не распространяется на TASK-0138. Действующая схема/код сейчас не меняются.

API контракт меняется явно при реализации: после durable commit Redis
unavailable у publisher не означает rollback или «ничего не добавлено»;
сохранённый домен подтверждён как pending, intent будет повторён. DB/validation
failure сохраняет atomic import rollback. Misconfigured missing queue/required
DI — отказ до business write. Честно описать состояния/ответы UI и бота,
совместимость added/added_pending/already_tracked и Wishlist, не отправлять
ложный 503 после уже сохранённого добавления. Не переносить enqueue после
commit без durable recovery и не использовать удаление уже принятых jobs
как распределённый rollback. Stable job ID не заменяет DB intent/recovery.

Обычные deterministic PostgreSQL+Redis tests: реальная принятая Job и
отдельно None/dedup, commit failure, rollback batch, queue failure, restart
publisher, crash между publish/mark, повторная доставка/consumer idempotency.
Использовать управляемые barriers/короткие таймауты вместо timing races.
Новые production миграции/деплой не поручены. Актуальное назначение и
обязательная граница первой фазы — ниже.


## Назначение: фаза 1, конкретный ADR/schema proposal — 2026-12-10

Единственное назначение — [Issue #95](https://github.com/nmetluk/whois-watcher/issues/95).
TASK-0142 принят в PR #94, merge `b73450457fabb8fa5f86d6c4b2a29c4692f24c4c`.
Clean актуальный main/hooks/new claim --owner codex, отдельная ветка
`task/0138-webapp-queue-commit-boundary`, один PR для всей задачи.
Предыдущую ветку limiter/чужие checkout сохранить, другие задачи не брать.

Сейчас разрешены **только исследование исходников и конкретное предложение**.
Целевая durable intent + eventual at-least-once гарантия уже утверждена;
повторно спрашивать её не нужно. Конкретный schema/protocol ещё не принят.
Первые product/schema/migration changes НЕ назначены до письменного
архитектурного решения в этом Issue/PR. Новый outbox ещё нельзя называть
реализованным или F04 закрытым. Это не production deploy/backup gate.

### Deliverables и границы первой фазы

- Proposed ADR047 в docs/decisions.md: номер047 свободен на текущем main;
  перед append проверить свежий main/другие ADR, при коллизии сообщить.
  Статус proposed/на review, не accepted. Детальный schema/protocol/state/
  failure matrix можно вынести в docs/outbox-design.md со ссылкой из ADR.
- Полная таблица callers и границ DB/queue/ответов, конкретная предложенная
  схема с DDL в документации, state diagram/алгоритмы, migration/rollout/
  recovery/retention план и матрица будущих deterministic tests. Нужен один
  согласованный рекомендуемый вариант с аргументами, не список общих опций.
- Per-session отчёт docs/sessions/ с inspected main SHA, source pointers,
  решениями/допущениями/ограничениями и точными вопросами на gate. Только
  synthetic примеры, никаких production данных/инцидентов из предположений.

Не создавать Alembic revision, модели/репозитории/publisher/worker code,
новые runnable experiments/tests или зависимости. DDL/псевдокод в документе
допустим, исполнение/накатывание схемы нет. Не менять src/, webapp/, config/, migrations/, tests/, scripts/, locks/
workflows/VDS/auth/limiter/остальные задачи.
Свой task metadata и INDEX — через CLI; STATE только для необходимых открытых
вопросов/ссылки на proposal, не менять очередь/ACTIVE/статусы чужих задач.

### Обязательный source inventory

Перечислить каждый вход: DomainService.add_for_user/WhoisFacade.enqueue_check,
WebApp add/subdomain add/import/Wishlist, bot add/WHOIS add callbacks/list
adds/subdomains track/track_all, Wishlist add/move/notice callbacks. Проверить
все callers сигнатур через rg. Bot download сейчас bulk_add/bulk_ensure commit,
затем create_task(_enqueue_checks_with_delay) без durable recovery — также
рассмотреть явно. Прямые enqueue в scheduler/notifications/других tasks
пометить как включённые либо direct on-demand/cron вне scope с объяснением.
Исключения не должны оставлять transactional add/import/Wishlist на старом
enqueue-before-commit/fire-and-forget пути. Покрытие утверждается на gate.

Таблица: source/function/caller → owner transaction/session → changed rows →
cold/warm/duplicate policy → canonical registrable WHOIS target/original
subscription identity → нынешний enqueue/commit/response order → proposed
intent/publication/result. Сохранить duplicate-before-limit/квоты/
независимость Wishlist/added/added_pending/already_tracked/import counts.
Разницу старого bot Wishlist и WebApp warm recheck (сейчас всегда enqueue)
назвать явно и предложить согласованное поведение. WHOIS parent vs original
DNS/SSL/email identity сохранить, параллельные subsystem не переделывать.

### Что конкретно должно решать предложение

1. Минимальный WHOIS check intent, не универсальная event bus/history:
   table/columns/types/nullability/PK/unique/CHECK/FK/ON DELETE/indexes и
   точные payload/identity/source fields; без contacts/WHOIS snapshots/notes/
   tokens. Domain/user deletion/cache cleanup/pending work имеют явные
   semantics. Не прятать обязательные поля в бесконтрольном JSON payload.
2. Intent создаётся тем же AsyncSession/transaction, что subscription/import
   rows; при rollback/commit failure нет committed intent/публикации. Точные
   repository/service DI/signature changes, batch atomicity и missing required
   DI до writes. Не enqueue в hooks до commit/незавершённом create_task.
3. Что означает completion: durable intent/accepted queue job/фактический check;
   отличить at-least-once publication и processing/notification guarantees.
   Redis data loss/job expiry после publication, worker failure/kept ARQ
   result, необходимость ack/reconciliation должны быть решены явно. Не
   обещать exactly-once lookup/notification/доставку.
4. Stable identity/job ID и dedup/coalescing: несколько users/subdomains на
   один parent, concurrent adds/import/duplicates, повтор intent после уже
   выполненной job. Настоящая принятая Job и None — разные наблюдения;
   доказать, когда None подтверждает нужную работу, а когда нужен retry/
   status check. Existing direct jobs/kept results не должны терять новый
   committed intent. None mock не доказывает принятую Redis job.
5. Publisher process/lifecycle/startup+cron/recovery, bounded batch/concurrency/
   timeouts/next_attempt/backoff, leases/fencing/CAS/SKIP LOCKED и SQL indexes.
   Concurrent publishers/истёкший lease/поздний старый publisher не должны
   стирать новое intent/generation. Не держать длительный network I/O в DB lock.
6. Crash до commit, после commit до publish, после publish до mark, при worker
   processing/ack; restart/recovery/Redis reconnect и consumer idempotency.
   Явные transaction/cancellation boundaries. Backoff/terminal/cancel states
   не должны молча выбрасывать accepted intent/терять работу.
7. Retention/cleanup только завершённого/явно canceled intent, bounded backlog
   discovery и наблюдаемость без DB audit/Telegram spam на каждую попытку.
   Не обходить все50k domains/full WHOIS snapshots на publisher tick.
   Migration от настоящего Alembic head (узнать через alembic heads): single
   head, SQL defaults/PostgreSQL round-trip/данные/backfill/downgrade policy.
   Не терять pending work при downgrade; concrete plan на gate, не migration.
8. Явный API/bot UX contract после commit: stored pending не превращается в
   fake rollback/503 из-за publisher failure. При DB/validation failure
   import атомарно rollback; required DI missing до записи — controlled отказ.
   Cached added/duplicates/independent Wishlist semantics сохраняются.
   Новые DTO поля/локали/счётчики — только согласованно, без fake immediate
   lookup success/потери ввода/возможности retry.
9. TASK-0142 остаётся: API Redis admission unavailable даёт503 ДО business
   transaction и ничего не сохраняет. Outbox publisher может отказать ПОСЛЕ
   durable commit — это другой слой. Не обходить limiter/fail-closed ради
   демонстрации pending; разделить эти scenarios в контракте/tests.
10. Никакого subsystem redesign/history0111/import perf0140/global lint0141/
    dev0144/runtime override removal0143/production orchestration. Назвать
    минимальный touch list и breaking/compatibility decisions заранее.

### Gate первой фазы и продолжение

Открыть **draft PR** той же задачи с proposed ADR/design/session. Commit+push
всех артефактов, handoff validate/links/diff/hooks и полный CI актуального SHA
(существующие1991 backend/337 frontend guards остаются). Сослаться на draft
PR/design/session/checks в Issue95 и передать архитектору со списком конкретных
решений, требующих review. Можно записать pr/session через CLI status claimed.

Оставить task claimed; **не выполнять submit** (он требует non-draft/полной
готовности), не ставить in_review/done и не начинать migration/product changes.
На этом остановиться до архитектурного review. Это рабочий gate внутри
одного task/branch/PR, а не завершение TASK-0138/новая ветка/новый таск.
После явного решения архитектора в Issue/PR продолжить ту же ветку и PR в
утверждённом scope; только затем implementation/migration/tests и обычные
code CI→submit→status commit→CI final SHA→финальное review/merge.

Production/external/load/Telegram-network проверки, исполнение новой предложенной схемы/migration/
deploy/self-merge и следующие задачи в первой фазе не назначены. Существующий
CI с baseline migrations на synthetic DB допустим. Новые dev/CI
миграции разрешаются только отдельным gate decision; будущий production
deploy/migration всегда требует свежего проверенного pg_dump по AGENTS.md.


## Архитектурный gate review фазы1 — 2026-12-10

Рассмотрен [draft PR #96](https://github.com/nmetluk/whois-watcher/pull/96),
docs head `ebb4cf607f84639bc422c6ac35f09bb471a58450`.
[Решение/inline P2](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282255119),
[отчёт](../../docs/sessions/2026-12-10_architect-review-task-0138-design.md).
Основное направление согласовано, но **конкретный schema/protocol gate ещё
не пройден**. Следующее действие — только docs revision того же draft PR.
Существующие claim/ветку/PR сохранить, нового claim не делать; обычный merge
свежего main. Task claimed, ADR proposed, submit/in_review/done пока нет.

### Решения по пяти группам

1. Per-subscription intent без cross-intent coalescing согласован. Completion
   = actual WHOIS attempt success ИЛИ persisted WhoisError + cache/SQL receipt
   в одной transaction; lock skip/Job/None/result не completion. Повтор lookup
   допустим, fresh success/Telegram durability/exactly-once не обещаются.
2. FK cancellation на unsubscribe/user erasure, parent RESTRICT/pinning,
   terminal retention7d и отсутствие historical backfill согласованы. Явно
   сохранить cutover-only ограничение старых NULL next_check_at; не добавлять
   историческую catch-up миграцию молча.
3. Epoch/token CAS/leases, stable per-epoch job IDs и reconciliation actual
   Job/None/kept results, минимальные receipt/compare-delete hooks согласованы
   как направление. Точные DDL/transitions обновить с учётом pacing P2 ниже;
   полная схема ещё не разрешена для реализации/первой migration.
4. Coverage всех transactional callers включая bot download обязателен.
   Actual INSERT RETURNING IDs, bot Wishlist parent/duplicate-before-limit/
   warm recheck и сохранение W при failed move согласованы. Direct exceptions
   должны остаться явно недолговечными, без расширения subsystem/history.
5. Прежние statuses/counters/честный pending UX согласованы. Opt-in
   commit_unknown503 для неизвестного исхода DB COMMIT согласован: не fake
   rollback/success, explicit retry через persistent subscription uniqueness,
   без request-history table/реконструкции старых batch counters. Общий
   get_session остальных callers не переписывать. TASK-0142 admission503
   до business transaction не обходить. Additive migration/drain-safe
   downgrade plan в целом согласован, но новая revision только после
   повторного gate по конкретной исправленной схеме/протоколу.

### Обязательная P2-корректировка download pacing

В draft строка bot download сохраняет pacing1s только через persisted
next_attempt_at=DB time+index*1s. Но publisher выбирает все due до LIMIT20
каждые5s и публикует с concurrency4, без разнесённых ARQ eligibility scores.
Например короткий commit на t+0.2, первый tick на t+5: offsets0…5s уже due,
несколько разных parents становятся eligible одновременно. Долгий writer
commit усиливает схлопывание. Нынешний _enqueue_checks_with_delay запускается
после commit и использует _defer_by=index*1s.

Нужен **один конкретный durable batch/eligibility protocol**: план первичного
разнесения jobs после commit/наблюдения committed batch, достаточная persisted
identity/позиция/anchor отдельно от mutable lease/retry next_attempt_at,
однозначные concurrent publisher/restart/reconcile правила. Показать точные
DDL/constraints/transitions, временную диаграмму для healthy5s tick и delayed
commit и будущий deterministic test matrix. Не память/sleep/create_task.
Это не новый глобальный лимит фактических lookup/новый SLA и не требование
устранить весь overdue catch-up после остановки worker: сохранить объявленный
первичный download defer contract. Конкретный вариант и изменение схемы снова
на review до migration/code, не начинать implementation под видом уточнения.

### Cancellation clarification

Для disconnect/контролируемого timeout в commit-фазе commit_unknown допустим.
Но CancelledError после необходимого cleanup должен пробрасываться как
cancellation: не оборачивать его в обычный CommitUnknownError/не возвращать503,
подавляя отмену. При неизвестном commit outcome допустим sanitized diagnostic
context; оборванному запросу response не обещается. Разделить confirmed
rollback, ambiguous commit, known commit+publisher failure и cancellation
до/во время commit в протоколе и future tests. Никакого automatic replay.

Новый review-fix session/docs + handoff/links/diff/hooks/current head full CI,
ссылка в Issue95 и передача на повторный gate. Новых runnable tests/experiments/
product changes/миграций в этой фазе по-прежнему нет. Baseline CI1991/337
сохраняется. PR не мержится как готовая задача, F04 остаётся open. Production/
external/load/deploy/self-merge и следующие задачи не назначены.


## Назначение фазы 2: реализация после gate — 2026-12-10

[Повторный review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282855725)
согласовал конкретный docs head `8b13e381ce12b621b8f6a2efc9067ddfa45b80b8`:
[ADR047/design](https://github.com/nmetluk/whois-watcher/blob/8b13e381ce12b621b8f6a2efc9067ddfa45b80b8/docs/outbox-design.md),
[отчёт архитектора](../../docs/sessions/2026-12-10_architect-approve-task-0138-design.md).
P2 download pacing и cancellation clarification закрыты на уровне проекта;
**schema/protocol gate пройден, разрешена реализация фазы 2**. Прежние
ограничения «только docs/без новых tests/migration» применялись к фазе 1,
не запрещают ниже явно назначенную работу. Это не готовый механизм/закрытие F04.

### Разрешённый scope

- Продолжить существующие claim/ветку/PR #96, обычный merge свежего main;
  нового claim/ветки/PR нет. ADR047 отметить accepted-design со ссылкой на
  gate и явно отделить согласованный проект от ещё не принятой реализации.
- Две таблицы whois_check_intents и whois_check_download_batches с согласованными
  CHECK/unique/FK/partial indexes. Одна additive Alembic revision от фактического
  актуального head; upgrade/catalog/round-trip/downgrade только на собственных
  временных dev/CI PostgreSQL. Не менять существующие данные/backfill.
- Typed models/repositories/writer DI по всему caller inventory design:
  WebApp/bot add/import/Wishlist/WHOIS/subdomain/move/download. Stage в одной S
  с actual inserted subscription; сохранять duplicate-before-limit/parent
  policy, независимость Wishlist и failed move. Download — actual RETURNING
  IDs/исходный порядок, без volatile create_task/ожидания publisher в ответе.
- Publisher/cron/startup/reconcile/retention, ARQ consumer, минимальные hooks
  check_domain cache+SQL receipt/nonce compare-delete, parent cache pin/GC.
  Per-subscription/no-coalescing, completion=actual attempt success/error +
  atomic cache/receipt, не Redis acceptance/lockskip/Telegram delivery.
- Initial download protocol design5.1: один unconfirmed head, persisted
  current-epoch future slot до RPC, _defer_until/expiry, atomic freeze/cursor/
  count/anchor; batch→intent lock order и epoch/token CAS. Late stale jobs —
  noop до lookup/cache/cursor; consumer-before-mark не считает дважды.
  Confirmed prefix неизменен, unpublished tail после restart получает future
  slots; mutable next_attempt_at не score. Это не global lookup rate/SLA.
- Opt-in mutation session с тем же sessionmaker/репозиториями; ordinary
  commit_unknown503 без fake rollback/success, known commit+publisher outage
  →stored pending. Cancellation после bounded cleanup остаётся исходным
  CancelledError, не ordinary503. Общий get_session других callers не менять.
- RU/EN UI/bot input/File/pending/manual retry/counters/error guards. Прежние
  wire statuses сохраняются, commit_unknown — согласованный новый typed code;
  input/File не теряются, automatic mutation replay отсутствует. TASK-0142
  admission429/503 до DB остаётся отдельным слоем и не обходится.

### Обязательная проверка перед сдачей

Все design5.1/10 gates реализовать обычными bounded synthetic tests на
настоящих PostgreSQL/Redis/ARQ, actual ORM и spec/autospec в собственных
изолированных loopback dev/CI сервисах; без production, внешних сетевых/
нагрузочных проверок и timing-race experiments. В частности:

- Writer visibility/rollback/commit+новый Session; concurrent duplicates,
  quota/IDN/PSL/ownership, отсутствие Redis side effects до commit и при DB
  failure. Реальный COMMIT + потеря подтверждения, explicit retry без второго
  intent; pre/in/post-commit CancelledError и bounded cleanup отдельно.
- Actual Job и отдельно None/queued/deferred/in_progress/kept results,
  missing payload/Redis expiry/loss/restart, RPC→mark/consumer races, competing
  publishers/leases/fencing, cache+receipt atomic rollback в обеих branches.
  Проверять current identity/epoch/score и CAS0 без потери новой работы.
- Healthy5s tick/long writer commit, independent batches, reservation→RPC/
  reply→mark crash и новый unpublished tail; initial scores с интервалом не
  менее1s (при медленном RPC допустимы большие промежутки),
  TTL до eligibility+600s, late old epoch noop, ordinal holes/retention/refs.
  Реальные lookup starts/global overdue backlog smoothing не заявлять.
- PostgreSQL migration catalog/constraints/indices/single head/round-trip,
  active backlog запрещает downgrade/purge. Cascade отменяет только свою
  subscription, retained targets pin cache, отсутствие historical backfill.
- Bot/WebApp real RU/EN и producer DTO/client contract; admission unavailable
  даёт прежний503 без DB, а publisher failure после committed intent — stored
  pending. Использовать настоящий успешный admission перед вторым сценарием.
- Сохранить auth/ownership/PSL/CSV/DENIC/51–52 callback/bulk active Limits/
  strict portfolio/runtime compatibility/FSM/ARQ и свежие signed strict-warning
  gates на Python3.11/3.12. Frozen locks/override/workflows/VDS/assets не менять.
  Полный backend/frontend CI на настоящих PostgreSQL/Redis, lint/types/build/
  handoff, не только целевой набор. Значимые departures сначала вынести в Issue.

Новый session с финальными scope/results/limitations, PR body и Issue95.
Task остаётся claimed/PR draft во время реализации; после готовности и
зелёного code CI — non-draft, CLI submit, отдельный status commit и полный
CI конечного SHA, затем передача архитектору. Самостоятельно done/merge не
выполнять. F04 остаётся open до приёмки кода; следующие задачи не начинать.

Production/deploy/production migration не назначены. Для будущего production
потребуются отдельное поручение и свежий проверенный pg_dump по AGENTS.md;
dev/CI migration не отменяет этот gate. History0111/coalescing/historical
catch-up/Telegram outbox, import perf0140/lint0141/dev0144/override0143,
SSL/DNS/email redesign, auth/rate policy, VDS/workflows/lock/assets вне scope.


## Code review фазы 2 — 2026-12-10, исправления до merge

[Review PR #96](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284049717)
на конечном head `4677f83b84110b21b611823e4a2355745be5fc05`,
[отчёт/evidence](../../docs/sessions/2026-12-10_architect-review-task-0138-implementation.md).
Exact-head полный CI2048 backend/345 frontend зелёный; независимо 116 backend
и все345 frontend/build прошли. До merge нужно закрыть два P2 ниже.
Schema/ADR047 design остаётся согласованным, нового design gate нет; F04 open.

1. **Original FQDN/ownership pending followup.** В cmd_add и _track ключ Redis
   теперь parent, но member только user_id. _flush_pending_followups получает
   parent WhoisData, не original subscription: sub.example.com и
   other.example.com одного user → две pending replies, registry parent={1},
   одна карточка example.com без original names. Воспроизведено offline actual
   registration/flush/real formatter с spec/autospec и synthetic service result,
   не реальной сетью/production. Design8 явно сохраняет original display и
   ownership. Сохранить отдельные original identities/compatibility прежнего
   transient registry, проверять текущую subscription перед send и отображать
   original FQDN при parent WHOIS. Не добавлять notification outbox/схему.
   Нужны regressions actual registration→flush с настоящими RU/EN formatter:
   несколько subdomains одного parent/user, IDN, unsubscribed/foreign ownership,
   обычный parent/legacy registry и ошибка hint после commit без false failure.
2. **Backlog/ops observability по design5.** Не реализованы active count/oldest
   age, attempts/error classes/publisher last successful tick/агрегированный
   ops health после повторных ошибок. Сейчас per-RPC exception warning, а
   missing/terminal/invalid retirement без ops сигнала. Durable SQL rows сами
   по себе не диагностика зависшего pending. Реализовать минимальный indexed
   repository-owned snapshot и bounded aggregated health/progress reporting
   по согласованному design, без per-row spam/секретов/domain payload, ручных
   production проверок и false successful tick по числу attempted claims.
   Tests: normal progress, repeated publication/reconcile failures, backlog
   age/count, recovery/error streak reset и отсутствие alert на каждую строку.
   Если требуется новая schema/существенный отход от дизайна — сначала точный
   вопрос в Issue, не молчаливое расширение таблиц/нового monitoring subsystem.

Продолжить ту же ветку/PR/claim: обычный merge main, CLI in_review→claimed
для доработок; нового claim/ветки/PR нет. Новый session/PR body/Issue evidence,
целевые regressions и полный code CI → CLI submit → отдельный status commit
→ полный CI конечного SHA → повторное review. Прежние protocol/transaction/
CAS/SQL receipt/migration/rate/auth/locks/override/VDS/assets guards сохраняются.
Самостоятельно merge/done/production/deploy и следующие задачи не выполнять.
