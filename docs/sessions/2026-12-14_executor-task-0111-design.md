# TASK-0111 — первая фаза: проект истории изменений

Дата:2026-12-14. Роль: исполнитель codex. [Issue131](https://github.com/nmetluk/whois-watcher/issues/131).
Source main **42d820caee17d38948c81f92c7219a3576bfaaf6**.
Отдельная чистая копия /tmp/ww-task-0111-executor; прежние153/152/154 и чужие
checkout сохранены. Общая папка архитектора не изменялась. Frozen Python3.12.13,
92packages, uv.lock/pyproject неизменны; hooks установлены до claim.
Штатный claim **812de3c**, опубликован в task/0111-domain-change-history.

## Что прочитано и проверено

AGENTS/CLAUDE, EXECUTOR, handoff README/ACTIVE/текущий STATE/workflow/task,
Issue131 и каноническое назначение, PLAN_service_development. ADR047/048 и
release/restore049/050 сохраняют свои ограничения. Исторический STATE содержит
старые назначения: источником следующего шага выбран текущий заголовок/ACTIVE.

Прослежены actual basic workers→cache repository commit→enqueue→sender→
NotificationRepository.record_sent по WHOIS/DNS/SSL/email. Проверены реальные
UserDomain/SentNotification/cache поля, scoped subscriber queries, implicit
get_session commit, baseline/error/partial guards, sender toggles/late-cache
reads, DomainScreen/alerts/CSV, cleanup/ARQ registration и pinned installed
ARQ0.28 ctx.job_id. Facade read-only/origin не объявлен cache writer; deep
email/DNS report/CT/bootstraps не включены как новые наблюдения истории.

Номер051 свободен после050. В main нет051; файлы всех открытых
PR29/44/45/46/47/48/60 через GitHub API с полной пагинацией files не меняют decisions.md. Чужие PR не
изменялись. Полная матрица источников/ссылки/предлагаемые изменения —
[domain-history-design.md](../domain-history-design.md).

## Source-backed наблюдения

1. Sent journal не содержит old/new/подписку lifetime/failure outcomes.
   Sender пишет success после Telegram; поздний DB error/timeout не доказывает
   отсутствие отправки. Отсутствие journal row — не доказательство no-send.
2. WHOIS уже переносит old/new в очередь. DNS переносит observed NS/new IP
   для IP jobs, остальные NS/mismatch и SSL могут прочитать поздний cache.
   Email сообщает type без снимка. History нельзя собирать в sender из cache.
3. Current WHOIS subscriber query — exact domain, а не все registrable children.
   History parent/original поведение вынесено на явное D2, notice policy молча
   не расширяется. DNS first-bootstrap NS-mismatch/ошибка до первого good и повторная email toggle
   проверка — явные уточнения предлагаемого history-aware path, не заявление
   о защищённости текущих строк.
4. Реальный pure probe с DNSCache/DNSRecords даёт при192.0.2.10→203.0.113.20
   и прежнемns1.example.net: a_changed=true,ns_changed=false,ns_unchanged=true.
   Смена IP остаётся событием, suppress — отдельное policy decision.
5. Реальный EmailIntelCache→_cache_to_result→compute_email_diff для
   [google,selector1]→[selector1,google,google] даёт все flags=false;
   [google,selector2] даёт dkim_changed=true. Повтор selector set не является
   новым ключом или доказательством неизменности ключей. None/[] равны по
   current diff; partial не доказывает удаление.

Probe воспроизводим без DB/сети: создать типы с указанными synthetic values,
вызвать compute_dns_diff(old,new,[]) и compute_email_diff(_cache_to_result(
EmailIntelCache(domain='example.com',is_reachable=True,dkim_selectors=
['google','selector1'])),EmailIntelResult(domain='example.com',is_reachable=True,
dkim=DKIMInfo(selectors=['selector1','google','google']))). Проверялся actual
код, не предложенная схема. Новых runnable scripts/tests в git нет.

## Предложение и вопросы

[ADR051](../decisions.md#051-история-изменений-домена-task-0111) **PROPOSED**.
Один вариант: shared immutable safe event + scoped recipient/delivery evidence,
cache/event/links/valid receipt атомарно; queue/Telegram после confirmed commit.
Заданы поля/constraints/indexes/lock order, whitelist/redaction/completeness,
90days+bounded cleanup, одна application send attempt с honest unknown,
keyset/read/export и RU/EN примеры. История не новый notification outbox и не
реализация0112/0117/0118/0119. Privacy-summary и bounded snapshot сознательно
не обещают raw private audit. Old receiver rollback не обещает новые evidence.

Архитектору D1–D6: source guards/NS bootstrap; две таблицы/ownership/cascade/
parent/lifetime; safe snapshot/privacy/bounds; Job/None/one-attempt CAS и
unknown без auto replay; retention/paging/export/UI; precise transaction/
config/cleanup/rollout/migration/test touch list. Конкретный текст и все
рекомендуемые значения — design §8; это запрос design gate перед кодом.

## Существующие проверки и границы доказательства

- Frozen3.12 existing WHOIS/DNS/SSL/email diff/worker8files:
  **106passed5.71s**.
- Existing DNS stable-NS/real RUEN formatter-filter + email client/freshness:
  **89passed2.51s**. Эти файлы disjoint; всего195existingtests, не новые history
  tests. Нет live DNS/TLS/WHOIS/Telegram, PG services или пользовательских данных.
- Ruff passed; Black441files; mypy217source; hooks/all-files, relative links,
  diff и handoff validation151 прошли;24relative links существуют, ADR anchor
  соответствует heading. Полный current-docs-head
  baseline CI проверяется в draft PR.
  Это не proof работоспособности предлагаемой схемы/delivery/экспорта.

Phase1 diff: design, ADR, этот session, свой task/INDEX. Нет product/test/schema/
migration/config/scripts/dependency/workflow/assets изменений или новых tools/
ресурсов. Existing CI исполняет только неизменный baseline и свои synthetic
resources. Release/Restore/browsers/PG/Redis budgets/pins/135s/ARQ60/runner policy
не меняются. Historical UNKNOWN не «очищаются» и не переобозначаются.

TASK остаётся **CLAIMED**, PR **DRAFT**, ADR **PROPOSED**. Не выполнять submit,
in_review/done/validated_head_sha. После публикации design/CI/evidence и передачи
на review остановиться на gate. Реализация и dev migration — только после
письменного решения в том же task/branch/PR. Production, внешние данные/stores,
настоящий телефон/deploy и следующие задачи не поручены.


## Revision после review R111-01/02 (тот же design gate)

[Решение](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689380305)
и [review](https://github.com/nmetluk/whois-watcher/pull/132#pullrequestreview-6325465038)
поддержали shared event/lifetime/privacy/DNS-DKIM cases, D3 historical reader
bounds и D5 equal-time export parts; phase2 **не открыта**. Принимаются авторские
уточнения old SPF.multiple=NULL/unknown, previousObservedAt per semantic kind,
и сохранение producer/sender filter placement. Их текст перенесён в design.

R111-01: предложены reservation-before-network generation/issued/accepted
(три columns на каждом из4basic caches), atomic first UPSERT, accepted guard
на completion и generation fence при удалении/recreation. Никакого ordering
по clock/наличию event. Таблица коротких sequences покрывает late A послеB,
no-diff winner, оба порядка двух first observations, настоящую новую обратную
смену и ABA. Действующий WHOIS receipt не completes за чужой cache: нормальный
return сохраняет existing parent_busy CAS/epoch/retry path; stale receipt не
меняется, cancellation/unknown COMMIT не становятся automatic replay.

R111-02: первоначальный job_id-only transport **отозван как недостаточный**.
Новые jobs имеют только отдельную function send_domain_history_notice_v1(UUID)
в прежней queue; нет alias/legacy fallback или переписывания retry в старые
args. Legacy jobs остаются прежними. По installed ARQ0.28 unknown function
останавливается до handler. По actual049 Payload.validate compatible_heads
строго равен собственному schema_head; build previous_incompatible и Native
rollback_schema проверяются до old compose start. Pre051 artifactH0 не
admitted приH; неизвестная совместимость или live/uncertain current sender
останавливают переход. Нет нового shipping bypass/flags/resources.

Future controls: actual Store/Engine/Native old-start counter0; actual ARQ
unknown-v1 registry queued/delayed/retry Bot0; current v1 UUID + deleted/readded
UD Bot0; genuine legacy positiveBot1; original unknown/accepted/exception
сохраняются при controlled in-flight stop/cancel. Эти controls **описаны, не
новые исполненные tests/experiments** в phase1.

D3: v1 upper reader bounds не уменьшаются при новых write Limits8KiB/32items,
старый valid payload остаётся доступным без повторной projection. D5: full-file
mode сохраняет413, explicit partLimit/partCursor и last-delivered (time,UUID)
разбивают даже одинаковые timestamps; byte-limited prefetched row не теряется.
Описаны два scoped pagination header, narrow CORS exposure без смены origins,
и min256KiB export_bytes для старого v1 row; upper16MiB не увеличен.

Current baseline6fd201f оставлен завершаться штатно, без cancel/new docs push.
Исправленная docs revision готовится локально; после его исхода публикуется в
том же draft PR и передаётся на узкое повторное review с actual checks.
Продуктовый код, схемы/миграции и новые runnable tests не меняются. Фаза1,
claimed/draft/proposed, без submit/in_review/done/validated SHA, сохраняется.


Исходный docs baseline **6fd201f / CI49223861733** завершился штатно, без cancel.
Backend3039passed/27skipped612.62s и static checks217source зелёные; frontend,
browser, Restore SUCCESS. Единственный failure — Release151431467963 до
builder/app: BuildKit62914560/94665900returned bytes180.003s/read/timeout;
Buildx68296864verified8.425s,Compose33692701verified100.751s. Исходный
TimeoutError(tool_download_deadline), outer controller exit06:07:06.702375Z,
process exit1. Это не execution нового ordering/transport и не runtime verdict.
Старый docs SHA ради завершения revision не повторяется: новые документы
будут иметь собственный полный baseline CI с прежними180s/остальными bounds.
Измерение скачивания/исход сохранены в Issue131; CI/source code не менялись.
