# ADR047 proposal — durable WHOIS intents (TASK-0138, phase 1)

**PROPOSED, требуется архитектурное решение в Issue #95/единственном draft PR.**
Ничего ниже ещё не реализовано. Inspected main:
`2c1a17e549ad000322d4782dd94ad7106fd9e1a5`. Только source review/документы.
Рекомендуется один вариант: **per-subscription transactional intent, без
cross-intent coalescing, с SQL processing receipt**. PostgreSQL — источник
намерения и завершения; Redis/ARQ — заменяемый transport, не источник completion.

## 1. Гарантия и точные границы

После commit новой подписки и требующегося intent при доступных PostgreSQL,
Redis, publisher и worker будет выполнена хотя бы одна WHOIS-попытка для
registrable parent и её результат записан в PostgreSQL. До commit publisher
не видит intent. Rollback/commit failure не создают новую Redis job этого intent.
At-least-once допускает повтор lookup после crash; exactly-once между системами
и конечный срок доставки не обещаются.

`completed` означает **реальную попытку lookup + durable cache success/failure
и SQL receipt в одной транзакции**. Нормальный WhoisError, записанный как
update_fail/next_check_at, завершает эту попытку с outcome=lookup_error; дальнейший
retry WHOIS остаётся у существующего adaptive scheduler. Это не гарантия
свежих успешных WHOIS-данных. Программный exception/timeout процесса до этой
транзакции, parent-lock skip, Job/None/kept result не завершают intent.

Publication at-least-once недостаточно: поэтому published/awaiting_ack —
нетерминальное состояние, которое publisher перепроверяет до SQL receipt.
Утрата Redis job после публикации, expiry, failed worker и kept results без
receipt приводят к новой dispatch epoch. Redis data loss не теряет SQL intent.
После completed его Redis job/result могут исчезнуть: обещанная попытка уже
зафиксирована в PostgreSQL. PostgreSQL durability/восстановление требует обычной
backup policy; потерю самой DB outbox не исправляет.

Гарантия **не включает** exactly-once lookup, Telegram delivery, durable fanout
уведомлений/followup и history. Cache receipt фиксируется до нынешнего best-effort
fanout; crash после receipt может оставить уведомление не отправленным, как и
нынешний gap cache→Redis/Telegram. Не объявлять F04 решением всех notification
crashes. Не переносить snapshots/contacts/notes в outbox.

## 2. Source inventory и предлагаемое покрытие

Ниже `S` = caller-owned get_session(); yield→commit только на выходе
[src/db/session.py](../src/db/session.py). `T` = новая tracked subscription,
`W` = новая Wishlist subscription, `C` = parent cache ensure, `I` = intent.
Общая tracked policy: duplicate→already_tracked **до квоты**, без нового I;
новая при cache.expires_at!=NULL→added без I (даже stale cache, как сейчас);
иначе T+C+I→added_pending. Cache с registrar, но без expiry также pending.
WHOIS target всегда normalized registrable parent, original остаётся в T/W.

