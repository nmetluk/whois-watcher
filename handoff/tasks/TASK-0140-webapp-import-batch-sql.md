---
id: TASK-0140
title: WebApp import: пакетные SQL операции
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134, TASK-0138]
branch: task/0140-webapp-import-batch-sql
owner: codex
session: docs/sessions/2026-12-10_task-0140-import-batch-sql.md
pr: https://github.com/nmetluk/whois-watcher/pull/98
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/97
validated_head_sha: 26bdf3b53545da2d23cf3fe27d099bf8abce8dab
merge_commit: bfb589ec92750b6930388c495200591fbdf7958b
---

# TASK-0140 — WebApp import: пакетные SQL операции

**Severity:** low. **Основание:** [F06 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

import_portfolio вызывает add_for_user последовательно на каждую запись.
Cold import 10 уникальных доменов даёт 60 SQL statements, из них 40 SELECT
(без pool SELECT 1). Для штатного batch число SQL растёт по числу записей;
импорт не использует уже существующие bulk repository primitives.
Это performance debt, отказ в обслуживании/production latency не доказаны.

Пакетно читать existing/count/cache, вставлять/ensure bounded batches без
N отдельных SELECT/refresh/count. Сохранить отдельные summary statuses,
duplicate-before-limit, whole-batch DB rollback и parent cache semantics.
Согласовать гарантию очереди с TASK-0138; не менять её молча ради скорости.

## Проверки и DoD

Query-count tests на небольших synthetic batches разной длины, без
fragile wall-clock thresholds. Real PostgreSQL commit/retry/limit/duplicate,
CSV framing/formula/ownership regression. Не выполнять нагрузочные probes;
сохранить общую DomainService семантику bot/add/import.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Назначение после приёмки TASK-0138 — 2026-12-10

Единственное назначение — [Issue #97](https://github.com/nmetluk/whois-watcher/issues/97).
TASK-0138 / PR #96 принят, merge `e95601305286d4224b2a1975802094184da7d5fc`.
Две таблицы/ADR047/recovery теперь в main; опираться на актуальный код, а не
возвращать enqueue-before-commit ради уменьшения SQL. Аудитный пример60 SQL
для10 строк относится к прежнему SHA; свежий baseline измерить отдельно.

### Scope и инварианты

- Clean актуальный main/hooks/CLI claim --owner codex; одна ветка
  task/0140-webapp-import-batch-sql и один PR. Старую ветку138/чужие checkout
  сохранить, новые задачи не брать. Зависимости0134/0138 должны быть done.
- Typed batch entrypoint DomainService/import service и repository bulk APIs:
  один user lock/count, existing subscriptions и parent cache prefetch sets;
  actual INSERT RETURNING созданных rows/IDs, parent ensure и per-subscription
  intent staging bounded chunks. Число SELECT/count/refresh/flush не должно
  линейно расти по каждой строке в пределах одного chunk. Все SQL в repos,
  handlers тонкие, shared validation/business rules не копировать с drift.
- Размер chunks ограничен с учётом driver bind limits; при новом configurable
  cap использовать positive Limits/env и документировать. Не подавлять часть
  файла/truncation ради оптимизации; исходные byte/record caps сохраняются.
- Исходный parsed input order определяет, какие новые строки помещаются в quota.
  Duplicate existing проверяется до quota, включая exhausted/over-quota user;
  duplicates_in_file/invalid_lines/positions/первые5 errors и exact total/
  imported/add/added_pending/already_tracked/limit_reached summary неизменны.
- Warm expiry parent→added без нового intent; cold/ambiguous parent→added_pending
  с I на каждую actual-created subscription. Несколько originals одного parent
  не coalesce I. Actual RETURNING order не выдавать за input order; concurrent
  duplicate получает already_tracked, не лишнюю вставку/intent. IDN/offline PSL/
  subdomain original vs WHOIS parent семантика прежняя.
- Один прежний get_whois_mutation_session на весь batch: chunks не commit
  самостоятельно. DB/flush/commit failure откатывает batch, ordinary ambiguous
  COMMIT→commit_unknown без выдуманных counters, CancelledError пробрасывается.
  Publisher только после durable commit; queue/DB failure не компенсировать
  удалением Redis jobs. Согласованные CAS/receipt/recovery/download/health не менять.
- Existing notes/flags/overrides/groups/Wishlist/foreign data/cache fields
  сохраняются. Missing required DI preflight, TASK-0142 admission429/503 до
  business writes, request limits/auth/HMAC/TTL/CORS/typed client/manual retry
  остаются. Single-add/bot/download/Wishlist APIs не ломать; при signature change
  rg всех callers и spec/autospec entrypoint regressions обязательны.

### Проверки и evidence

1. До исправления измерить SQL на текущем main после138, без реальных данных.
   После — query-count/query-shape tests через настоящие HTTP/service→repos
   на PostgreSQL для нескольких небольших batch sizes в одном chunk и через
   границу chunks. Показать фиксированные batch SELECT/count queries вместо
   N повторов; рост только при следующем bounded chunk. Не tests, зеркалящие
   реализацию, и не wall-clock/нагрузочный SLA. Driver/pool housekeeping не
   маскирует business counts; SQL params/домены пользователей не публиковать.
2. Actual PostgreSQL commit→новый AsyncSession: warm/cold/ambiguous, same-parent
   originals/IDN, duplicate-before-limit/partial quota/input order/205 rows,
   exact counters/IDs/intents. Concurrent same-user imports/add race под lock
   не превышает quota/не дублирует subscription или I.
3. Failure после успешного первого chunk/stage: whole batch rollback/no Redis
   job, existing/foreign/Wishlist/cache не повреждены. Real COMMIT + потеря
   reply/explicit duplicate retry и cancellation guards из0138 сохранены.
4. Signed standalone/mounted import route с настоящим admission, TXT/CSV/
   Unicode framing/formula/export round-trip/413/non-object/type/auth/ownership
   и DTO summary regressions сохранены. Реальный post-commit publisher/ARQ
   получает staged UUID, а не незакоммиченные rows. Не подменять actual Job
   только mock None; schema/recovery протокол и legacy bot single-add не менять.
5. Значимые targeted tests, full backend/frontend CI на настоящих PG/Redis,
   Ruff/Black/mypy/build/handoff; session с before/after query counts/ограничениями.
   После code CI — non-draft/CLI submit, отдельный status commit, полный CI
   конечного SHA и передача на архитектурное review. F06 open до приёмки кода.

Schema/migrations/publisher redesign/history/coalescing/backfill, frontend
новые фичи, tooling0141/0144/override0143, workflows/VDS/assets/locks и production
не назначены. Если обнаружен архитектурный вопрос/требуется schema или иное
расширение — точный вопрос в Issue до такой правки, не молчаливый обход.
Никаких внешних/нагрузочных/Telegram-network/production probes, deploy или
самостоятельного merge/done. Все результаты, session и вопросы — в GitHub.
