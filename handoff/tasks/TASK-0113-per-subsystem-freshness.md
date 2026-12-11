---
id: TASK-0113
title: Свежесть данных отдельно для WHOIS/DNS/SSL/email
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0149]
branch: task/0113-per-subsystem-freshness
owner: codex
session: docs/sessions/2026-12-11_task-0113-review-fixes.md
pr: https://github.com/nmetluk/whois-watcher/pull/112
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/111
validated_head_sha: 083713e40a716215219051e27c57db398c777592
merge_commit: 764889eac8f7f9872a4bf3610b13a7f1a2551085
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

## Приёмка — 2026-12-11

[Повторный review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291825541) принял final head
`57f184e71d81102983161e4f4e0a3c14345af8d5`, merge `764889eac8f7f9872a4bf3610b13a7f1a2551085`;
CLI done подтвердил реальный merge. R113-01/02/03 закрыты. Exact-head CI:
2241 backend/417 frontend/PG/Redis/migrations/lint/types/build/icons/Handoff.
[Отчёт архитектора](../../docs/sessions/2026-12-11_architect-accept-task-0113.md).
Production/migration/deploy не выполнялись. Следующее назначение — TASK-0114,
только фаза1 ADR/deployment contract, не production release.

## Доработка после первого phase2 review — 2026-12-11 (история)

[Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291360426)
проверил implementation head `9179aba60d898111dbfa424b38d0c1bdb8bc240c` и
вернул тот же PR112 в draft: R113-01/02 P2, R113-03 P3. Implementation не принят,
не merged/done. Green2218backend/406frontend CI подтверждён, но этих regressions
в нём нет. [Evidence/report](../../docs/sessions/2026-12-11_architect-task-0113-review.md).

В существующей branch CLI in_review→claimed, ordinary merge актуального
origin/main, сохранить claim/PR112/phase1+implementation reports; новый
review-fix session. Не новый claim/ветка/PR/force push. Исправить все3пункта:

1. **R113-01 P2, clock reference.** Один valid immutable public HTTP producer
   response проходит fetchPortfolio при phone clock=server+60s и падает
   invalid_response при phone clock=server-60s из Date.now guards. Нельзя
   зависеть от часов устройства. Архитектор разрешает ровно одно дополнительное
   обязательное **DTO поле freshness.asOf**: aware ISO UTC server evaluation
   instant, тот же now, с которым mapper оценивал state. Это read metadata,
   **не DB column**/не observation time/не backfill. Reader сравнивает temporal
   coherence с asOf, ни observation dates, ни asOf не сверяет с Date.now.
   Finite/ISO/required/null/relative/state guards и server future→unknown
   сохраняются. Unknown может хранить recorded contradictory dates; malformed
   available timestamps after asOf отвергаются. Обновить unreleased version1
   contract/design/ADR/producers/shared fixtures/readers. Absent whole freshness
   legacy compatibility сохранить. Actual producer→HTTP→fetch/App с phone ±1min/
   большим skew и positive controls; не просто удалить future validation.
2. **R113-02 P2, message budget.** Actual _send_whois_card с реальными locales/
   formatters/ORM и согласованными WHOIS-NS даёт4105parsed chars/4295raw HTML,
   payload blocks без нового freshness3105. Telegram sendMessage limit4096
   после entities parsing. Нужна narrow bounded composition/компактный вывод
   или безопасный semantic/HTML split этой карточки: данные/freshness/escaping/
   кнопки на правильном сообщении сохранить, без raw slicing и false success.
   Existing full-details access можно сохранить для compact output; не удалять
   полезный результат молча. Реальный sender RUEN/IDN, все outbound messages
   в platform bound, valid HTML, boundary controls/controlled send failure.
   Control12NS:3952parsed/4129raw должен оставаться доступен, не reject по raw
   HTML length. Не новая Telegram API/queue/delivery architecture или новые
   гарантии; narrow message budget/split разрешён этим review.