| Source / function / вход | Текущая transaction/rows/cache/order/ответ | Рекомендуемое изменение |
|---|---|---|
| [services/domains.py](../src/services/domains.py) DomainService.add_for_user | S снаружи; T, warm→added; cold C→facade.enqueue_check→commit; duplicate before limit | T+C+I в том же S; добавить обязательный intent repository/source DI; никакого enqueue в сервисе |
| [services/whois_facade.py](../src/services/whois_facade.py) enqueue_check | bare enqueue_job(check_domain,domain), игнорирует Job/None; callers DomainService и bot Wishlist | Убрать из всех transactional callers; оставить явно недолговечным direct helper без implicit intent/commit. get_or_fetch/read semantics прежние |
| [bot/webapp/api.py](../src/bot/webapp/api.py) add_domain POST/add | S внутри; DomainService; response строится внутри S, фактически возвращается после exit/commit; audit до commit | Общая tracked policy, response после S; scoped audit best-effort после commit, не превращает durable success в503 |
| [webapp/src/screens/DomainScreen.tsx](../webapp/src/screens/DomainScreen.tsx) SubsTab.track / [AddScreen](../webapp/src/screens/AddScreen.tsx) | Оба вызывают addDomain→POST/add; собственных DB/queue нет | Тот же endpoint/status, pending означает stored intent, не completed lookup; original subdomain сохранён |
| [services/webapp_transfer.py](../src/services/webapp_transfer.py) import_portfolio ← api.import_domains | Один S на batch; каждое add_for_user может enqueue до commit; unexpected error rollback DB, ранняя Redis job остаётся | Один S на все T/C/I; invalid/limit statuses остаются частичным summary, unexpected DB/flush/commit error откатывает весь batch и все I; нет enqueue на строку |
| [services/webapp_wishlist.py](../src/services/webapp_wishlist.py) add ← api._wishlist_operation POST/wishlist | S в API; duplicate before quota; новая W+C+enqueue(parent) даже warm; exception выходит наружу→rollback503 | Новая W+C+I даже warm для пересчёта Wishlist TTL, duplicate без I; после commit publisher outage не выдаёт queue_unavailable |
| [bot/handlers/add_remove.py](../src/bot/handlers/add_remove.py) cmd_add, включая dispatch ожидаемого аргумента | S→DomainService→commit→Redis pending_add_followup→message; ошибка последнего Redis уже после commit | T/C/I атомарны; сообщение stored/pending после commit; followup registry best-effort, его ошибка не меняет success |
| [bot/handlers/whois.py](../src/bot/handlers/whois.py) on_whois_action(follow)→_track | Карточка /whois использует WhoisAction; последующее follow из неё не создаёт отдельный list writer; S→add→commit→followup/message | Общая tracked policy; исходный домен callback остаётся subscription identity |
| [bot/handlers/list_domains.py](../src/bot/handlers/list_domains.py) _send_page / callbacks page/filter/search | DomainService только list_for_user; собственной add реализации/нового enqueue нет, при последующем /whois→follow работает перечисленный WhoisAction, отдельного list add нет | Read-only вне writer change; downstream follow/wishlist идут через перечисленные WhoisAction handlers. Не придумывать отдельный list-add path |
| [bot/handlers/subdomains.py](../src/bot/handlers/subdomains.py) cb_subdomains_track | Предварительный read S кэша списка; второй S→add(original)→commit→callback | Intent во втором S, parent WHOIS; DNS/SSL/email original не меняются |
| там же cb_subdomains_track_all | Read S; один writer S, loop ограничен _MAX_DISPLAY_SUBDOMAINS; каждый add может enqueue до общего commit | Все новые T/C/I в writer S; counters только после commit, никакого prefix enqueue до rollback |
| [bot/handlers/wishlist.py](../src/bot/handlers/wishlist.py) cmd_wishlist→_add_to_wishlist; whois._add_to_wishlist_shortcut | S; сейчас quota **до duplicate**, cache lookup/ensure/enqueue по normalized original; warm expiry cache не enqueue | Shared Wishlist mutation policy с WebApp: validate/PSL→duplicate→quota→W+C+I(parent), **всегда** для новой W, включая warm; это явная совместимая коррекция duplicate/parent и выбранное согласование warm policy |
| там же on_wishlist_action(track), из notice keyboard | S→DomainService.add→remove W **без проверки success status**→commit→message | T/C/I и removal W в одном S; W удалять только added/added_pending/already_tracked; при invalid/limit/DB failure W сохранить. Cascade старого W intent — осознанный opt-out, не отмена нового T intent |
| там же dismiss / whois unwishlist | dismiss только markup, unwishlist удаляет W | dismiss не меняет I; явное удаление W отменяет только собственный I, другие subscribers не затрагиваются |
| [bot/handlers/download.py](../src/bot/handlers/download.py) on_confirm_add→_enqueue_checks_with_delay | S: bulk_add(T) возвращает count, bulk_ensure(to_add) по originals; commit→daily Redis counter→create_task(deferred enqueue). Task живёт только в процессе | Обязательно включить: actual inserted T rows/IDs, parent cache policy и I в том же S; убрать fire-and-forget. Сохранить pacing1s на cold intent через persisted next_attempt_at=DB time+index*1s; daily counter/FSM/message после commit best-effort, без fake rollback |

Bot download не должен считать cache-created list доказательством newly inserted
subscription: current bulk_add возвращает только число, а to_add может содержать
concurrent duplicate. Предлагается новый batch repository method с
INSERT ON CONFLICT DO NOTHING RETURNING typed rows, старый bulk_add count API
сохранить для прочих callers/tests. Для этих actual inserted rows вычислить
parent и cold/warm policy; parent bulk ensure, batch insert I в том же S.
Не превращать это в TASK-0140 parser/import performance framework.

### Явные direct исключения

