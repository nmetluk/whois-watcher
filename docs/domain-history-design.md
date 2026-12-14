# История изменений домена — проект TASK-0111 / ADR051

**Статус: PROPOSED, фаза 1, 2026-12-14.** Проверенный source baseline:
`42d820caee17d38948c81f92c7219a3576bfaaf6`. Это предложение, не принятая
схема/реализация. [Задача](../handoff/tasks/TASK-0111-domain-change-history.md),
[Issue131](https://github.com/nmetluk/whois-watcher/issues/131),
[ADR051](decisions.md#051-история-изменений-домена-task-0111).

## 1. Рекомендуемый результат и границы

Один вариант: неизменяемые, разрешённые для хранения снимки наблюдаемого
изменения в `domain_change_events` и отдельные owner/subscription-scoped
`domain_change_recipients` со сведениями об отправке. Снимок общий, доступ
всегда через собственную recipient-запись. Кэш, событие и набор получателей
фиксируются одной SQL transaction; Redis/Telegram — после commit.

История не равна журналу всех проверок, outbox для гарантированной доставки,
read/resolved-инцидентам или доказательству времени изменения у реестра.
Сохраняется время **обнаружения**, а не выдуманное время внешнего изменения.
ADR047 гарантирует durable WHOIS intent/receipt, но оставляет Telegram fanout
best-effort. Этот проект не меняет его leases/epoch/recovery и не расширяет
гарантию до exactly-once Telegram. Подтверждение тревог0112, digest0117,
корреляция0118, incidents0119, CT0122 и новые мониторинги — отдельно.

Рекомендуемый scope первой реализации: четыре существующих basic subsystem
workers, их change senders, repositories/models/одна additive migration,
WebApp history/read/export и RU/EN. Нет истории raw WHOIS, DNS report, deep
email, reminders, Wishlist availability, bot followups или admin alerts.
Последние остаются прежними пользовательскими действиями/журналами.

## 2. Source inventory: что действительно есть сейчас

| Путь | Наблюдение / commit | Что попадает в очередь и отправку |
|---|---|---|
| [check_domain](../src/tasks/check_domain.py), [WhoisDiff](../src/whois/diff.py) | Читает старый cache до live lookup. Upsert и valid ADR047 receipt/complete — вместе. Diff/fanout после commit. First guard: old существует и `old.is_registered` | WHOIS sender получает captured old/new; subscription выбирается по **точному** domain, не registrable. Mute/field toggle проверяются снова. После send — отдельный record_sent |
| [check_dns](../src/tasks/check_dns.py), [DNSDiff](../src/dns_monitor/diff.py) | Diff до cache write. A/AAAA/NS/ASN, reachable transitions, отдельные NS-mismatch transitions. `old=None`/`last_checked_at=None` — baseline для основного diff | Для A/AAAA передаются только new records, observed NS и ns_unchanged. [Sender](../src/tasks/notify_dns_changes.py) учитывает mute_ip_same_ns; NS/mismatch пока читает поздний cache |
| [check_ssl](../src/tasks/check_ssl.py), [SSLDiff](../src/ssl/diff.py) | Certificate snapshot до overwrite, затем issuer/date/reachability diff. Нет previous certificate — baseline. Failure сохраняет последний cert | [Sender](../src/tasks/notify_ssl_changes.py) получает только type и читает поздний issuer/date. Если issuer и expiry изменились вместе, нынешний fanout делает **одно** issuer notice |
| [check_email_intel](../src/tasks/check_email_intel.py), [EmailDiff](../src/email_intel/diff.py) | MX/SPF/DMARC/DKIM; old восстанавливается из cache. Failure сохраняет last-good snapshot; fail_count ограничивает первый error transition | [Sender](../src/tasks/notify_email_changes.py) получает type, а текст сейчас общий, без old/new. Producer учитывает notify_email_change; sender повторно проверяет track/mute/blocked, но не этот toggle |

[SentNotification](../src/db/models.py) и
[NotificationRepository](../src/db/repositories/notifications.py) содержат
user/domain/type/sent_at и expiry-specific fields. Нет subscription lifetime,
old/new, failure/unknown или Telegram message ID. Change senders вызывают
record_sent **после** send_message. Эта запись не доказывает прочтение и не
восстанавливает outcome пропущенного/неоднозначного вызова; change paths не
используют was_sent как pre-send gate. Не используем nullable legacy UNIQUE
как новый event/send dedup protocol.

[Alerts repository](../src/db/repositories/webapp_reads.py) читает sent journal,
сопоставляя текущий UserDomain по user/domain. Alerts — не история снимков.
[DomainScreen](../webapp/src/screens/DomainScreen.tsx) прямо указывает, что
источник history отсутствует. [CSV](../src/services/csv_io.py) — текущий
портфель, не история. Их старые значения/назначение не переименовываются.

### 2.1 Все writers и пути, которые не создают history

- Four basic workers выше — рекомендуемые history-producing adapters. Нужно
  перенести вычисление persisted transition внутрь узкого repository/service
  write boundary, а не сохранять устаревший pre-network ORM object.
- [WhoisFacade](../src/services/whois_facade.py) возвращает
  live/cache/stale_cache, **не пишет** WHOIS cache. DomainService lookup
  делегирует ему. Его read-only freshness origin adapter не является writer:
  интерактивный live response сам по себе не создаёт историю.
- DomainService/add/import/download/Wishlist ensure, bot card bootstrap и
  DNS/SSL/email scheduler bootstrap не наблюдения. Не создавать событие при
  INSERT пустого cache, enqueue, cache hit, card GET/reload или skip lock.
- Deep email читает basic MX, но пишет отдельный email_deep_cache. DNS report
  и subdomain enumeration имеют отдельные caches; их данные в v1 не включены.
- Cache orphan cleanup не удаляет историю по одному имени: её retention и
  recipient lifetime отдельны. Sent journal/system_events/audit retention
  не подменяют новую политику.

### 2.2 Точные edge cases и отличия от идеализированного diff

- WHOIS expiry tolerance <=1h, trim registrar, set NS/status сохраняются.
  Нельзя объявить домен свободным по NULL expiry. DENIC connect/успешная дата
  не доказывают свободность; current old eligibility через cache converter
  expiry/registrar имеет ограничения. Не добавляем registration/free event,
  не меняем WHOIS parser/registration policy в этой задаче.
- DNS NS-mismatch branch сейчас проверяет лишь наличие old row: bootstrap
  может дать mismatch при первом результате, хотя основной DNSDiff пуст.
  Для нового history-aware path **первый observed result — baseline для обоих
  branches**. Это явное согласуемое выравнивание first-fetch, не утверждение,
  что нынешний код уже защищает mismatch тем же guard.
- Для history record-field change нужен предыдущий принятый полный snapshot,
  а не лишь непустой last_attempt. DNS error row до первого успеха может иметь
  last_checked_at, поэтому одного текущего DNSDiff bootstrap guard недостаточно:
  первый полный набор records — baseline, не «появились записи из пустоты».
  History-aware path проверяет known last-success/typed old snapshot; legacy
  unknown не backfill. Availability transition после известного good snapshot
  сохраняется; error до первого good не фабрикует change/recovery history.
  Это второе явное baseline уточнение D1, не выполненная правка текущего worker.
- DNS partial error хранит last-good records, меняет attempt/error/reachability.
  История существующего unreachable transition означает неудачную проверку,
  не «A/AAAA/NS удалены». Полное подтверждённое no_dns может сравниваться с
  прежними records; ошибку или incomplete нельзя превратить в пустые records.
- SSL no_https не создаёт unreachable/«сертификат удалён». Last-good cert
  остаётся; CERT_NONE/trust semantics не меняются. Первая ошибка/первый cert
  без прежнего cert — не change event. Recovery следует действующему diff.
- Email partial TXT/DMARC/DKIM rejected snapshot не доказывает исчезновение.
  NXDOMAIN не создаёт current became_unreachable. После common failure cache
  сохраняет is_reachable, поэтому обычный success может не породить
  became_reachable: не обещаем восстановление, которого текущий diff не даёт.
- DKIM сравнивается по **набору найденных селекторов**; порядок/дубли и
  None↔пустой DKIMInfo не изменения. Ключи DKIM не сохраняются и не сравниваются.
  Повтор того же набора не доказывает неизменность публичного ключа или
  проверку любых произвольных селекторов.

## 3. Снимки: закрытый schemaVersion1 и приватность

Все fields перечислены явно. Persisted JSON проходит typed validator в writer,
повторно в repository reader/DTO; unknown keys/type invalid — controlled error,
не fake empty history. JSON object top-level и version проверяются DB CHECK,
не копируется весь ORM/__dict__/raw_data. Даты aware UTC ISO8601, finite types,
null/false/empty arrays различаются. Set-поля канонически сортируются только в
снимке; cache/parser semantics и исходные пользовательские имена не меняются.

| Subsystem | Разрешённые old/new values | Дополнительный context |
|---|---|---|
| WHOIS | expires_at, registrar, name_servers, status; registrant-change **факт**, privacy is_redacted при достоверных обеих сторонах | lookup target=registrable, previous accepted timestamp, observed source enum WhoisData.source; нет cache-конвертерного synthetic rdap как источника нового события |
| DNS | a_records, aaaa_records, ns_records, asn_set, is_reachable, resolution_state, ns_mismatch_active — только relevant changed fields | original target, observed old/new DNS NS, whois_ns для mismatch, ns_unchanged, safe result_code/incomplete; resolver IP не хранится |
| SSL | not_after, issuer_cn, issuer_o, is_reachable; при certificate_changed — весь этот небольшой bundle | original target, has_certificate; issuer whitespace сохраняется как строка. Нет PEM/DER, SAN, subject, serial/private key |
| Email basic | MX host+priority, SPF mode/is_multiple, DMARC policy/subpolicy/pct, DKIM selectors, is_reachable | original target, safe result_code/incomplete; SPF content_changed bool отдельно от mode change |

**Не сохранять:** registrant name/org/email/country, contacts/raw WHOIS,
free-form errors/stack traces, TXT/DKIM key material, DMARC rua/ruf addresses,
notes, Telegram chat/token/initData, cookies/headers, message body, resolver/
runtime host addresses. WHOIS registrant old/new identities и произвольный SPF
raw исключены намеренно: событие может честно сказать «содержимое изменилось,
значения не сохраняются по правилам приватности», вместо одинаковых summaries,
выданных за полное сравнение. Для privacy flag нужны реальные bool из обеих
сторон; не выводить их из текста organization. Это **согласуемая** минимизация,
включая safe generic WHOIS registrant notice у новых history-aware jobs.
Старые queued notices не конвертируются в историю.

Предлагаемый предел одного stored event payload (old+new+context) —64KiB:
до256элементов в каждом array, строка до1024 UTF-8 bytes с обрезанием по code
point. Typed projection детерминированно сохраняет доступный prefix и явные
`complete=false`, `omittedItems`/`valueTruncated`; только целые JSON values.
Общий64KiB budget включает envelope/markers. Projection проходит поля в
зафиксированном schema order; когда очередное целое значение не помещается,
оно заменяется typed omitted marker с counts/completeness. Markers зарезервированы
до обхода, поэтому набор больших arrays не превышает общий cap.
Никогда не обрезать JSON/HTML bytes вслепую. Полный diff вычисляется **до**
projection, поэтому смена за пределом prefix всё равно событие с отметкой
неполного снимка. Full cached payload не подставляется при read/export;
никаких hashes «скрытого» текста/контактов. В UI/export сокращение явно видно.
Limits/config положительные, едины для writer/reader; изменение границ после
v1 требует versioned decision. Эти границы предложены, не измеренный лимит PG.

## 4. Конкретная предлагаемая схема и transaction boundary

DDL здесь не создаётся и не исполняется. После approval — одна additive
Alembic revision от фактического single head; две таблицы и supporting
UNIQUE constraints для ownership и immutable event metadata, без backfill из cache/sent journal.

**domain_change_events** (immutable):

- id UUID PK; observation_id UUID NOT NULL; schema_version SMALLINT=1 CHECK;
  subsystem closed whois/dns/ssl/email; kind closed subsystem-specific CHECK;
  UNIQUE(observation_id,kind).
- target_domain normalized ASCII FQDN; scope registrable/original CHECK;
  detected_at timestamptz NOT NULL (actual completed observation);
  previous_observed_at nullable; recorded_at timestamptz database timestamp.
- producer closed check_domain/check_dns/check_ssl/check_email_intel;
  source_code closed enum/unknown; old_values/new_values/context JSONB objects.
- UNIQUE(id,recorded_at,subsystem) для binding recipient metadata;
  Index(recorded_at,id) for retention. Нет FK к mutable cache: snapshots не
  исчезают/не меняются вместе с cache. Строка не содержит owner IDs.

**domain_change_recipients** (scope + mutable delivery evidence):

- id UUID PK; event_id UUID NOT NULL; recorded_at/subsystem immutable copy
  через INSERT SELECT. Composite FK(event_id,recorded_at,subsystem) →
  events(id,recorded_at,subsystem) ON DELETE CASCADE не допускает drift feed
  metadata. user_domain_id/user_id BIGINT NOT NULL composite FK →
  user_domains(id,user_id) ON DELETE CASCADE. Для него добавить явный
  UNIQUE(id,user_id); несовпадающий owner должен отвергаться PostgreSQL.
- UNIQUE(user_domain_id,event_id); indexes
  (user_id,user_domain_id,recorded_at DESC,id DESC),
  (user_id,user_domain_id,subsystem,recorded_at DESC,id DESC),
  (recorded_at,id), (event_id,id). Feed и retention читают receipt index,
  затем bounded event join; supporting UNIQUE индексы — явная стоимость
  денормализации, не несуществующий бесплатный FK. ID подписки — конкретный lifetime, не domain string.
- queue_state closed: not_requested/pending/job_returned/dedup_unconfirmed/
  enqueue_failed/enqueue_unknown.
- delivery_state closed: not_requested/awaiting/unknown/telegram_accepted/
  rejected/suppressed; reason closed enum: mute, toggle, blocked, same_ns,
  parent_route_not_supported, missing_subscription, provider_forbidden,
  provider_bad_request, network_unknown, cancelled, commit_unknown,
  local_render_error, queue_unavailable, queue_unknown, privacy_summary;
  NULL при отсутствии причины, не произвольное расширение строкой.
- attempt_token nullable UUID, started_at/finished_at/accepted_at nullable UTC,
  telegram_message_id nullable BIGINT, safe error_code nullable closed enum.
  CHECK допустимых combinations, а не свободный error string или read flag.
  Время между разными clocks не ограничивается chronological CHECK.

Closed kind vocabulary (префикс совпадает с subsystem):
whois.{expires_at,registrar,ns,status,registrant_changed,privacy_changed};
dns.{a_changed,aaaa_changed,ns_changed,ns_mismatch_detected,ns_mismatch_resolved,
became_unreachable,became_reachable};
ssl.{certificate_changed,became_unreachable,became_reachable};
email.{mx_changed,spf_changed,dmarc_changed,dkim_changed,became_unreachable,
became_reachable}. Mapping legacy notification change_type остаётся отдельным
closed adapter: history privacy_changed берёт реальные before/after bool,
не пытается доказать privacy по org text. Redacted summaries могут быть равны
по значениям: context явно указывает content_changed/values_not_stored; reader
не выдаёт их за полное восстановление приватных значений.

Одна физическая event-строка на change kind разделяется между владельцами,
но сериализуется только через свою recipient. WHOIS поля — отдельные kinds;
DNS и email — существующие kinds. SSL issuer/date объединены в один
certificate_changed с changedKeys и прежним **одним** notice (issuer при его
изменении, иначе expiry), плюс отдельные reachability kinds. Это существующая
локальная SSL семантика, не общая корреляция0118.

### 4.1 Commit, concurrency, повтор

1. Network lookup вне SQL transaction, actual observation UUID создаётся один
   раз на эту попытку; capture completed_at/source до записи. First-fetch/error
   eligibility берётся из действующих rules с уточнением DNS bootstrap выше.
2. В узком history-aware repository/service writer выбрать и key-share lock
   current recipient UserDomain rows в id order **до** intent/cache locks.
   Затем неизменённая ADR047 пара batch→intent/valid receipt, затем один
   target cache row FOR UPDATE. Key-share совместим с другими observers;
   subscription delete использует тот же UD-before-cascade order. Не добавлять
   UD lock после intent/cache (инверсия с delete/cascade). Sender lock order
   также UD→recipient. Это обязательный phase2 PG concurrency gate.
3. Взять свежий старый snapshot из **locked** cache, заново вычислить diff
   реальной сохраняемой последовательности; stale detached pre-fetch object
   не является authoritative old. Network не повторять внутри lock. Не менять
   scheduler formulas/TTL/ASN policy. Сначала сохранить cache, events и owner
   links, а при receipt — завершить **тот же** valid receipt в этой transaction.
4. Typed event immutable INSERT, duplicate(observation_id,kind) принимает только
   идентичный payload; mismatch — controlled rollback, не overwrite. Recipients
   добавляются batch INSERT/SELECT, без per-user cache reads/N+1. Repeated same
   live observation сравнивается с последним committed cache и не создаёт
   change из порядка массива или повторного DKIM. Новый реальный A→B→A — два
   события; глобальный content-hash dedup неверен.
5. Любая write/commit error откатывает cache+events+links+receipt вместе;
   ambiguous COMMIT/cancellation не объявляются rollback/success и не приводят
   к blind replay или enqueue. Не менять общий get_session/ADR047 writer.
   Cancellation cleanup и проброс сохраняются.
6. После confirmed commit — существующий best-effort fanout, bounded batches
   получателей. Event/recipient ID уже известны; queue cannot replace old/new
   поздним cache. Failure публикации не удаляет историю и не становится send.

No network/Telegram внутри новой history transaction. Существующий DNS
on-demand deliver сейчас находится внутри cache context; при phase2 перенос
его за confirmed commit обязателен для этой boundary, с сохранением отдельной
semantics followup и без обещания его durable delivery.

### 4.2 Subscription lifetime и parent/original

History WHOIS target — registrable parent, но recipient принадлежит исходному
UserDomain. Рекомендация: WHOIS history fanout по registrable на все текущие
tracking subscriptions; original display name остаётся отдельным из UD. Это
**не нынешний notifier fanout**: его exact-domain policy не расширяется молча.
Для subdomain-only recipient delivery=not_requested,
reason=parent_route_not_supported. Apex получает прежние notices. Нужна явная
приёмка этого различия (D2); никаких notices другим владельцам/через Wishlist.
DNS/SSL/email target всегда original, history создаётся для track_*=true.
Mute/notify toggle не выключает history, если наблюдение всё же состоялось.
При track_*=false новые links этого subsystem не создаются; прежние доступны
до retention. Если никто не проверяет cache, непрерывная история не обещается.

Удаление UserDomain каскадно удаляет его recipient rows. Повторное добавление
создаёт новый ID: старые события по одному имени **не присоединяются**.
Shared event остаётся лишь для других recipients/последующей orphan cleanup.
User delete очищает доступ через UD/user cascade. Новый owner не получает
старую историю из общего event table; API требует текущую свою UD **и** link.
Первое глобальное наблюдение baseline; тёплый cache при новой subscription
не копирует прошлые events. Будущее обнаруженное изменение может сравниваться
с более старым shared cache: previousObservedAt явно виден и может предшествовать
added_at. Это контекст нового изменения, не восстановленная история старого
subscription lifetime и не точное время внешнего изменения.

## 5. Доставка: что известно и что обещается

Сохраняются существующие registered sender names/signatures/legacy arguments.
Рекомендуемая связь: `_job_id='history:'+recipientUUID` у уже существующего
ARQ enqueue; pinned ARQ0.28 передаёт job_id в ctx. Closed prefix требует canonical UUID и совпадения owner/subscription,
wire domain/type с immutable event routing; malformed/missing/mismatched link
не откатывается в legacy/cache renderer. Никакого поиска «по domain и
похожему времени» и новых контактов в persistent snapshots. New sender по
closed job-id namespace читает immutable event **через recipient/user/UD**, а
legacy job без этого ID остаётся прежним unlinked notice. Это даёт совместимые
вызовы без перегрузки domain/change_type строк или нового dispatch framework.

| Момент | Persisted evidence / пользовательский текст |
|---|---|
| История committed, публикация ещё не подтверждена | queue=pending, delivery=awaiting; «Отправка не подтверждена», не «уведомление отправлено» |
| Policy запрещает | not_requested/suppressed + точная причина; событие доступно независимо от notice |
| enqueue вернул Job | job_returned; это только факт admission, не факт execution/send |
| enqueue вернул None | dedup_unconfirmed; kept result/duplicate не доказательство работы |
| known local failure / ambiguous Redis outcome | enqueue_failed/enqueue_unknown, без автоматического replay/reconcile обещания |
| sender приступает | UD identity/owner/current eligibility checked. CAS awaiting→unknown + stable attempt_token **committed до** Telegram call |
| send_message вернул Message и SQL commit evidence успешен | telegram_accepted, accepted_at/message_id; «Telegram принял сообщение», не «прочитано» |
| TelegramForbidden/BadRequest с определённым reject | rejected + closed code, прежнее blocked handling; не raw exception string |
| timeout/connection loss/cancellation/crash/успешный send + неизвестный SQL commit | unknown; возможно сообщение принято. Не обещать отсутствие отправки, не повторять автоматически |

CAS допускает **одну application send attempt на recipient**. Duplicate ARQ
execution не повторяет unknown/accepted/rejected/suppressed. Если crash был
после CAS, но до wire, останется консервативный unknown; это выбранная цена
отсутствия дублей, не доказательство реально выполненного вызова. Message ID
private owner evidence, не read receipt. Публикационный ack обновляется только
если consumer ещё не продвинул delivery: consumer-before-publisher-mark не
понижает состояние. queue=pending/dedup_unconfirmed вместе с уже
telegram_accepted допустимы при такой гонке: delivery evidence имеет приоритет
в UI. Accepted требует attempt_token/started_at/accepted_at/message_id;
rejected — attempt_token и known reject code; suppressed — no wire attempt.
Nonraising optional diagnostics не подменяют outcome.

Eligibility на отправке повторно проверяет **тот же subscription ID**, mute,
track/toggle, blocked, DNS mute_ip_same_ns по observed context, а для email и
notify_email_change (нынешний sender этот toggle не перечитывает). Изменение
настроек/удаление после pre-send commit уже начатый wire request не отменяет;
DB transaction через сеть не держим. Re-add не подхватывает старый job.

После known acceptance record_sent остаётся совместимым journal mirror в той
же SQL transaction, что accepted evidence. Его более позднее чтение не
переписывает event. При старом payload/старой доставке не создаётся synthetic
history или доказательство из совпадения domain/type/time.

## 6. Retention, чтение, экспорт и UI

**Рекомендация: 90 дней от recorded_at**, без backfill. Это user-facing history,
не вечный архив и не sent/system/audit retention. Positive active Limits,
read cutoff применяется независимо от состояния cleanup. Не вводить молчаливый
лимит «последние N» с видом полной истории.

Отдельный existing-ARQ cleanup callable раз в5мин: максимум4×1000recipient
rows старше cutoff через recipient(recorded_at,id),
SKIP LOCKED; затем максимум1000expired/orphan events с NOT EXISTS links.
Никаких unbounded DELETE/whole-table loads. Политика прочтения90дней точна;
физическое удаление асинхронно и может отставать при outage/backlog. Aggregate
counts/oldest expired age без доменов/IDs, backlog видим оператору. Никаких
новых admin notification/dedup frameworks. Существующие ARQ60/ресурсы не
увеличивать; реальные bounded PG tests должны подтвердить query shape.
Бекапы могут содержать старые строки по своим существующим правилам; SQL
retention не обещает их немедленное уничтожение (0065 не реализуется здесь).

### Read contract

`GET /domain/{domain_id}/history?limit=20&cursor=...&subsystem=...` — existing
signed auth/admission, strict positive tracked ID; foreign/missing404.
limit1..100, strict allowed enum/closed cursor(version,recordedAt,recipientId),
max512bytes; invalid400. Всегда SQL owner+subscription join+retention/filter
**до** ORDER/LIMIT. Keyset recorded_at DESC,recipient UUID DESC, индекс/joins
без cache loads и per-row queries. Cursor не bearer token и не меняет owner.
Записи, поступившие с запоздалым commit, могут появиться после reload; это live
pagination, не обещание repeatable-read snapshot между HTTP requests.

Typed DTO v1: repository evaluation asOf UTC (тот же DB cutoff для retention),
domainId/original/observed target/scope,
items[id,eventId,observationId,subsystem,kind,detectedAt,previousObservedAt,
recordedAt,source,old,new,context,completeness,queue/delivery evidence],
nextCursor nullable, retentionDays, retainedFrom, coverage=no_backfill.
Observation dates не сверяются с phone Date.now; clocks не превращаются
в fake freshness или chronological DB CHECK. Нет SentNotification.id как domain ID; Wishlist negative IDs не допускаются.
Whole unknown/malformed response → existing RU/EN error/retry, не empty.
Пустой ответ «Сохранённых событий нет», а не «домен не менялся». Дата первого
события не выдаётся за дату начала мониторинга. Recording disabled → explicit
unavailable, не успешный empty response. Read/refresh не выполняют lookup.

### Export contract

Сохранить `GET /export` и route name webapp-export: **без kind — прежний CSV
портфеля byte/ownership contract**, `kind=history&domainId=...` — новая строгая
ветка. Это оставляет прежние read+export budgets, включая HEAD, active Limits,
429/503/Retry-After/auth/CORS. Не создавать read-only путь обхода export cap.

Owner-scoped history CSV из тех же repository/DTO/projection, BOM,
Content-Disposition safe synthetic filename, no-store; пустой — header-only.
Столбцы: version/event/recipient/observation IDs, original/target/scope,
subsystem/kind, UTC dates/source, old_json/new_json/context_json, completeness,
queue/delivery/reason. JSON strings сохраняют null/false/[]; человеческий HTML
не экспортируется. Все текстовые cells защищены как существующим _safe_text,
включая whitespace/control/formula prefixes; csv writer/reader round-trip и
Unicode line separators не превращают note/ячеечный текст в новые records.
Нет notes/контактов/secret payload и CSV portfolio import side effects.

Export читается одним read-only REPEATABLE READ snapshot, SQL keyset chunks200;
предел10000records и16MiB response. Лимит проверяется **до** выдачи успешного
attachment: превышение413 history_export_too_large, предложить меньший диапазон
UTC from-inclusive/to-exclusive. Нет молчаливого truncation/частично успешного
CSV. Полный retained interval доступен несколькими явно выбранными окнами;
это не background export framework. Current storage shared snapshot не делает
экспорт глобальным. Frontend authenticated Blob/manual download без window.open.

### Два обязательных пользовательских примера

**DNS:** old A=[192.0.2.10], new A=[203.0.113.20], NS в обеих сторонах
[ns1.example.net]. История RU: «A-записи: 192.0.2.10 → 203.0.113.20.
NS остались прежними: ns1.example.net». EN: «A records: 192.0.2.10 →
203.0.113.20. Name servers unchanged: ns1.example.net». mute_ip_same_ns=true
даёт suppressed/same_ns и **ноль send_message**, но history остаётся.
При false — captured values и accepted/unknown по реальному результату.
Поздний cache203.0.113.99/NSother не меняет ни историю, ни эту отправку.

**DKIM:** old selectors=[google,selector1], повтор [selector1,google,google]
даёт dkim_changed=false: **нет event/notice**. Не показывать fake «DKIM
изменился» и не выдавать повтор за новую ротацию ключа. Следующий полный
результат [google,selector2] даёт «Селекторы DKIM: google,selector1 →
google,selector2» / «DKIM selectors: ...». Timeout одного selector — partial
error: нет «selector удалён», last-good values остаются. Возможный existing
unreachable transition отдельно обозначает ошибку, а не состав DKIM.

DomainScreen отдельный lazy history panel: loading/error/manual retry/empty,
страницы и export, saved RU/EN + validated timezone, ISO UTC в файле.
Карточка/назад сохраняет прежний list query/page/scroll; поздний ответ другого
ID/закрытого panel не меняет state. 404 не подменяет данные чужой карточкой;
rate errors не теряют input/state. HTML escape/semantic bounds bot text и
existing full-details fallback сохраняются. Нового SDK/MainButton/бот-команд
и схемы read/resolved в этой задаче нет.

## 7. Rollout, rollback и будущая проверка

Phase1 diff только этот design/proposed ADR/session/свой task+INDEX. Нет DDL,
миграции, product changes или новых runnable experiments/tests. Проверки ниже —
**план фазы2**, а existing docs-head CI лишь сохранение baseline.

Предлагаемый config touch list: Settings.domain_history_enabled=false;
workers получают Settings через существующий ctx DI, API — active
request.config_dict[WEBAPP_SETTINGS]. Limits: history_retention_days=90
(1..365), history_snapshot_max_bytes=65536 (positive, v1 upper65536),
history_snapshot_array_items=256 (1..256), history_snapshot_string_bytes=1024
(1..1024), history_page_max=100 (1..100), history_export_records=10000
(1..10000), history_export_bytes=16777216 (positive..16777216),
history_cleanup_batch=1000 (1..1000), history_cleanup_chunks=4 (1..4).
Lazy active WEBAPP_LIMITS resolver с global fallback только при отсутствии,
без eager get_limits. Worker/cleanup те же typed context Limits; export SQL
chunk200 — именованная внутренняя константа. Новые cron/function только для
bounded retention, без изменения существующих schedules/job timeouts.

После approval: frozen graph, одна revision от fresh single head; dev/CI PG
upgrade/downgrade/re-upgrade/new Session. История выключена до schema expansion
и coordinated all-writer/sender cutover по ADR049; первоначальная активация
не backfill. Legacy queued jobs с прежними job IDs/signatures продолжаются
legacy path и не получают выдуманную историю. Новый history job связывается по
ctx.job_id, поэтому old signatures не ломаются при старом receiver, но старый
receiver не пишет новые delivery evidence. Rollback ниже history-aware code
требует feature off и явного признания оставшихся outcomes unknown; повторная
активация не восстанавливает acceptance из legacy log/Redis result и не
повторяет неизвестные sends. Strong history-aware delivery rollback требует
совместимый предыдущий artifact/контролируемый drain, не просто старый SHA.
Это не production enable permission. Не удалять таблицы с пользовательскими
данными для app rollback; downgrade destructive только на dev fixture.
ADR048 freshness taint-reset/ADR047 receipts и release backup gates сохраняются.
Новый schema catalog для ADR050 получить на утверждённой synthetic migration
baseline; hash не придумывать, oracle/checks не отключать.

| Будущий meaningful gate | Что должен обнаруживать |
|---|---|
| Actual worker→real PG commit→new Session→HTTP | cache+event+recipients+valid receipt atomic; later cache/queue payload не меняют snapshots; first fetch/legacy/partial/no_https/DENIC |
| Concurrency/rollback/cancellation | два observers same target, duplicate observation, A→B→A, delete/readd/foreign owner, UD→batch→intent→cache order; DB errors/ambiguous commit не дают false publication |
| Sender real Bot boundary + locales | new ctx.job_id→immutable event, legacy paths, mute/track/toggle/blocked/sameNS, original/parent, queue Job/None/failure/consumer-before-mark, duplicate CAS, send/DB ambiguity/cancel без replay |
| Actual DNS/DKIM producer cases | IP rotation unchanged NS retained+suppressed/normal; new NS/mismatch; DKIM set repeat/None[]/changed/partial; real t() RUEN и privacy-sensitive synthetic sentinel exclusion |
| Read/export real PG/new connection | composite ownership FK, missing/foreign/negative IDs, pagination/ties/retention, query count/shape, full stored projection, >window cap отказ до bytes, BOM/formula/quotes/CRLF/U+2028/29/0085/VT/FF round-trip |
| App/fetch tests real locales | initial/empty/invalid200/error/retry/rate/404, actual page and Blob, owner switch/late/unmount/card→back; SDK/portfolio state preserved |
| Rollout + all current CI | baseline rows no fabricated history, flag off/unavailable, old job/new job/rollback outcomes; actual migration/catalog/047/048; frozen lint/type/hooks/frontend/browser/Restore/Release unchanged bounds |

## 8. Конкретные решения архитектору (все пока предложены)

- **D1:** принять immutable persisted transition + actual guards, baseline
  NS-mismatch/first-error-before-good baseline corrections; не расширять reachability/free/recovery policy за
  описанные источником правила, не превращать partial в record removal?
- **D2:** принять две таблицы/shared safe event + composite owner/subscription
  receipt FK и каскад; WHOIS history по registrable, legacy exact-domain notice
  selection без расширения; delete/readd без старых links; track=false без
  новых subsystem links, mute/toggles с сохранением истории при наблюдении?
- **D3:** принять whitelist и privacy-only registrant/SPF summaries,64KiB/
  256items/1024UTF8 с явной completeness; snapshot/data не читаются из позднего
  cache? Это сознательная потеря private/oversized detail, а не полный raw audit.
- **D4:** принять best-effort publication и одну application send attempt,
  CAS unknown перед wire, Job/None отдельно, accepted только с durable SQL
  evidence; без автоматического retry unknown/new delivery outbox/framework?
- **D5:** принять90дней с read cutoff+bounded cleanup, scoped keyset live pages,
  `/export?kind=history` с прежним admission,10000/16MiB cap/no silent truncation,
  честное no_backfill и WebApp RU/EN/manual retry/state/privacy UI?
- **D6:** принять конкретные lock/write/sender adapters, proposed cleanup cron,
  additive migration + supporting ownership/event metadata UNIQUE constraints, phase2 touch list/tests и
  rollout/rollback ограничения (особенно old receiver и unknown outcomes)?

До письменного решения: TASK-0111 **CLAIMED**, PR **DRAFT**, ADR051 **PROPOSED**.
Не submit/in_review/done/validated_head_sha. После gate реализация в этой же
ветке/PR без второго claim; production/migration/deploy и следующие задачи
не поручены. Материальное отклонение от принятого проекта — отдельный точный
вопрос в Issue131 до реализации.