3. **R113-03 P3, config parity.** Bot formatter не получает global DNS-enabled
   context: active dns_enabled=False + own track_dns=True/unmuted → WebApp
   schedule disabled, bot scheduled. Передать фактический settings context/
   typed flag в read-only formatter, без новых checks/enqueue/policy changes.
   RUEN с реальным t()/bot entry path: global off/on, own tracking/mute,
   WHOIS и прочие subsystem flags сохраняются. Grep всех changed callers,
   spec/autospec; не подменять поведение только formatter mock assertion.

Это narrow amendments к принятому phase2 contract. Schema остаётся **ровно5
nullable columns**/одна approved migration, остальные gate decisions/invariants
ниже сохраняются. Design/ADR обновить review addendum без нового ADR/gate.
Сначала meaningful red→green regressions с positive controls, затем полный
code CI→ready/CLI submit→status commit→final-SHA CI→повторное review. Сохранять
2218/406existing tests/guards, migration/receipt/cancellation/query budgets/auth/
rate/active Limits/SDK cleanup/locks/override/cap/workflows/VDS/assets. Не
self-merge/done/production migration/deploy/следующая задача. Conditional143/147/
общий0129/19recommendations сохраняются. Новое material departure — Issue question.

## ФАЗА 2 — утверждённый и принятый пакет (история назначения)