| Source | Решение и предел гарантии |
|---|---|
| [tasks/scheduler.py](../src/tasks/scheduler.py) scheduler_tick | Оставить direct check_domain: read due cache в законченном S, затем enqueue; DB next_check_at — существующий повторный discovery каждые5min. Не transactional add и не SQL receipt нового intent |
| [bot/handlers/notifications.py](../src/bot/handlers/notifications.py) cb_refresh | Read ownership S→direct enqueue(check_domain, callback.domain) после S; нет создания subscription. Оставить best-effort direct refresh, не объявлять durable. Нынешний original routing отдельно не переделывать под видом outbox |
| [bot/handlers/check.py](../src/bot/handlers/check.py) cmd_check / whois._force_refresh / _send_whois_card | Live get_or_fetch с cooldown, не создание T/W; direct sync lookup/cache read, не заменять intent. WHOIS/refresh freshness ADR045/046 прежние |
| Whois-card DNS/SSL/deep-email/subdomain jobs, их cron; notification senders/tasks | Другие subsystem/direct fanout, не this WHOIS subscription intent. SSL/DNS/email original routing, Wishlist registered→free-only/first-fetch/error guards и sender exact subscription identity сохраняются |
| DomainService.remove/list/lookup и read factories | Все constructor callers получают согласованную typed DI, но read/remove не создают I; explicit delete лишь отменяет принадлежащий subscription I |

Это полный набор check_domain enqueue producers в inspected src: DomainService→
Facade, WebApp Wishlist, bot Wishlist, bot download, WHOIS scheduler и notification
refresh. Отдельных transactional list-add enqueue не найдено. rg повторить
перед реализацией/после любого изменения signature.

## 3. Одна конкретная схема (DDL ТОЛЬКО ДЛЯ REVIEW)

UUID создаёт приложение, extension/DB uuid generator не нужен. SQL ниже не
исполнялся, новой Alembic revision/ORM model нет. Owner не копируется: JOIN
через ровно один FK подписки даёт user_id и original domain. Нет arbitrary JSON.

```sql
CREATE TABLE whois_check_intents (
    id uuid PRIMARY KEY,
    tracked_id bigint UNIQUE REFERENCES user_domains(id) ON DELETE CASCADE,
    wishlist_id bigint UNIQUE REFERENCES wishlist(id) ON DELETE CASCADE,
    target_domain text NOT NULL REFERENCES whois_cache(domain) ON DELETE RESTRICT,
    source text NOT NULL CHECK (source IN (
        'webapp_add','webapp_import','webapp_wishlist','bot_add','bot_whois_add',
        'bot_subdomain','bot_subdomain_all','bot_download','bot_wishlist_add',
        'bot_wishlist_move')),
    state text NOT NULL DEFAULT 'ready' CHECK (state IN (
        'ready','publishing','awaiting_ack','running','completed','canceled')),
    dispatch_epoch bigint NOT NULL DEFAULT 0 CHECK (dispatch_epoch >= 0),
    attempts bigint NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    next_attempt_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    lease_token uuid,
    lease_until timestamptz,
    finished_at timestamptz,
    outcome text CHECK (outcome IN ('lookup_success','lookup_error')),
    last_error_code text CHECK (last_error_code IN (
        'redis_unavailable','publication_unknown','job_missing',
        'job_terminal_without_receipt','invalid_job','parent_busy',
        'worker_lease_expired','invalid_identity')),
    CONSTRAINT ck_intent_owner CHECK (num_nonnulls(tracked_id,wishlist_id)=1),
    CONSTRAINT ck_intent_source CHECK (
        (wishlist_id IS NOT NULL AND source IN ('webapp_wishlist','bot_wishlist_add'))
        OR (tracked_id IS NOT NULL AND source IN (
            'webapp_add','webapp_import','bot_add','bot_whois_add','bot_subdomain',
            'bot_subdomain_all','bot_download','bot_wishlist_move'))),
    CONSTRAINT ck_intent_target CHECK (
        octet_length(target_domain) BETWEEN 1 AND 253
        AND target_domain ~ '^[a-z0-9.-]+$'),
    CONSTRAINT ck_intent_lease CHECK (
        (state IN ('publishing','running') AND lease_token IS NOT NULL AND lease_until IS NOT NULL)
        OR (state NOT IN ('publishing','running') AND lease_token IS NULL AND lease_until IS NULL)),
    CONSTRAINT ck_intent_finish CHECK (
        (state='completed' AND finished_at IS NOT NULL AND outcome IS NOT NULL)
        OR (state='canceled' AND finished_at IS NOT NULL AND outcome IS NULL)
        OR (state IN ('ready','publishing','awaiting_ack','running') AND finished_at IS NULL AND outcome IS NULL))
);
CREATE INDEX ix_whois_intents_due ON whois_check_intents(next_attempt_at,id)
    WHERE state IN ('ready','publishing','awaiting_ack','running');
CREATE INDEX ix_whois_intents_retention ON whois_check_intents(finished_at,id)
    WHERE state IN ('completed','canceled');
CREATE INDEX ix_whois_intents_target ON whois_check_intents(target_domain);
```

