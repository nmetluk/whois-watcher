# История изменений домена — проект TASK-0111 / ADR051

**Статус: ACCEPTED-DESIGN, фаза2 разрешена 2026-12-14.** Проверенный source baseline:
`42d820caee17d38948c81f92c7219a3576bfaaf6`. Проект принят, реализация ещё не принята.
[Письменное phase2 решение](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689840498)
и [review](https://github.com/nmetluk/whois-watcher/pull/132#pullrequestreview-6325672566)
закрыли R111-01/02 наf87f836. [Решение по первой версии](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689380305) согласовало D1/D2/D3/D5 и принцип D4, но оставило R111-01/02 открытыми. Это история первого gate; последующее решение выше открыло фазу2. [Задача](../handoff/tasks/TASK-0111-domain-change-history.md),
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
| Email basic | MX host+priority, SPF mode/is_multiple (old multiple=NULL/unknown: cache его не хранит), DMARC policy/subpolicy/pct, DKIM selectors, is_reachable | original target, safe result_code/incomplete; SPF content_changed bool отдельно от mode change |

Old SPF.is_multiple=False из _cache_to_result — synthetic default, не наблюдение.
New multiple берётся из actual result, отдельный diff по нему не добавляется.
previousObservedAt для record-field — дата retained last-good; для availability
— известная попытка, установившая прежнее состояние. Неизвестная дата=NULL,
не время cache read.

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
v1 требует versioned decision. Reader использует **исторические верхние границы
schemaVersion1**, не уменьшенные active writer Limits. Например, запись v1
с64KiB/256items остаётся валидной при новых write Limits8KiB/32items; её не
обрезают заново в DTO/export. Completeness относится к моменту записи.
Unknown schema version не угадывается. Это согласованное уточнение D3;
upper bounds — контракт, не измеренный лимит PG. Size считается по canonical
UTF-8 JSON ensure_ascii=false, не PG on-disk overhead/экранированному HTTP text;
export использует ту же UTF-8 сериализацию перед CSV quoting.

## 4. Конкретная предлагаемая схема и transaction boundary

DDL здесь не создаётся и не исполняется. После approval — одна additive
Alembic revision от фактического single head; две таблицы, supporting UNIQUE constraints и **по три ordering metadata columns
в каждом из четырёх basic caches** (R111-01 ниже). Нет backfill истории из
cache/sent journal. Нули ordering counters не observation timestamps.

**domain_change_events** (immutable):

- id UUID PK; observation_id UUID NOT NULL; schema_version SMALLINT=1 CHECK;
  subsystem closed whois/dns/ssl/email; kind closed subsystem-specific CHECK;
  UNIQUE(observation_id,kind).
- target_domain normalized ASCII FQDN; scope registrable/original CHECK;
  detected_at timestamptz NOT NULL (actual completed observation);
  previous_observed_at nullable; recorded_at timestamptz database timestamp.
- cache_generation UUID NOT NULL, observation_order BIGINT>0;
  UNIQUE(subsystem,target_domain,cache_generation,observation_order,kind).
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

### 4.1 R111-01: admission order, cache generation и receipt

Row lock сам по себе не защищает от запоздалого результата. Предлагается
**reservation order до network**, а не сортировка по clocks/completion/commit
или наличию event. В WhoisCache/DNSCache/SSLCache/EmailIntelCache добавить:

- observation_generation UUID nullable, без random/default timestamp/backfill;
- observation_issued BIGINT NOT NULL DEFAULT0;
- observation_accepted BIGINT NOT NULL DEFAULT0;
- CHECK: либо generation=NULL и issued=accepted=0 (legacy/bootstrap), либо
  generation!=NULL и 1<=issued, 0<=accepted<=issued. Counter не циклический;
  переполнение — controlled unavailable, не reset/wrap.

Это per-target ordering metadata, не scheduler/freshness dates, не новая
таблица/очередь/lease. Snapshot payload не хранится в reservation. После
имеющегося Redis mutex и до реального lookup узкий repository одним UPSERT
резервирует ticket: INSERT sparse cache с generation=app UUID4,issued=1,
accepted=0; ON CONFLICT сохраняет existing generation (инициализирует NULL
один раз), увеличивает issued и RETURNING generation/issued. Отдельная короткая
transaction **закрыта до network**. Token typed и связан с subsystem/точным
cache target, generation,order и одним observation UUID. Cache hit/skip/queue
admission не резервируют observation; bootstrap не меняет generation/counters.
Reservation не ставит новые jobs и не меняет next/last-success/attempt/result.
Разница issued-accepted может быть cancellation/error gap, не missing-change
или доказательство выполненной проверки. До confirmed reservation commit не
начинать lookup. Reservation COMMIT unknown/cancel не даёт разрешения на
network/complete/replay: возможен только metadata gap;047 lease recovery остаётся
владельцем незавершённого receipt. Clock columns при reservation не меняются.

Существующий before-network cache read не является authoritative old. После
lookup completed_at фиксируется; write protocol:

1. Key-share current recipient UD rows в id order; затем существующие
   ADR047 batch→intent/valid receipt locks; затем существующий target cache
   row FOR UPDATE. Не создавать строку при completion: missing row или другая
   generation означают устаревший token, включая orphan deletion/recreation.
2. Accept только если generation совпадает и
   `observation_accepted < token.order <= observation_issued`.
   Более высокий issued **без accepted результата** сам по себе не отменяет
   более раннюю завершённую попытку. Clock/late ORM object/unique event не gate.
3. При отказе нет cache/freshness/fail-count/next-check/event/recipient/notice
   write. При accept взять typed old copy из locked row, вычислить current
   diff/baseline rules, сохранить candidate fields и accepted=token.order,
   immutable events/owner links и, если valid receipt, complete **вместе**.
   Network не повторять внутри transaction. accepted продвигается и для no-diff
   baseline/успеха, и для сохранённого error; отсутствие history row не стирает
   high-water mark. Последний good snapshot при error остаётся как сейчас.
4. Один observation UUID/order на эту live attempt. Duplicate token<=accepted
   не пишет повторно. Payload mismatch на immutable unique event — controlled
   rollback, не overwrite. Recipients batch INSERT/SELECT, без per-user cache
   reads. A→B→A с новым ticket — два изменения; content-hash dedup неверен.
5. DB write failure откатывает candidate fields/accepted/events/links/receipt;
   ранее committed issued может оставить gap. Ambiguous COMMIT/cancellation
   не становятся rollback/success, никакого blind replay/enqueue. Общий
   get_session/lookup timeout/scheduler formulas/ADR047 epoch/lease не меняются.

**Действующий WHOIS receipt при superseded/missing-generation:** не вызывать
complete(success=True/False) за чужой более новый cache. check_domain нормально
возвращается без SQL completion; существующий check_domain_intent затем
вызывает parent_busy(receipt,limits). Если token receipt ещё valid, неизменённый
CAS переводит intent в ready, повышает dispatch_epoch, очищает lease, ставит
next_attempt_at=DBnow+existing retry_base и существующий code parent_busy.
Publisher позже выполняет **новую live attempt с новым observation ticket**.
Это существующий no-completion retry path, не новый completed outcome/фиктивный
lookup_error. Если receipt уже stale/удалён/lease истёк, helper ничего не меняет;
существующий047 reconciliation владеет восстановлением. Cancellation не входит
в normal-return branch. Нет немедленного повторного network/новой очереди.
Legacy scheduled check без receipt просто отбрасывает stale result; действуют
даты/план winner, не частный немедленный retry.

Короткие последовательности (order — время reservation, не время ответа):

| Шаги | Обязательный результат |
|---|---|
| cache A, accepted10; L reserve11/получилA/пауза; N reserve12/получилB/commit; L completion | cacheB/accepted12, один A→B event, L не пишет B→A/notice |
| cache отсутствует; L reserve создаёт generationG/issued1; N reserve получаетG/2; N пишетB первым; L пишетA позже | один baselineB/accepted2, ни одного change; L stale. Если L пишет первым: baselineA/order1, N затем ровно A→B/order2 |
| cacheA; L11 получилB; N12 получилA и commit без diff/event; L11 completion | accepted12 остаётся fence даже без event row; ни cacheB, ни notice от L11 |
| N(order12) ужеB; новая R reserve13 получаетA | принимается реальное B→A с новым event, старый L11 остаётся stale |
| reserveG/11; row удалён; новая reservation создаётG2/1; старыйG/11 завершён | generation mismatch: не создаёт/не перезаписывает G2; не полагаться лишь на сброшенный counter |
| L с valid receipt проиграл N | нет completed receipt за N; normal return→existing parent_busy→ready/new epoch; следующая фактическая attempt может атомарно завершить свой receipt |

Все accepting writers обязаны использовать эту boundary, включая success/fail;
old writers одновременно не допускаются coordinated cutover. После schema
cutover ordering fence обязателен на всех updated success/fail writers даже
при history_enabled=false: флаг выключает events/read, не cache safety.
Новые UUID generation берутся из RETURNING, не из проигравшего INSERT candidate. Legacy row с
known old snapshot/order0 может сравниваться при первой новой reservation;
неизвестный snapshot остаётся baseline, без выдуманного backfill. Cache orphan
cleanup может удалить generation; token её не восстанавливает. Restore/rollout
сохраняют counters/generation вместе с cache, не обнуляют accepted metadata;
живые pre-restore writers исключаются действующим049 stop/recovery gate.
В dev/CI050 catalog добавляются именно фактические columns/CHECKs после
synthetic migration, не guessed hash/ослабленный oracle.

No network/Telegram внутри новой history transaction. Существующий DNS
on-demand deliver сейчас находится внутри cache context; при phase2 перенос
его за confirmed commit сохраняет отдельную best-effort followup semantics.
При superseded result он не досылает устаревший блок как новый результат.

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

### 5.1 R111-02: отдельная transport function, не job_id-only fence

Прежние sender names/signatures сохраняются **только для legacy jobs**.
Новые history jobs публикуются исключительно как
`send_domain_history_notice_v1(recipientUUID)` в существующей ARQ queue;
_job_id=history:v1:<recipientUUID>. Без user_id/domain/change_type/старого
payload в arguments и без fallback enqueue на прежнее sender name. Новая
зарегистрированная function валидирует UUID/job-id binding и читает точный
recipient + immutable event + **тот же UD lifetime**. Она не делегирует legacy
sender, который делает get_for_user(user,domain); общие renderer/formatting
helpers можно переиспользовать после history ownership gate.

Это новая запись в прежнем function registry, не новая очередь/worker pool/
publisher framework или изменение старых cron/таймеров. В pinned ARQ0.28
Worker.run_job self.functions[function_name] при KeyError завершает job_failed
**до** вызова handler. Старый registry, в котором нет имени v1, не исполняет
legacy DNS sender для этого job. Retry/reschedule сохраняет **то же** function
name/UUID; нет bridge, alias/relabel к send_dns_change_notice, domain-string
recovery или доверия к одному prefix job_id. Old function+history-like ID не
считается валидным v1 transport; именно этот небезопасный control сохраняется
в tests как причина отказа от первоначального proposal.

Unknown/malformed/missing/deleted/mismatched link у нового handler — no legacy
fallback, no Bot call. queue Job/None не доказывают, что v1 был выполнен.
Отсутствие old-registry function или потеря queue не превращаются в not_sent/
accepted history evidence и не приводят к автоматическому replay.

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

CAS в новом handler допускает **одну application send attempt на recipient**. Duplicate ARQ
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

Место каждого policy filter сохраняется: producer применяет прежний свой
selection, sender — прежний current-state gate. В частности DNS individual
toggle/mute_ip_same_ns не переносится незаметно из sender в enqueue; initial
not_requested отражает реальный producer skip, а не guessed sender outcome.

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

Export каждой части/полного файла читается одним read-only REPEATABLE READ
snapshot, SQL keyset chunks200. Без partLimit требуется **весь** выбранный
interval: >10000records или16MiB —413 history_export_too_large до attachment,
с предложением явного режима частей, а не только уменьшения date window.
Один timestamp с >10000events нельзя разделить временем; это не тупик.

**Явный part mode:** partLimit=1..active_export_records и optional partCursor.
Версионированный cursor содержит fixed upper key и last-delivered lower key
(recorded_at,recipientUUID), bind domain/filter/window. Он bounded/closed,
не authority token. Следующая часть выбирает key **строго меньше** последнего
возвращённого key, в том числе при равном recorded_at. Не использовать только
дату, offset, last fetched row или +/-microsecond. Initial upper bound остаётся
тем же; effective retention cutoff не ослабляется старым cursor.

Часть содержит только целые rows до explicit partLimit/byte budget. Соседняя
непоместившаяся row не пропускается: cursor строится по последней **выданной**,
а не prefetched row. Ответ CSV имеет X-History-Has-More:true|false и, только при
true, X-History-Next-Cursor; frontend проверяет headers, именует download как
part и даёт manual next-part action. В существующей CORS exposure добавить
только эти два header наряду с Retry-After; allowed origins/auth/admission
не меняются. Full mode не превращается незаметно в part. Malformed/missing
part metadata — error/retry, не вид полного экспорта.

Если не помещается ни одной строки/даже header,413 без cursor progress,
не бесконечная empty part. Active export_bytes минимум256KiB (v1 single stored
payload<=64KiB, CSV quoting/metadata укладываются), максимум прежние16MiB;
снижение writer snapshot limits не запрещает экспорт старых v1 rows.
Проверяется фактически отрендеренный UTF-8 CSV size до выдачи headers/bytes.
На фиксированном retained set объединение всех частей даёт каждую row ровно
один раз, даже когда **все** timestamps одинаковы; в каждой части собственный
repeatable snapshot. Общий долгоживущий cross-request MVCC snapshot/экспортный
job не обещается: concurrent late commits/удаление/retention требуют reload,
как у live pages. Ни global archive, ни background export framework не нужны.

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
(1..365), history_snapshot_max_bytes=65536 (v1 writer512..65536),
history_snapshot_array_items=256 (1..256), history_snapshot_string_bytes=1024
(1..1024), history_page_max=100 (1..100), history_export_records=10000
(1..10000), history_export_bytes=16777216 (262144..16777216),
history_cleanup_batch=1000 (1..1000), history_cleanup_chunks=4 (1..4).
Lazy active WEBAPP_LIMITS resolver с global fallback только при отсутствии,
без eager get_limits. Worker/cleanup те же typed context Limits; export SQL
chunk200 — именованная внутренняя константа. Новые cron/function только для
bounded retention, без изменения существующих schedules/job timeouts.

После approval: frozen graph, одна revision от fresh single head; dev/CI PG
upgrade/downgrade/re-upgrade/new Session. История выключена до schema expansion
и coordinated all-writer/sender cutover по ADR049; первоначальная активация
не backfill. Legacy queued jobs с прежними names/signatures продолжаются legacy path,
не получают synthetic history. Новые jobs всегда отдельной function v1.

### 7.1 R111-02: обязательный rollback admission до old consumer start

После history migration H автоматический rollback на pre051 artifact H0
**не допускается**, даже если SQL кажется additive-compatible. Это проверяемый
existing049 guard: [Payload.validate](../scripts/release_lib/contracts.py)
требует compatible_heads==(schema_head,), [build](../scripts/release_lib/build.py)
rejects previous_incompatible, [Native.rollback](../scripts/release_lib/native.py)
проверяет rollback_schema
до compose stop/up old roles. Нельзя дописать H в старый sealed manifest,
подменить registry/function name или обойти guard старым deploy wrapper.
Approved source/Verification/identity/schema checks обязательны, flag off сам
по себе не rollback permission. Unknown consumer/artifact/schema compatibility
— HOLD/error **до запуска** старого worker/scheduler/bot, не failed smoke после
того, как он уже мог отправить сообщение.

Допуск app rollback требует проверенного совместимого artifact **на том же H**
с реализованным v1 handler и теми же lifetime/CAS guards. Не выводить consumer
совместимость только из включённого flag/похожего registry name: она входит в
source/CI/actual registration-and-dispatch controls этой версии. Переход на
неподтверждённый или pre051 artifact закрыт. Initial cross-head production
upgrade/rollback здесь не исполняется и не получает новый bypass: существующая
049 same-head совместимость сохраняется, production activation требует
отдельного согласованного rollout и свежего verified manual backup.

Уже выполняющаяся history send остаётся под ownership текущего worker.
Quiescence/stop uses unchanged049 exact-owned process/container/child proofs;
пока остановка/join не доказаны или исход неизвестен, transition HOLD и
**никакого** old consumer start. Wire call мог быть принят до остановки:
unknown/accepted evidence не переписывается rollback-ом, неизвестная отправка
не повторяется. Нельзя обещать unsend или смерть remote work по одному timeout.

| Последовательность | Проверяемый fence / ожидаемый Bot count |
|---|---|
| history v1 queued/delayed; delete oldUD; re-add same name; requested pre051 rollback | existing schema/source admission отвергает переход **до old role start**. Отдельный old ARQ registry control не находит v1 function: Bot0, без get_for_user нового UD |
| тот же v1 job retry/republication после re-add | function/recipient UUID неизменны, не перекодируются в legacy args; compatible v1 handler видит missing old recipient/UD: Bot0. Old registry по-прежнему не вызывает legacy handler |
| unknown candidate registry/head/identity | HOLD, no compose old up/no legacy sender invocation; ни schema assumption, ни flag off не refund |
| v1 sender уже CAS unknown и заблокирован в controlled send | пока live/uncertain rollback start blocked. При Telegram success сохраняется исходный accepted; при cancellation/ambiguous completion unknown остаётся, retry не даёт второй call |
| обычный genuine legacy job | unchanged legacy callable/args/filters работает как раньше (positive Bot1 при разрешённой отправке), не объявляется history и не ломается новым registry |

Критерии: tests actual Engine/Store/Native admission с валидным previous bundle
и wrong/unknown head, счётчик старых start commands=0; real pinned ARQ dispatch
queued+delayed+retry v1 через registry без v1 — Bot0 и unchanged UUID/function.
Actual legacy sender direct/job control с history-like job_id должен показать,
почему prefix один не защита; новый producer никогда не делает такой job.
Compatible v1 handler tests на real PG/new Session/deleted+readded UD/CAS и
controlled in-flight Bot transport сохраняют original result/exception,
не подменяют failure наблюдениями. Existing full two-bundle native proof
сохраняется; не обещается третий heavy image/новый runtime эксперимент.

Это не production enable permission. Не удалять таблицы с пользовательскими
данными для app rollback; downgrade destructive только на dev fixture.
ADR048 freshness taint-reset/ADR047 receipts и release backup gates сохраняются.
Новый schema catalog для ADR050 получить на утверждённой synthetic migration
baseline; hash не придумывать, oracle/checks не отключать.

### 7.2 Будущие проверки после gate

| Будущий meaningful gate | Что должен обнаруживать |
|---|---|
| Actual worker→real PG commit→new Session→HTTP | cache+event+recipients+valid receipt atomic; later cache/queue payload не меняют snapshots; first fetch/legacy/partial/no_https/DENIC |
| Concurrency/rollback/cancellation | reservation order+generation §4.1: stale/no-diff/две initial UPSERT/ABA/error winner/A→B→A, valid/stale WHOIS receipt; UD→batch→intent→cache locks; DB errors/ambiguous commit/cancel не дают false publication |
| Sender real Bot boundary + locales | отдельный v1 function transport→immutable event, old-registry no-dispatch/re-add/rollback-start fences §7.1, legacy positive, mute/track/toggle/blocked/sameNS, original/parent, queue Job/None/failure/consumer-before-mark, duplicate CAS, send/DB ambiguity/cancel без replay |
| Actual DNS/DKIM producer cases | IP rotation unchanged NS retained+suppressed/normal; new NS/mismatch; DKIM set repeat/None[]/changed/partial; real t() RUEN и privacy-sensitive synthetic sentinel exclusion |
| Read/export real PG/new connection | composite ownership FK, missing/foreign/negative IDs, pagination/ties/retention, query count/shape, старые v1 payload при меньших write Limits, equal-time export parts without gaps/duplicates/byte cursor skip, full-mode cap отказ до bytes, BOM/formula/quotes/CRLF/U+2028/29/0085/VT/FF round-trip |
| App/fetch tests real locales | initial/empty/invalid200/error/retry/rate/404, actual page and Blob, owner switch/late/unmount/card→back; SDK/portfolio state preserved |
| Rollout + all current CI | baseline rows no fabricated history, flag off/unavailable, old job/new job/rollback outcomes; actual migration/catalog/047/048; frozen lint/type/hooks/frontend/browser/Restore/Release unchanged bounds |

## 8. Узкое повторное review R111-01/02

[Решение по6fd201f](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689380305)
поддержало D1/D2 (baseline/partial/parent/lifetime), D3 (privacy/верхние пределы
и исторические reader bounds), D5 (retention/read/export parts) и D4 принцип
одной попытки/accepted/unknown. Принятые группы не предлагается согласовывать
заново. SPF/time/filter-stage уточнения уже включены, не новые cache columns
ради восстановления SPF. Whole phase2 gate остаётся закрытым до двух пунктов:

- **R111-01 / D6:** принять конкретные generation/issued/accepted reservation
  protocol и12cache metadata columns §4.1, включая first INSERT/ABA/no-diff
  winner/late stale и действующий WHOIS receipt через existing no-completion
  parent_busy retry. Приёмка — описанная управляемая PG перестановка, а не
  фиксация времени/unique event или вторая копия SQL helper.
- **R111-02 / D4,D6:** принять отдельную v1 registered ARQ function, неизменяемые
  function/recipient identity при delay/retry, отсутствие legacy fallback и
  проверяемый existing049 same-head/source/ownership admission до old start
  (§5.1/7.1). Legacy positive/in-flight result/unknown не стираются.

Сохранены два обязательных дополнения: старый valid v1 snapshot читается при
пониженных write Limits без повторной обрезки; explicit export parts используют
(time,UUID) **last-delivered** cursor, включая равные timestamps/byte boundary.
Full export mode по-прежнему отказывает413 при cap, не делает silent truncation.
Новые part headers narrowly exposed тем же allowed origin, auth/budgets прежние.

До письменного решения по revision: TASK-0111 **CLAIMED**, PR **DRAFT**,
ADR051 **PROPOSED**, без product/DDL/migration/new tests/submit/in_review/done/
validated_head_sha. Phase2 только в той же task/branch/PR после явного gate.
Production/migration/deploy и следующие задачи не поручены. Материальное
отклонение от принятого проекта — точный Issue131 question до такого кода.


## 9. Phase2 assignment — 2026-12-14

R111-01/02 закрыты, accepted-design f87f836 разрешён к реализации в том же
claim/branch/PR132. Разрешены одна additive migration, две таблицы и12порядковых
cache columns, typed reserve/commit/receipt/history, v1 consumer, retention,
owner-scoped read/export/RUEN и описанные PG/ARQ/UI tests. Обычная доставка
при flag off сохраняется; при flag on нет legacy+history double-send.
Прежние phase1 запреты выше — история gate, не текущий запрет на согласованный
код/dev-CI migration. Claimed/draft до полного implementation/codeCI, затем
ready/CLI submit→status commit→полный finalSHA CI→архитектурная приёмка.
Production и следующие задачи не разрешены.

### 9.1 Уточнения реализации после review R111-03–06

Исторический v1 ещё не выпускался. `context.values.ns_unchanged` для DNS
сохраняет исходное решение diff до усечения: это fixed decision metadata,
а не производное от усечённых NS. Для SSL certificate_changed сохраняется
`context.values.changed_keys`: непустой уникальный closed набор `issuer`,
`not_after` исходного SSLDiff. При обоих признаках прежний один notice и
journal type — issuer. Эти признаки резервируются до display fields,
не усекутся по пределу строки/наблюдаемого массива и не уступят место
подробностям. Весь envelope по-прежнему входит в configured byte budget;
если даже обязательное metadata не помещается, это контролируемая ошибка,
не молчаливая отправка с другими правилами. Optional error_code на успешном
DNS result отсутствует: это не новая ошибка/наблюдение. Unknown arrays
сохраняют SQL NULL отдельно от подтверждённого пустого массива.

Enum/date нельзя превращать в строковый префикс: неподходящее целиком поле
отсутствует в values и явно перечислено в unavailable. Например, quarantine
при string budget4 не станет `quar` и не откатит cache/accepted/history;
пользователь увидит неполные детали, а не поддельное новое значение.

Opaque cursors по-прежнему version1/base64url/closed JSON, максимум512ASCII.
Короткие внутренние aliases cursor `{v,t,i}` и part
`{v,d,s,a,r,u,l}` (u/l — те же cursor) вмещают bigint ID и все четыре UTC
времени с6microseconds. API paths/headers/DTO имена не меняются. Query
ownership/filter/window/actual last delivered key и guard512 сохраняются.
До release нет обещания принимать длинную экспериментальную форму курсора.

Для настоящего fixed schema capture разрешён только временный reorder двух
reference/observations test paths после native tests в existing Restore
controller: [Q111-CI-01](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7694882525).
Это bootstrap evidence, не shipping bypass: все проверки/exit codes/limits
сохраняются, красный первый capture фиксируется, исходный argv order должен
быть возвращён с нулевым итоговым diff контроллера до полного code CI.


R111-05 configuration refinement: writer byte budget512..65536, default прежний.
Старые permissive395bytes не вмещают обязательные omission/privacy markers всех
kinds: минимальная SPF-структура сама занимает405bytes до полезных значений.
Предел512 проверяется при конфигурации; маленькие string/array limits остаются
1..1024/1..256, typed enum omitted целиком. Воспроизведение старого395 сохранено
как red evidence; текущая матрица использует минимально допустимые512 и обычные
65536. Независимость fixed decision facts остаётся нужна: прежний projector
теряет NS-признак и на512 при допустимом AAAA-наборе. Runtime reader старых v1
snapshots сохраняет static64KiB/256/1024, не новый writer minimum.