[Архитектурный review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6290498508)
принял design exact docs head `8ef48e64194e2237353e1157965c57f141bf9b06`:
[proposal](https://github.com/nmetluk/whois-watcher/blob/8ef48e64194e2237353e1157965c57f141bf9b06/docs/freshness-design.md),
[ADR048](https://github.com/nmetluk/whois-watcher/blob/8ef48e64194e2237353e1157965c57f141bf9b06/docs/decisions.md#048-per-subsystem-freshness-task-0113).
Разрешена реализация ниже; это accepted-design, не accepted implementation.
Не мержить docs proposal отдельно как done0113.

Существующий claim a762bde / ветка `task/0113-per-subsystem-freshness` / draft
[PR112](https://github.com/nmetluk/whois-watcher/pull/112) сохранить. Fetch и
обычным merge интегрировать свежий origin/main, сохранив свой claimed metadata/
PR/session и пересобрав INDEX CLI. Не новый claim/ветка/PR, не force push.
На branch обновить design/ADR как accepted-design с решением ниже до source
правок; phase1 session сохранить, phase2 ведёт новый session.

### Одобренный пакет

1. Ровно пять nullable metadata columns в одной additive revision от **актуального
   single Alembic head**:4 last_result_code на whois/dns/ssl/email_intel caches +
   email_intel_cache.last_attempt_at. Закрытые table-specific CHECK vocabulary
   по design section5; nonnull code требует attempt, ok требует success;
   email code/attempt оба null либо оба nonnull. Без default-now/backfill/new
   tables/FK/indexes. Не вводить chronological CHECK across clocks. Только
   своя временная dev/CI PostgreSQL migration/round-trip, не production.
2. Last retained completed result и last persisted successful snapshot —
   разные даты. Один aware completion instant после acquisition, запись только
   в accepted transaction. Queue/cache/lock skip/cancel/now-on-read не проверка.
   DENIC unknown; complete DNS/email absence success; partial retain-good;
   SSL no_https negative attempt/error=null со snapshot certificate явно historical,
   без synthetic certificate success/изменения unreachable notice или scheduler.
3. Narrow four workers/repositories + default-false typed incomplete provenance
   DNS/email + repository-owned first SSL/email failure upsert + optional typed
   FacadeResult origin(cache/live/stale_cache). Code/time/snapshot atomic;
   WHOIS only after receipt validity/fencing in той же cache+receipt transaction.
   Preserve fail counters/retry/partial/diff/first-fetch/no-notice guards.
   DNS completion metadata не меняет случайно existing next/last_changed policy.
   No new journal/history/queue/delivery guarantees/session redesign.
4. Tracked-only additive typed DTO, WHOIS parent vs original basic targets,
   safe categories/UTC-null/saved timezone, own tracked-intent pending hint.
   Existing batch caches + максимум1indexed own-intent query на detail/page;
   проверить **все shaping callers, включая dashboard/top5**, не per-row query.
   Existing health/count/order/filter/query/page/Wishlist/negative-ID contracts
   сохраняются. Detail reader может reuse tracked item validation, сохраняя
   extra existing detail fields; present malformed freshness→owned error,
   absent whole block→legacy unavailable. Не расширять общую API modernization.
5. Read-only card GET/cache reload/validated success toast, shared bot formatter
   без новых checks/actions; optional origin не делает live response persisted.
   Existing explicit bot lookup/report actions остаются действиями. RUEN/saved
   language/validated timezone/visibly UTC fallback/DST offsets; privacy whitelist,
   no raw error/SQL/contacts/notes/IP/IDs в freshness/новых logs/metrics.
6. Coordinated writer/read cutover: old writers не сосуществуют с readers,
   доверяющими новым codes. Rollback readers+writers вместе, additive columns
   оставить. Перед re-enable после old writer period — explicit metadata-only
   invalidate4codes+email attempt, original snapshot/success/attempt/next сохранить;
   failed invalidation→не включать reader. В phase2 только dev/CI tests и docs,
   без production execution/deploy/release scripts expansion.

### Обязательные уточнения алгоритма и тестов

Code=NULL не заполнять/backfill по эвристике. **Только read-only classification**
clean legacy может дать available/stale, если известен lastSuccess, recorded
attempt==lastSuccess и нет last_error/fail_count. Даты остаются recorded без
заявления о completion clock legacy. Legacy email lastAttempt fallback только
по fetched==success/no failures правилу proposal. Остальные непустые неоднозначные/
противоречивые legacy rows→unknown; no observation evidence→never, known dates
сохраняются; error unknown_error только при diagnostic failure evidence. V1
противоречивый/invalid temporal data не превращается в healthy. Зафиксировать
точные mapper/frontend cases в design/ADR/tests перед кодом.

Выполнить design section6 behavior matrix: реальные PG/new-session success→
failure→recovery/partial/first-missing/no-cert/DENIC/rollback/cancellation/stale
receipt; migration CHECK/null/no defaults/no backfill/round-trip/rollback-reenable;
strict actual producer→HTTP→shared fixture→real fetch; signed standalone/mounted
ownership/auth/admission/active Limits/no lookup on GET; query-count1/50/200
(допускается ровно добавленный batch intent read, не произвольное ослабление
budgets); actual App RUEN/error/retry/late/unmount/card-back/scroll/SDK cleanup;
bot actual t()/timezone/DST/privacy. Все2140backend/392frontend и прежние
ADR047/import/bulk/ID/rate/DTO/CSV/callback/DENIC guards сохранить.

### Границы и сдача реализации

Разрешены необходимые models/migration/repositories/четыре workers/typed client
provenance/results/facade и callers/read DTO/API/formatter/locales/frontend/tests/
design/ADR/session/свой task+INDEX. Не менять auth/HMAC/TTL/CORS/rate policy,
политику уведомлений/scheduler formulas/ADR047 protocol, dependency locks/
override143/cap147/workflows/VDS/forks/assets/engines или следующие задачи.
Существенный departure от этого schema/protocol scope — точный Issue question
с evidence до расширения; независимую работу продолжать.

PR остаётся draft/claimed до завершения реализации и green code CI. Затем
non-draft/CLI submit→status commit→полный final-SHA CI→архитектурное review;
validated_head_sha остаётся на code head, submit ради status SHA не повторять.
Ruff/Black/mypy/hooks/handoff/links/diff, relevant frozen Python3.11/3.12 и
frontend gates, полный real PG/Redis CI обязательны. Не self-merge/done/deploy/
production migration/следующая задача. Conditional143/147/план19рекомендаций/
общий0129 и verified backup gate будущего production сохраняются.

## ФАЗА 1 — первоначальное назначение (история)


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