DB regex не заменяет IDN/PSL validation. Writer получает normalized original
из созданной T/W и registrable_domain(original) из bundled offline PSL;
target должен совпасть с stored registrable_domain. Cache ensure до I в том
же S. Consumer проверяет FK/parent identity, invalid_identity сохраняет I
для диагностики/retry, не делает запрос на подменённый target.

Unique FK = максимум один I на создание этой subscription. После retention
purge duplicate request к существующей T/W всё равно не создаёт I: stage
вызывается только при actual inserted row. Delete+re-add создаёт новую T/W ID
и UUID, не наследует result/epoch старого события. Общий parent у нескольких
users/subdomains **не объединяет** I: каждый получает попытку. Это сознательно
проще parent generation/watermark/coalescing таблиц; цена — возможные повторные
lookups одного parent. Оптимизацию coalescing здесь не обещать/не реализовывать.

Удаление subscription или user (существующий users→T/W CASCADE) — **явная
отмена** её intent посредством FK CASCADE, включая pending/terminal metadata.
Это privacy/opt-out, исключение из retention, не silent drop при retry.
Успешное одноразовое Wishlist notice также завершает W по прежнему контракту
sender и тем самым отменяет её оставшийся I; правила sender не переписываются. Другие
T/W/I того же parent остаются. Поздняя job с отсутствующим UUID ничего не
воссоздаёт. canceled сохраняется только для явной административной отмены
конкретного I; автоматического dead-letter/drop по max_attempts нет.

Cache orphan cleanup исключает любые target_domain из I, включая retained
terminal rows; FK RESTRICT — backstop, не CASCADE work при cache GC. После
purge/cancel существующие tracked/Wishlist parent references продолжают
защищать cache. Никаких snapshots/contacts, notes, tokens или chat IDs в I.

## 4. Writer DI, identity, транзакция

Планируемые signatures (псевдокод, не новый runnable API):

```text
WhoisIntentRepository(session).stage_created(subscription, source, not_before) -> UUID
DomainService(..., intents: WhoisIntentRepository, source: IntentSource, facade, limits)
WishlistMutationService(wishlist_repo, cache_repo, intents, limits, source)
```

Все repos writer share **тот же AsyncSession**; не открывают nested get_session
и не commit самостоятельно. Facade сохраняет get_or_fetch для read callers;
transactional service больше не вызывает enqueue_check. Shared small Wishlist
mutation service используется WebApp wrapper и bot helper; HTTP DTO сохраняет
WebApp service, не протаскиваем aiohttp/aiogram в service.

Фабрики/handlers валидируют required queue/publisher configuration и intent DI
до business writes. Configured ArqRedis object необходим как сейчас; live ping/
enqueue перед commit не нужен. Missing DI→контролируемый queue_unavailable503
(бот — локализованный отказ до записи). Duplicate lookup без записи может
сохранить нынешний duplicate result; WebApp /add preflight остаётся перед S.
Missing schema — DB failure/rollback, не memory fallback.

Subscription insert должен отличать actual inserted row от ON CONFLICT existing.
Preserve прежние repository APIs, добавить typed insert-returning-created/batch
методы для writer. Duplicate check до квоты; при конкурентном add взять user row
lock и повторить duplicate/count в S, затем INSERT ON CONFLICT RETURNING:
проигравший возвращает already_*, без лишнего I. Wishlist и tracking quotas
независимы. Один user row lock на batch допустим; network I/O внутри него нет.

WebApp import unexpected DB/flush/commit error откатывает весь batch T/C/I;
normal invalid/limit statuses формируют прежний partial summary. Bot track_all
и confirmed download также сохраняют единый writer S. Нет before_commit hook,
post-commit create_task или компенсационного delete Redis jobs. Cancellation
закрывает S/rollback; неоднозначный DB commit reply клиенту не доказывает
rollback: explicit retry дедуплицируется по persistent subscription, не создаёт
новый I. Не обещать отличить commit-unknown от failed без отдельной проверки DB.

### Неоднозначный DB commit — отдельный proposed error contract

Рекомендуется для перечисленных writers небольшой opt-in
`get_whois_mutation_session()` с тем же sessionmaker/repository S и обычным
commit-on-exit, который отличает failure до commit/подтверждённый DB rollback
от disconnect/timeout непосредственно во время commit. Не менять semantics
остальных get_session callers. Невозможность rollback после disconnect не
доказывает, что COMMIT не был выполнен сервером.

