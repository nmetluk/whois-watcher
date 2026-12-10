---
id: TASK-0113
title: Свежесть данных отдельно для WHOIS/DNS/SSL/email
status: claimed
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0149]
branch: task/0113-per-subsystem-freshness
owner: codex
session: docs/sessions/2026-12-11_task-0113-freshness-design-phase1.md
pr: https://github.com/nmetluk/whois-watcher/pull/112
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/111
---

# TASK-0113 — свежесть WHOIS/DNS/SSL/email

## Цель и основание

В карточке домена показывать last successful check, last attempted check,
next check и ошибку обновления отдельно по подсистемам. Рекомендация принята
владельцем 2026-12-08; общий scope19рекомендаций сохраняется в
[плане](../../PLAN_service_development.md). После приёмки0149 возвращаемся к
service-core очереди плана:0113 →0114/0127/0128 → отдельный аудит0129.
История0111/остальной notification-clarity scope сохранены, сейчас не назначены.

[Issue #111](https://github.com/nmetluk/whois-watcher/issues/111).

## Конкретное назначение — 2026-12-11, только ФАЗА 1

TASK-0149/PR110 принят, merge `410f2ec9fd2a7e4a63bc8d41ae88f74fa897730f`.
Два low findings audit146 закрыты в коде main; это не production-ready/deploy.
Clean отдельный clone от свежего main, frozen dependencies/hooks/CLI claim
TASK-0113 --owner codex и publish claim; одна ветка
`task/0113-per-subsystem-freshness`, один **draft PR**. Старые/чужие checkout
сохранить. Только эта0113; другие фичи/conditional143/147 не брать.

На этой фазе подготовить конкретный source-backed design/ADR/DTO/UX/test plan
для архитектурного gate. Product/schema/workflows/lockfiles не менять, новую
DDL/миграцию не создавать и не исполнять. Существующие fields уже включают
last-success timestamps; не проектировать новую таблицу или migration, не
сверив реальные writers и пригодность existing fields.

## Source inventory и конкретные решения для gate

1. Матрица WHOIS/DNS/SSL/email basic: реальные ORM поля, bootstrap/ensure,
   success/fail/partial/no-data/lock-skip/cache-hit/cancellation/stale consumer
   writers, scheduler next_check policy и все callers. Уже есть WhoisCache
   fetched_at/last_successful_fetch_at, SSLCache/DNSCache last_checked_at/
   last_successful_check_at, EmailIntelCache fetched_at/last_successful_check_at,
   next_check_at/error fields. Имена не доказывают семантику — проверить source/
   tests/commit behavior. Обозначить deep email/subdomain scope явно; базовые
   четыре подсистемы не подменять одной датой WHOIS.
2. Предложить один рекомендуемый contract для lastSuccessAt/lastAttemptAt/
   nextCheckAt/error/state, distinguishing missing cache/never checked,
   successful negative observation, stale last-good snapshot, failed/partial
   refresh, scheduler-disabled/not-scheduled и очередь/pending. Никаких fake
   timestamps из now/created_at/cache opening/queue accepted/SQL receipt вместо
   реальной успешной проверки. Unknown не становится healthy или free.
3. Проверить parent/original identity: WHOIS registrable parent, DNS/SSL/email
   original domain. Один parent cache не означает одну дату всех подсистем.
   DENIC .de/no public expiry сохраняет unknown/null registered semantics;
   SSL no_https/no-certificate отличается от DNS/network failure; partial DNS/
   email не затирает подтверждённые записи/не создаёт ложные alerts.
4. DTO/API/UI/bot formatter consumers: tracked domain detail, существующий
   typed portfolio producer/reader, saved language/timezone и RU/EN texts.
   ISO UTC/null в API и явная display timezone policy, DST/boundaries/invalid
   timezone fallback. Не расширять отрицательные Wishlist IDs в tracked detail.
   Card open/GET/refresh из кэша не запускают новые сетевые WHOIS/DNS/SSL/email
   проверки и не показывают ложный successful refresh toast. Предложить точный
   read-only label/error/retry behavior, без нового force-check API/auto replay.
5. Проверить existing fields: достаточно ли их для правдивого contract. Если
   нет, предложить минимальную additive DDL/nullable defaults/индексы/FK при
   необходимости, конкретные writer changes/backfill/null semantics и безопасный
   rollout/downgrade. Не реконструировать несуществовавший last success из
   attempt/error timestamps. Если schema change не нужна — доказать по caller
   matrix и явно рекомендовать no migration. Не переписывать scheduler/ADR047
   receipt/fencing/commit/cancellation guarantees ради красивого DTO.
6. Privacy/error contract: safe typed category/message через локали, без raw
   exceptions/SQL/provider payload/contact WHOIS/notes/secrets/runtime IP.
   Auth/ownership/ID bounds/API admission/active Limits/429-503 не менять;
   cache reads только repository layer, bounded query counts/no per-domain
   unbounded scans/N+1 при добавлении payload.
7. Конкретный test matrix для фазы2: real ORM/HTTP standalone+mounted/producer
   contract/consumer runtime validation/real RUEN formatter, PG committed cache
   success→failure→recovery/partial/never/no expiry/subdomain routing, timezone
   boundaries и actual App loading/error/retry/late/unmount/pending/card-back.
   Current2140backend/392frontend/lint0/icons/auth/DTO/DENIC/CSV/outbox/import/
   SDK cleanup guards сохранить. Новые tests только meaningful behavior.

## Результат ФАЗЫ 1 и gate

- docs/freshness-design.md: точный inspected main SHA, source/caller/field
  matrix, recommended DTO/state/UI examples/compatibility, concrete schema
  proposal или доказанный no-migration вариант, rollout/test decisions.
- Proposed ADR в docs/decisions.md; сначала проверить свободный номер
  (на назначении последний047,048 кандидат). Не marked accepted самостоятельно.
- Свой session в docs/sessions, свой task metadata/INDEX. Допустимый diff только
  эти docs+hаndoff файлы. Read-only source review и обычные bounded локальные
  synthetic checks существующего поведения допускаются, product tests/source
  в PR не изменяются. Production/пользовательские данные/external/load/live
  Telegram/WHOIS/DNS/SSL probes и старые experimental scripts не входят.
- Проверить hooks/links/diff/handoff и полный current-head baseline CI для
  draft PR, перечислить actual проверки и limitations. Публиковать один
  канонический gate comment в Issue с exact docs head/CI/design/session и
  конкретным перечнем решений для архитектора; не только общий открытый вопрос.
- На gate задача **claimed**, PR **draft**, ADR **proposed**. CLI submit/
  in_review/done/validated_head_sha не выставлять: phase1 не завершает0113.
  Остановиться после передачи proposal на review. Фаза2 — только после явного
  архитектурного решения в Issue/task, в той же task/branch/PR; нового claim/
  ветки/PR не создавать. До gate approval product/schema changes запрещены.

## Полный конечный scope (после отдельного gate)

Правдивая per-subsystem freshness в WebApp/bot formatting, серверный typed
contract, RU/EN/timezone, реальное DB состояние без заглушек. Конкретная DDL и
необходимые writer changes определяются только одобренным design. Перед сдачей
фазы2: полный PG/Redis/lint/types/frontend CI, meaningful regressions, session,
non-draft/CLI submit→status commit→final-SHA CI→архитектурное review.
Не self-merge/done/deploy/следующая задача. Общий release0129, остальные19
рекомендаций и conditional143/147 сохраняются. Future production deploy/migration
требует отдельного поручения и свежего verified pg_dump; production здесь не назначен.