Для неизвестного исхода вернуть503 `{"error":"commit_unknown"}`, **не**
import_failed/«всё отменено» и не added/«проверка завершена». Новый code/локали
явно требуют согласования этого gate: «Не удалось подтвердить сохранение;
проверьте список или повторите действие вручную». Input/File остаются; никаких
автоматических mutation retries или выдуманного import summary. Бот показывает
тот же смысл без ложного success/rollback. При фактическом commit I существует
и восстанавливается независимо от ответа; explicit retry использует прежние
unique subscriptions/actual-created flag, поэтому не создаёт второй I.

Не добавлять request-history/idempotency-log таблицу и не реконструировать
исходные batch counters по текущему содержимому портфеля: это не доказательство
исхода именно того batch. Confirmed DB failure по-прежнему rollback/import_failed;
known durable commit + publisher failure — обычный stored pending, не этот code.
Cancellation в commit-фазе также считается неизвестным исходом для вызывающего,
если подтверждение не получено; при оборванном HTTP соединении ответ доставить
нельзя, но server logs/последующий retry не должны объявлять «ничего не сохранено».

## 5. Publisher protocol / leases / реальные Job и None

Publisher — новая bounded ARQ cron function, зарегистрирована в существующем
WorkerSettings: startup discovery и каждые5s. Не отдельный daemon/process/pool;
использует существующие worker Redis/DB DI. Defaults для будущих positive Limits:
batch20, concurrency4, Redis operation timeout2s, publisher lease30s,
reconcile30s, worker lease120s (worker timeout остаётся60s), retention7days,
cleanup batch1000. При отсутствии живого worker/publisher guarantee ждёт его
восстановления, не маскирует это вечным HTTP pending success без диагностики.

Discovery: partial-index query state active AND next_attempt_at<=DB clock,
ORDER BY next_attempt_at,id LIMIT20 FOR UPDATE SKIP LOCKED. В короткой S:
ready/awaiting_ack/expired publishing→publishing с новым lease_token;
expired running→новая dispatch_epoch и publishing. next_attempt_at=lease_until
у leased/running. Commit **до** любого Redis I/O. Не сканировать50k domains.
Все последующие updates CAS по id+epoch+state+token и unexpired lease; CAS0
означает lost ownership/consumer completed, ничего не «чинить» поверх нового state.

Job ID `ww-whois-intent:<uuid hex>:<dispatch_epoch>`. Payload только
`check_domain_intent(intent_id, dispatch_epoch)`; domain читается из committed DB.
Function/queue — константы приложения, protocol не из клиента. `_expires=600s`;
future bot-download pacing реализован DB next_attempt_at, а не растущим
недолговечным enqueue loop. Job ID стабилен внутри epoch, новая epoch только
после доказанного отсутствия жизнеспособной текущей работы/expired worker lease.

| Наблюдение | Действие (никогда не completed по Redis) |
|---|---|
| enqueue вернул настоящий Job | CAS→awaiting_ack, next check через30s; SQL receipt ещё нет |
| enqueue вернул None | Re-read SQL receipt/state, затем bounded public Job.info()/status() для **того же ID и queue**; сравнить function/args/epoch |
| valid queued/deferred/in_progress и payload существует | await SQL receipt, reconcile через30s; не увеличивать epoch просто из-за возраста/очереди |
| complete/failed kept result без SQL receipt | После истечения running DB lease retire epoch→ready/backoff; kept result не доказательство нашей попытки |
| missing payload, not_found, malformed/mismatched info | Не считать принятым. После re-read SQL/running lease fence retire epoch→ready/backoff; чужой payload не запускать/не удалять |
| timeout/Redis exception, в том числе enqueue reply unknown | Не делать немедленный replay/refund/delete; CAS→ready с backoff **той же epoch**. На следующем tick stable ID позволяет dedup/reconcile; consumer running/completed выигрывает CAS |

Инспектирован frozen ARQ0.28.0: connections.ArqRedis.enqueue_job проверяет
существование **job key ИЛИ result key**, возвращает None также при WatchError;
Job.status читает result/in_progress/zscore, а не SQL receipt; Job.info может
вернуть kept JobResult. WorkerSettings.keep_result=0 сейчас, но protocol не
должен зависеть от отсутствия kept results. Legacy direct check_domain jobs с
random IDs и иным function не удовлетворяют новый intent. Mock None не доказывает
созданную job. Публичные status/info — snapshot, не транзакция с DB; безопасный
исход гонки — повторная попытка, но не потеря I. Не перечислять всю Redis queue.

Backoff: min(5 * 2^min(attempts,6),300)s, DB next_attempt_at, без sleeps. Счётчик
не обнуляется из-за restart; overflow не wrap, saturated attempts. Нет max-tries
terminal drop. После10 последовательных ошибок агрегированный ops health
сигнал/лог со stable code, без per-row DB audit/Telegram spam/notes/domain payload.
Metrics: active count/oldest age по индексу, attempts/error classes, publisher
last successful tick. Operational repair остаётся видимым, не unlimited admission.

## 6. Consumer receipt и fencing

Новая task check_domain_intent читает UUID+epoch из SQL. Нет строки/completed/
canceled/не тот epoch — noop без lookup и fanout. В короткой S claim
ready/publishing/awaiting_ack (или expired running)→running с **новым** token,
lease120s, next_attempt_at=lease_until; commit. Fresh running token другого
consumer→noop, не ack. Consumer может стартовать раньше publisher mark; его
running/completed state делает старый publisher CAS недействительным.

Затем существующий parent Redis in-progress lock. Busy lock = не выполненная
проверка: CAS running→ready новой epoch, retry через5s, без receipt. Для общего
check_domain core заменить lock value на UUID и release на compare-delete;
это узкая защита от удаления более нового lock старым finally, включая direct
callers. Не объявлять Redis mutex глобальной exactly-once/cache-order гарантией.

Network lookup вне SQL locks. После результата открыть короткую S:
SELECT intent FOR UPDATE; проверить epoch/token/running/unexpired lease и
существующую subscription/target identity. При stale claim rollback/noop,
никакого cache write/receipt/fanout. В **том же** S выполнить существующий
WhoisCacheRepository.upsert либо update_fail и intent→completed/outcome/finished_at;
очистить lease, commit. Простого ack после вызова нынешнего check_domain
недостаточно: он может return на lock skip, а cache commit сейчас внутри helpers.
Нужны минимальные receipt hooks в _handle_success/_handle_failure, с прежней
семантикой данных/diff/TTL. Нет сети внутри receipt S.

Только победитель cache+receipt commit запускает прежний best-effort notification/
followup fanout. Это не durable notification outbox. Повтор после receipt не
делает lookup/cache diff/fanout заново; crash до receipt может повторить lookup.
Unexpected worker exception/cancellation не ack, running lease истекает и
publisher восстанавливает epoch. Worker timeout60s < lease120s; при будущей
смене timeout validation должна сохранять запас lease. Lease expiry/clock
сравниваются по PostgreSQL clock_timestamp(), а не локальным часам процессов.

```mermaid
stateDiagram-v2
    [*] --> ready: subscription and intent commit
    ready --> publishing: short SQL claim
    publishing --> awaiting_ack: Job or validated live job
    publishing --> ready: unknown or failed publication with backoff
    publishing --> running: consumer wins before publisher mark
    awaiting_ack --> running: worker claim
    awaiting_ack --> ready: missing or terminal job without receipt
    running --> completed: cache result and SQL receipt commit
    running --> ready: expired lease or busy parent; fenced new epoch
    ready --> canceled: explicit administrative cancellation
    publishing --> canceled: explicit administrative cancellation
    awaiting_ack --> canceled: explicit administrative cancellation
    running --> canceled: explicit administrative cancellation
```

Subscription/user deletion cascades any state to absence (explicit opt-out).
It cannot delete other subscribers' I or recreate removed subscriptions.

## 7. Crash / failure matrix

| Boundary | Durable state / recovery |
|---|---|
| DB validation/flush/commit failure | T/W/C/I rollback; ни один publisher не видит I; import без successful counters |
| DB commit reply disconnect/timeout | Typed commit_unknown, без утверждения rollback/success; если DB committed, I recovered; explicit retry дедуплицируется |
| Commit success, producer dies до HTTP/message | I ready; tick/startup discovers; user explicit duplicate retry не создаёт второе I |
| API admission Redis missing/down | TASK-0142 даёт503rate_limit_unavailable **до** business transaction; T/W/I отсутствуют. Это не publisher outage |
| DI отсутствует до записи | Controlled queue_unavailable/no writes; не притворяться configured pending |
| Publisher unavailable после durable commit | Success added_pending/added Wishlist остаётся stored; backlog/retry, не fake rollback503 |
| Publisher dies после SQL claim до Redis | Lease30s истекает, другой publisher claims; нет network under DB lock |
| Job accepted, reply/mark lost | Stable ID той же epoch, None требует reconciliation; consumer receipt/state fence не перезаписывается |
| Старый publisher возобновился после lease/новой epoch | CAS0, не clears lease/state/job нового владельца |
| Redis job expired/data loss/kept result без receipt | Нетерминальный I сохраняется; reconcile/expired running lease→новая epoch/job |
| Worker dies/DB commit failure до receipt | Нет completed; retry после lease, lookup может повториться |
| Worker paused за пределами lease, новый consumer | Старый cache+receipt CAS не проходит, rollback; не удаляет чужой parent lock |
| Cache+receipt commit, crash до ARQ finish/fanout | I completed, replay noop; Telegram notification не гарантирована этим ADR |
| Subscription/user deletion | Явная отмена только своих I; поздний consumer не resurrection |
| PostgreSQL/Redis недоступны длительно | Не terminal drop; eventual guarantee условна восстановлением/живым publisher/worker; monitoring backlog |

## 8. API/bot UX и counters после commit

Wire statuses сохраняются, новые DTO поля **не предлагаются**:

| Outcome | Response / UI после writer S |
|---|---|
| Новая tracked subscription с expiry cache |201added, cache display без заявления свежего lookup |
| Новая tracked subscription cold/ambiguous |201added_pending: сохранён, проверка ожидается durable; не «не удалось добавить» при publisher outage |
| tracked duplicate |200already_tracked; duplicate before quota, без нового I; предыдущий I продолжает recovery |
| Новая Wishlist subscription (в том числе warm) |201added: сохранён; фоновая проверка запрошена, completion не утверждается |
| Wishlist duplicate |200already_wishlist без I; independent tracked membership не меняется |
| Import | прежние added/added_pending/already_tracked/invalid/limit/duplicate counters; imported=sum трёх success, без обещания completed checks |
| DB commit outcome неизвестен |503commit_unknown, RU/EN неопределённость/проверить список/explicit retry, без success counters |
| Required DI/DB failure до durable commit |503 существующего controlled error class, rollback; input/File сохранён |
| API rate admission429/503 | прежние typed codes/Retry-After/manual retry/state guards TASK-0142; outbox не обходит limiter |

RU/EN pending тексты и bot summaries явно говорят «сохранено, проверка в фоне»,
без гарантии Telegram followup. Redis pending_add_followup остаётся best-effort
совместимостью: регистрировать по parent, display/ownership брать по original;
неудача регистрации/counter/FSM после commit не должна давать ложный отказ в
добавлении. Это не durable notification delivery. В initial reply нет вызова
publisher/ожидания job: actual outcomes формируются только из committed DB.

## 9. Migration, retention, rollout — план, не исполнение

`uv run --frozen alembic heads` на inspected main дал единственный
`20261206_mute_ip_same_ns`. Перед будущей revision повторить heads/fetch;
down_revision именно актуальный head, не выдуманный идентификатор. Сейчас
новая revision не создавалась, DDL не выполнялся.

Одна additive migration: новая таблица/constraints/indexes выше, без изменения
существующих subscription данных/WHOIS caches. UUID app-generated; SQL literal
defaults корректно quoted, server CURRENT_TIMESTAMP для дат. Проверить на
PostgreSQL16 upgrade→inspect catalog→insert/commit/new AsyncSession→downgrade→
upgrade, single head и FK/index/CHECK semantics. SQLite не использовать.

**Backfill не предлагается**: невозможно доказать, какие старые ephemeral jobs
были потеряны. Гарантия начинается для commits обновлённых producers после
cutover, не задним числом для historical placeholders. Existing due scheduler
сохраняется, но rows с next_check_at=NULL не объявляются восстановленными им.
Если историческая catch-up работа нужна, это отдельное явно одобряемое изменение
gate (с bounded cursor/выбором subscribers), не скрытая миграционная full scan.

Rollout после разрешения реализации: migration на synthetic CI; все consumers общей очереди поддерживают новый
consumer/publisher **до** включения новых producers (не только один worker); drain/restart всех
старых bot/WebApp producers (включая /download), завершить их in-flight S,
проверить configured DI/schema/protocol. С этого cutover все перечисленные
transactional paths пишут I. Старые direct jobs можно дренировать; они не ack
новые I и их results не блокируют UUID job namespace. Нет mixed producer
fallback на enqueue-before-commit. Production rollout/backup не выполняется
этой фазой; production потребует отдельного поручения и свежего verified pg_dump.

Cleanup отдельным bounded DB tick: только completed/canceled finished_at<now-7d,
LIMIT1000 по retention index; active rows никогда не удаляются по возрасту/
attempts. Explicit unsubscribe/user erasure CASCADE отдельно разрешён как
withdrawal. Parent cache cleanup не удаляет retained I targets.

Downgrade блокируется, если есть хоть один nonterminal I. Сначала остановить
новые writers, оставить совместимый worker/publisher, drain до receipts либо
явно согласованных cancellations, проверить SQL active=0, только затем drop
новой таблицы/terminal metadata. Не переключать binary на старый writer путь
при живом backlog и не превращать downgrade в drop accepted work. При outage
DB/Redis drain ждёт восстановления; force-drop fallback не предлагается.

## 10. Минимальный будущий touch list и test gate

После отдельного одобрения: одна migration/model/repository для I; typed
writer DI/factories в DomainService/shared Wishlist mutation и их callers из
таблицы; bot download actual-returning IDs/parent intent staging; WebApp/bot
post-commit result/error/locales; один publisher и один ARQ consumer, registration/
startup cron; минимальные cache receipt/lock hooks check_domain; cache orphan
exclusion; positive Limits publisher/retention. Сигнатуры старых bool/count
repository методов не ломать; все spec/autospec fixtures обновить явно.

Не трогать history0111, parser/import perf0140, глобальный lint0141/dev0144,
metadata override0143, SSL/DNS/email models/schedulers, auth/HMAC/TTL/CORS/API
limiter budgets, VDS/workflows/locks/icon assets и production orchestration.

| Будущий deterministic test | Обязательное доказательство |
|---|---|
| Writer real PostgreSQL, commit+новый Session | T/W/I атомарны, FK/constraints/unique; warm/cold/duplicate/quota/IDN/PSL, concurrent same subscription |
| Commit outcome unknown | Потерять ответ после реального COMMIT: rows/I существуют в новом Session, UI commit_unknown не rollback; retry не дублирует I. Отдельно confirmed rollback |
| WebApp/bot/download/track_all import barriers | Первый stage успешен, второй DB fail→нет I/T/W из batch и нет Redis job; сохранить notes/flags/groups/independent Wishlist |
| Publisher видимость | Barrier до writer commit: claim пуст; после commit принимает именно I; commit failure не публикуется |
| Настоящий ARQ Job | enqueue returns Job, проверить job.info function/args, запуск consumer через настоящий Worker, SQL receipt из новой Session |
| Отдельно None | Existing queued/deferred/in_progress и kept success/failure result; mock None не заменяет Job test; только SQL receipt terminal |
| Publisher batch: первая Job принята, второй enqueue падает | Все subscription/I уже committed; A не удаляется, B остаётся retryable; нет распределённого rollback или fake failed import |
| Redis loss/expiry/reconnect | После publish удалить только свои job keys/queue member, сохранить DB; recovery новая epoch и реальная попытка, отсутствие history scan |
| Crash publish→mark / competing publishers | Barriers+SKIP LOCKED/expired lease; старый CAS0 не меняет новый epoch/token; no SQL lock during Redis wait |
| Consumer replay/busy lock/timeout | Lock skip не ack; replay done noop; expired nonce не пишет cache/failure/receipt, compare-delete не удаляет новый lock |
| Cache+receipt atomicity | Commit error откатывает оба; success и WhoisError branches; crash после commit не повторяет lookup/fanout |
| User/subscription deletion/cache GC | Cascade только своего I; parent pin/RESTRICT; others сохраняются, missing-intent jobs noop |
| UI/bot real RU/EN | Publisher failure после commit→stored pending, не rollback503; DI/DB failure до commit→failure; no false completed lookup/followup |
| TASK-0142 отдельный scenario | Admission Redis unavailable→503 до DB, ноль T/W/I. Pending scenario: настоящий admission успешен, barrier лишь затем ломает publisher; не bypass limiter |
| Migration/retention/downgrade | Catalog/round-trip PG, no active purge, terminal retention; downgrade refuses backlog; no new scheme in phase1 |

Все будущие tests — ordinary bounded synthetic PostgreSQL/Redis, actual ORM и
spec/autospec, barriers/короткие timeout, без timing races/нагрузочных/external
probes. В фазе1 новых tests/experiments нет; baseline CI1991/337 сохраняется.

## 11. Конкретное решение, которое требуется на gate

Просим review именно единого варианта выше:

1. Per-subscription I без parent coalescing, completion=durable lookup attempt
   (success **или** persisted WhoisError), не Redis acceptance/Telegram guarantee.
2. FK cancellation/privacy и parent RESTRICT/retention7d; no historical backfill,
   cutover-only guarantee с явным ограничением старых NULL next_check_at.
3. Epoch/SQL receipt+lease protocol и минимальные check_domain hooks/compare-delete;
   Job/None/result reconciliation без уничтожения jobs/автоматического replay.
4. Включение всех bot/download paths; согласование bot Wishlist на parent+
   duplicate-before-limit+warm recheck и сохранение W при failed move.
5. Reuse wire statuses/счётчиков и новый honest pending UX; до-transaction API
   admission503 не меняется; proposed migration/rollout/downgrade/test boundaries.

До письменного решения в Issue/PR: task **claimed**, PR **draft**, ADR **proposed**.
Не выполнять submit/in_review/done, migration/product implementation или deploy.
