# ADR047 proposal — durable WHOIS intents (TASK-0138, phase 1)

**Accepted-design (2026-12-10), implementation pending review.**
[Gate approval](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282855725)
согласовал schema/protocol на docs head `8b13e381ce12b621b8f6a2efc9067ddfa45b80b8`
и разрешил фазу 2. Формулировки proposed/future/docs-only ниже описывают
исходный проект и завершённый gate фазы 1; разрешение текущей реализации —
[назначение фазы 2](../handoff/tasks/TASK-0138-webapp-queue-commit-boundary.md#назначение-фазы-2-реализация-после-gate--2026-12-10).
F04 остаётся open до приёмки кода; production migration/deploy не разрешены.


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
| [bot/handlers/download.py](../src/bot/handlers/download.py) on_confirm_add→_enqueue_checks_with_delay | S: bulk_add(T) возвращает count, bulk_ensure(to_add) по originals; commit→daily Redis counter→create_task(deferred enqueue). Task живёт только в процессе | Обязательно включить: actual inserted T rows/IDs, parent cache policy и I в том же S; убрать fire-and-forget. Сохранить initial pacing1s через durable batch/ordinal/eligibility reservations и ARQ defer из5.1, отдельно от next_attempt_at; daily counter/FSM/message после commit best-effort, без fake rollback |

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

## 3. Конкретная схема: intent и download pacing header (DDL ТОЛЬКО ДЛЯ REVIEW)

UUID создаёт приложение, extension/DB uuid generator не нужен. SQL ниже не
исполнялся, новой Alembic revision/ORM model нет. Owner не копируется: JOIN
через ровно один FK подписки даёт user_id и original domain. Нет arbitrary JSON.

```sql
CREATE TABLE whois_check_download_batches (
    id uuid PRIMARY KEY,
    initial_count integer NOT NULL CHECK (initial_count > 0),
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    next_ordinal integer NOT NULL DEFAULT 0,
    accepted_count integer NOT NULL DEFAULT 0,
    anchor_at timestamptz,
    anchor_ordinal integer,
    last_eligible_at timestamptz,
    last_ordinal integer,
    next_attempt_at timestamptz DEFAULT CURRENT_TIMESTAMP,
    lease_token uuid,
    lease_until timestamptz,
    initial_done_at timestamptz,
    UNIQUE (id,initial_count),
    CHECK (0 <= accepted_count AND accepted_count <= next_ordinal AND next_ordinal <= initial_count),
    CHECK (
        (accepted_count=0 AND num_nonnulls(anchor_at,anchor_ordinal,last_eligible_at,last_ordinal)=0)
        OR (accepted_count>0 AND num_nonnulls(anchor_at,anchor_ordinal,last_eligible_at,last_ordinal)=4
            AND 0 <= anchor_ordinal AND anchor_ordinal <= last_ordinal
            AND last_ordinal < next_ordinal
            AND last_eligible_at >= anchor_at + (last_ordinal-anchor_ordinal)*interval '1 second'
            AND accepted_count <= last_ordinal-anchor_ordinal+1)),
    CHECK ((lease_token IS NULL AND lease_until IS NULL)
        OR (lease_token IS NOT NULL AND lease_until IS NOT NULL AND next_ordinal < initial_count)),
    CHECK ((next_ordinal < initial_count AND next_attempt_at IS NOT NULL AND initial_done_at IS NULL)
        OR (next_ordinal=initial_count AND next_attempt_at IS NULL AND initial_done_at IS NOT NULL))
);
CREATE INDEX ix_whois_download_batches_due
    ON whois_check_download_batches(next_attempt_at,id)
    WHERE next_ordinal < initial_count;
CREATE INDEX ix_whois_download_batches_retention
    ON whois_check_download_batches(initial_done_at,id)
    WHERE initial_done_at IS NOT NULL;

CREATE TABLE whois_check_intents (
    id uuid PRIMARY KEY,
    tracked_id bigint UNIQUE REFERENCES user_domains(id) ON DELETE CASCADE,
    wishlist_id bigint UNIQUE REFERENCES wishlist(id) ON DELETE CASCADE,
    target_domain text NOT NULL REFERENCES whois_cache(domain) ON DELETE RESTRICT,
    download_batch_id uuid,
    download_batch_size integer,
    download_ordinal integer,
    dispatch_eligible_at timestamptz,
    initial_eligible_at timestamptz,
    FOREIGN KEY (download_batch_id,download_batch_size)
        REFERENCES whois_check_download_batches(id,initial_count) ON DELETE RESTRICT,
    UNIQUE (download_batch_id,download_ordinal),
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
    CONSTRAINT ck_download_pacing CHECK (
        (source='bot_download' AND download_batch_id IS NOT NULL
            AND download_batch_size IS NOT NULL AND download_batch_size > 0
            AND download_ordinal IS NOT NULL AND 0 <= download_ordinal
            AND download_ordinal < download_batch_size
            AND (initial_eligible_at IS NULL OR (dispatch_eligible_at IS NOT NULL AND dispatch_eligible_at=initial_eligible_at))
            AND (state NOT IN ('awaiting_ack','running','completed') OR initial_eligible_at IS NOT NULL))
        OR (source<>'bot_download' AND num_nonnulls(download_batch_id,download_batch_size,
            download_ordinal,dispatch_eligible_at,initial_eligible_at)=0)),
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
    WHERE state IN ('ready','publishing','awaiting_ack','running')
      AND (source<>'bot_download' OR initial_eligible_at IS NOT NULL);
CREATE INDEX ix_whois_intents_retention ON whois_check_intents(finished_at,id)
    WHERE state IN ('completed','canceled');
CREATE INDEX ix_whois_intents_target ON whois_check_intents(target_domain);
```

Header содержит только scheduling identity/counters/timestamps, не HTTP
request history/body/user/notes. UUID/count/ordinals, confirmed anchor и initial
slots изменяются только по transitions5.1 (repository CAS, никакого arbitrary
update API). Composite FK+CHECK обеспечивают ordinal<count своего batch;
initial_count нельзя менять под существующими references. Unique batch/ordinal
позволяет indexed cursor/holes/FK-ref lookup. Partial due index исключает
unconfirmed download I и не заставляет ordinary discovery просматривать весь
initial tail. Writer проверяет stage RETURNING count=N до commit; header
count/ordinals не создаются частично. Полный алгоритм initial/epoch slots —5.1.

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
выполняет необходимый cleanup и пробрасывается исходным CancelledError; до
начала commit — rollback, во время commit — diagnostic outcome unknown без
503 wrapper. Неоднозначный DB commit reply клиенту не доказывает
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
**CancelledError не является CommitUnknownError.** Opt-in helper ловит его
отдельно от обычных disconnect/controlled timeout exceptions, выполняет bounded
best-effort rollback/close cleanup (при необходимости shield только cleanup),
затем bare raise исходной cancellation. Cleanup failure/повторная cancellation
не подменяют её обычным503. Диагностировать можно sanitized phase/outcome,
без HTTP response/automatic replay и без утверждения rollback после COMMIT.
Общий get_session остальных callers не переписывается.

| Исход | DB / control flow / ответ |
|---|---|
| Cancellation до commit | Cleanup rollback/close, re-raise CancelledError; I не публикуется без commit |
| Cancellation во время await commit | Исход commit может быть неизвестен; cleanup и re-raise CancelledError, **не** CommitUnknownError/503; если DB committed, I recovered |
| Cancellation после подтверждённого commit | I durable; cleanup и re-raise CancelledError, не сообщать ложный rollback/не повторять mutation |
| Confirmed DB rollback/failure | Обычная controlled DB failure/import_failed, без successful counters |
| Disconnect/controlled timeout commit без caller cancellation | Обычный typed CommitUnknownError→503commit_unknown с неопределённым исходом, не fake rollback |
| Known commit + publisher failure | Stored pending success; не commit_unknown/rollback503 |

Будущие tests обязаны проверять propagation самого CancelledError и вызовы
cleanup отдельно для pre-commit/in-commit/post-commit, отсутствие ordinary503/
CommitUnknownError conversion и отсутствие автоматического replay. Оборванному
HTTP соединению ответ не обещается.

## 5. Publisher protocol / leases / реальные Job и None

Publisher — новая bounded ARQ cron function, зарегистрирована в существующем
WorkerSettings: startup discovery и каждые5s. Не отдельный daemon/process/pool;
использует существующие worker Redis/DB DI. Defaults для будущих positive Limits:
batch20, concurrency4, Redis operation timeout2s, publisher lease30s,
reconcile30s, worker lease120s (worker timeout остаётся60s), retention7days,
cleanup batch1000. При отсутствии живого worker/publisher guarantee ждёт его
восстановления, не маскирует это вечным HTTP pending success без диагностики.

Обычный discovery исключает unconfirmed initial download heads (см.5.1);
они выбираются отдельно по batch header index. Для прочих I: partial-index
query state active AND next_attempt_at<=DB clock,
ORDER BY next_attempt_at,id LIMIT20 FOR UPDATE SKIP LOCKED. В короткой S:
ready/awaiting_ack/expired publishing→publishing с новым lease_token;
expired running→новая dispatch_epoch и publishing. next_attempt_at=lease_until
у leased/running. Commit **до** любого Redis I/O. Не сканировать50k domains.
Все последующие updates CAS по id+epoch+state+token и unexpired lease; CAS0
означает lost ownership/consumer completed, ничего не «чинить» поверх нового state.

Job ID `ww-whois-intent:<uuid hex>:<dispatch_epoch>`. Payload только
`check_domain_intent(intent_id, dispatch_epoch)`; domain читается из committed DB.
Function/queue — константы приложения, protocol не из клиента. Для обычных
I `_expires=600s`; download использует persisted eligibility и expiry после
него, как в5.1, не discovery timestamp и не недолговечный enqueue loop. Job ID стабилен внутри epoch, новая epoch только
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

#### Ops implementation после code review4677f83

[Review P2-2](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284049717)
реализуется без новой SQL-схемы. Repository snapshot агрегирует active state/
error counts, oldest age, attempts/max attempts и retained completed/latest
receipt. Ordinary/published work использует predicate partial due index;
unconfirmed download tail — materialized active batch set и per-batch index
range, отдельно от terminal history. Возвращаются только bounded агрегаты,
не строки/домены/UUID. Terminal progress ограничен текущей retention и так
помечен, не выдаётся за all-time delivery counter.

Publisher сохраняет совместимый returned attempted-claims count, но ops его
не использует как success. Отдельный TickProgress считает confirmed только
после live Job/validated None + успешного SQL publish CAS и commit; CAS0 —
superseded, missing/terminal/invalid/unknown — stable error class. Last successful
publish tick обновляется только при confirmed>0 и отсутствии ошибок tick,
не по claims, idle poll или факту Redis Job без SQL acknowledgement.

Error streak — число failed observations по агрегированным classes до clean
confirmed progress (или свежего empty snapshot). Пустые backoff ticks не
инкрементируют/не сбрасывают его. После10 ошибок один aggregated degraded
warning, не alert на каждую строку; clean recovery сбрасывает streak и даёт
info. SQL snapshot по умолчанию раз60s и при progress/errors, не более одного
snapshot на tick. Periodic aggregate info — раз60s, repeated degraded warning
— не чаще300s. Дополнительный диагностический backlog threshold требует
одновременно count>=1000 и age>=3600s; это ops warning, не новый lookup SLA.
Все интервалы/пороги — positive Limits/env.

Shared Redis `ops:whois_intents` — disposable telemetry JSON с24h TTL:
WATCH/one transaction без retry loop; существующий hourly ops report читает
только whitelist scalar/error aggregates, sample time и last successful tick.
При Redis outage используется process-local aggregate log с тем же cooldown;
после restart/удаления telemetry diagnostics могут начать новую streak, SQL
intent recovery от неё не зависит. Это не новая durable delivery/history
таблица, не источник publication/recovery решений и не production probe.

### 5.1. Durable initial download eligibility — исправление P2

Замена `next_attempt_at=t+ordinal*1s` отвергнута: это discovery/backoff timestamp,
не ARQ eligibility. При tick5s она схлопывает уже due rows. Рекомендуется один
вариант: **durable batch cursor и последовательная initial publication внутри
batch**, с persisted reservation до RPC и явным `_defer_until`. Concurrency4
остаётся между разными batches/обычными intents, не между initial jobs одного
скачивания. Это не parent coalescing и не глобальный limiter lookup.

В writer S после actual INSERT RETURNING выбрать cold intent rows в порядке
исходного parsed list (не порядке RETURNING/parent set). При N>0 создать один
batch UUID с initial_count=N и ordinals0…N-1; при N=0 batch не создаётся.
Batch+T/C/I commit атомарны. Все initial I сразу discoverable, но обычный intent
publisher **исключает** source=bot_download AND initial_eligible_at IS NULL:
их выпускает только batch protocol. Ни Tx-created_at, ни commit timestamp,
ни mutable next_attempt_at не являются eligibility anchor.

**Отдельные поля:** immutable batch UUID/count и I batch/size/ordinal; одна
current-epoch `dispatch_eligible_at` reservation; после подтверждения initial
publication — immutable I.initial_eligible_at. В header anchor_at/anchor_ordinal
фиксируют первый подтверждённый слот, last_eligible_at/last_ordinal — последний;
next_ordinal — durable cursor, accepted_count — число подтверждённых initial
publications. Anchor не обновляется при lease/retry/restart; gaps хранятся в
последующих slot timestamps, не путём переноса старых accepted slots.

**Одна unconfirmed initial позиция на batch до подтверждения.** Короткая S берёт
batch row FOR UPDATE SKIP LOCKED, затем её current-ordinal I; фиксирует
batch/intent lease tokens и commit. SQL locks не удерживаются в Redis RPC.
Batch owner может последовательно обработать несколько ordinals в пределах
lease и общего budget20/tick. Lease30s, RPC timeout2s прежние. Другой publisher
не запускает parallel initial RPC той же batch; после expiry действует fencing
и reconciliation ниже. На каждый write CAS нужны batch token, intent token,
current ordinal, epoch и unexpired leases. CAS0 не изменяет slot/cursor.

Для ещё не имеющей reservation головы ordinal k выделить слот в короткой S:

```text
now = ceil(clock_timestamp() in milliseconds)   # SQL clock, не часы процесса
candidate = now + 1000ms
if batch.last_eligible_at exists:
    candidate = max(candidate,
        batch.last_eligible_at + (k - batch.last_ordinal) * 1000ms)
persist I.dispatch_eligible_at=candidate for current dispatch_epoch; COMMIT
then enqueue_job(..., _job_id=UUID/epoch,
                 _defer_until=candidate,
                 _expires=max(0, ceil(candidate - reservation_now in seconds)) + 600s)
```

Lead1s — future positive Limits constant для этого batch protocol, spacing1s
сохраняет нынешний download contract. Header anchor остаётся NULL до первого
подтверждения, но candidate уже durable в I до RPC; crash не теряет reservation.
В пределах **одной epoch слот никогда не меняется**. Expiry отсчитывается с
запасом от eligibility, а не только enqueue: дальний слот в большом файле не
истекает до своего `_defer_until`. Reconcile для deferred job назначается не
раньше eligibility+30s; valid deferred payload/score не является основанием
retire из-за ожидания. Redis score должен соответствовать persisted candidate
в целых milliseconds, включая при enqueue после реконнекта.

После настоящего Job либо валидированного None с live job того же ID/function/
args/epoch/**score** SQL CAS в одной S:

1. I.initial_eligible_at := dispatch_eligible_at, только если ещё NULL;
   state→awaiting_ack, clear intent lease; next_attempt_at>=eligibility+30s.
2. Если k=current cursor, accepted_count++, last_ordinal=k,
   last_eligible_at=initial_eligible_at; first accepted slot устанавливает
   anchor_at/anchor_ordinal один раз. next_ordinal продвигается за k и
   committed missing/canceled ordinals до следующего существующего I.
3. Если cursor достиг count — initial_done_at=DB clock, clear batch lease,
   next_attempt_at=NULL; иначе owner продолжает следующий serial RPC либо
   освобождает lease с batch next_attempt_at=DB clock для следующего tick.

Consumer может опередить publisher mark. Его начальный running claim для
unconfirmed head также **атомарно** фиксирует эти initial fields/cursor до
lookup: сначала lock batch, затем I, проверить UUID/epoch/current ordinal и
SQL clock>=dispatch_eligible_at. Ранний запуск не ack/lookup; оставляет recovery
на persisted eligibility. Повторный mark того же k не увеличивает count второй
раз. Подтверждение transport publication здесь не SQL processing receipt:
cache completion остаётся отдельной transaction из раздела6.

Для всех операций download с двумя rows (claim/mark/consumer/cleanup) lock order
batch→intent; не переходить от уже locked I к batch. Ordinary recovery применим
к download I только **после** initial_eligible_at!=NULL и использует этот же
порядок. Никаких network I/O под SQL locks и cache lock до подтверждённой epoch.

При unsubscribe cascade I может исчезнуть до mark. Это explicit opt-out:
header cursor пропускает отсутствующий ordinal по indexed lookup следующего
ordinal, не требует fetch всех5000 rows; не считает cancellation публикацией,
не увеличивает accepted_count, не меняет anchor/last slot. Сохранённая разница
ordinals оставляет промежутки отменённых позиций между accepted slots.
Пустой остаток →cursor=count/initial_done_at. Поздняя job удалённого I — noop.

#### Restart/reconcile и поздний publisher

| Состояние unconfirmed head | Единственное действие |
|---|---|
| Reservation есть, current lease ещё live | Другой publisher пропускает batch; никаких новых initial RPC той же batch |
| Lease истёк, valid current Job queued/deferred/in_progress существует | Новый owner сначала SQL-recheck и bounded public info/status. Подтвердить прежний slot/cursor, не переставлять живую job и не enqueue следующий ordinal до этого |
| Consumer уже зафиксировал running/initial fields/receipt | Re-read выигравшего state; cursor/count не дублировать, completed не reopen |
| None/not_found/terminal result без SQL receipt, нет live running lease | **До новой RPC** CAS retire epoch и commit нового future slot по формуле; initial cursor ещё не продвинут. В старой epoch slot не переписывать |
| Redis outage/timeout/unknown publication | Не advance cursor/anchor по exception. Backoff только mutable next_attempt_at, держать ту же reservation/epoch до reconciliation; нет immediate replay/refund/delete jobs |

Late old publisher может закончить сетевую RPC после утраты SQL lease: запретить
сам RPC задним числом невозможно. Но после retire его Job ID несёт **старую
epoch**, consumer SQL gate делает noop до lookup/cursor/cache write. Старый
publisher CAS не меняет новую reservation/anchor/lease/cursor. Если старый
consumer успел claim/freeze раньше retire CAS, он выигрывает SQL ordering:
retire CAS0 и новый publisher перечитывает accepted prefix. Так нет двух
действующих initial slots одной логической позиции, даже при неоднозначной RPC.
Не заявлять отсутствие harmless stale/noop transport jobs.

После первого подтверждения I initial slot **не переназначается**, даже при
retire processing epoch/Redis loss. Recovery публикация использует исходный
initial_eligible_at (он может быть overdue). Это уже повтор/восстановление ранее
опубликованной работы, а не новый первоначальный tail. Устранение всех overdue
jobs после остановки worker и интервал реальных lookup starts не обещаются.
У ещё ни разу не подтверждённого tail формула берёт max(now+1s,last slot+gap):
restart не выпускает сразу все его старые due timestamps.

Общий budget20 RPC/tick разделяется поровну между initial batch work и ordinary
publication/reconcile (10/10; свободная часть передаётся другому классу).
Выбор batches по next_attempt_at,id, SKIP LOCKED, round-robin по их heads;
не более4 leased batches/обычных операций параллельно, один serial initial RPC
на каждую batch. Это bounded publisher scheduling, не новый lookup rate/SLA.
Разные пользовательские файлы могут иметь одинаковые eligibility scores.

#### Временная диаграмма: eligibility, не обещание времени lookup

Для обычного tick/speed, когда RPC/SQL шаги успевают до следующего слота:

```text
writer: t=0 BEGIN ── commit=0.2 ── visible batch
publisher ticks:            5                   10
                            reserve/publish0..19  next20..
ARQ initial scores:         6,7,8,9,10,...,25      26,27,...
DB next_attempt_at:         leases/backoff/reconcile, НЕ источник score
```

| Сценарий | Начальные scores разных ordinals | Почему не burst |
|---|---|---|
| Commit0.2, first healthy tick5 | k0=6, k1=7, …, k5=11 (а не все5) | Serialized slot reservation + `_defer_until`, даже если все I due в DB |
| Long writer: Tx time0, commit32, tick35 |36,37,38,…| Anchor reservation только после наблюдения committed batch; Tx timestamp0 не используется |
| Restart50 после accepted prefix0…19 со scores6…25 | Новый tail20=51,21=52,…; anchor остаётся6 | Mutable discovery overdue не становится eligibility; tail использует now+1s |
| Crash до первой RPC, unconfirmed reservation6; restart50, job отсутствует | Новая epoch:51,52,… | Старый слот retired до RPC; late old epoch noop |
| Crash после Job0 принятой на6, до SQL mark; restart50 | Reconcile подтверждает0=6; новый1=51,2=52 | Старая accepted job может overdue, но новый initial tail не схлопывается |

При медленном Redis round-trip добавятся промежутки, а не уплотнение: для
следующей позиции max берётся **после** подтверждения предыдущей RPC. Workers
могут позднее начать несколько уже overdue jobs одновременно; это явно вне
первичного defer contract и не исправляется новым глобальным limiter.

#### Future deterministic pacing/cancellation test matrix (без запуска в фазе1)

| Case / управляемые barriers и SQL clock | Обязательное доказательство |
|---|---|
| Healthy5s tick / batch20 / concurrency4 / разные parents | Actual ARQ info/queue scores0…19 с разностью1s; никаких нескольких initial scores=5; payload и DB reservations совпадают |
| Writer commit32 вместо0.2 | До commit batch/I не discoverable; tick35 даёт36,37,…, не overdue0…N |
| Два publisher instances на одной batch | SKIP LOCKED/lease, один unconfirmed head/RPC; каждый ordinal подтверждён один раз, accepted_count/cursor не удваиваются |
| Две независимые batches | Их serial streams могут overlap; тест не вводит global1lookup/s |
| Crash reservation→RPC / RPC→mark / consumer→publisher mark | Candidate и epoch durable; restart reconcile actual Job отдельно от None; cursor/anchor/count корректны при обоих порядках |
| Истёк lease, новый future slot/epoch, поздний старый enqueue | Старый consumer не делает lookup/cache/cursor write; старый CAS0; новый slot не затёрт |
| Unknown publication + next_attempt_at backoff/lease changes | Score не выводится из этих полей; внутри epoch immutable reservation, нет automatic immediate replay |
| Redis loss/kept result/expired job после confirmed initial slot | SQL intent сохранён; recovery не теряет работу и не выдаётся за новый global pacing guarantee |
| Дальний deferred slot (большой bounded fixture без5000 одиночных insert) | Payload TTL живёт хотя бы до eligibility+600s, reconciliation не retire valid deferred job раньше срока |
| Cancellation/delete ordinal / terminal retention | Holes пропускаются через index, FK refs/anchor/last ordinal согласованы; header не purge при live refs/unhandled initial cursor |
| До commit cancel / during commit cancel / confirmed rollback / ambiguous commit / known commit+publisher outage | Разные исходы из раздела4; CancelledError остаётся cancellation после cleanup, ни503 wrapper, ни auto replay |


## 6. Consumer receipt и fencing

Новая task check_domain_intent читает UUID+epoch из SQL. Нет строки/completed/
canceled/не тот epoch — noop без lookup и fanout. В короткой S claim
ready/publishing/awaiting_ack (или expired running)→running с **новым** token,
lease120s, next_attempt_at=lease_until; для download head сначала initial
publication/slot/cursor transitions5.1 в той же S; commit. Fresh running token другого
consumer→noop, не ack. Consumer может стартовать раньше publisher mark; его
running/completed state делает старый publisher CAS недействительным.

Затем существующий parent Redis in-progress lock. Busy lock = не выполненная
проверка: CAS running→ready новой epoch, retry через5s, без receipt. Для общего
check_domain core заменить lock value на UUID и release на compare-delete;
это узкая защита от удаления более нового lock старым finally, включая direct
callers. Не объявлять Redis mutex глобальной exactly-once/cache-order гарантией.

Network lookup вне SQL locks. После результата открыть короткую S:
Для download сначала SELECT batch FOR UPDATE, затем intent; для прочих
SELECT intent FOR UPDATE. Проверить epoch/token/running/unexpired lease и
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

Одна additive migration: intent и download pacing header tables/constraints/indexes выше, без изменения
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

Batch header purge — только initial_done_at<now-7d и отсутствие **любых**
referencing I, LIMIT1000 по индексу; FK RESTRICT защищает live/retained refs.
All-canceled tail обрабатывает cursor skip из5.1 до initial_done_at. Header
без domain/user payload не держится навечно после каскадной отмены I.

Cleanup I отдельным bounded DB tick: только completed/canceled finished_at<now-7d,
LIMIT1000 по retention index; active rows никогда не удаляются по возрасту/
attempts. Explicit unsubscribe/user erasure CASCADE отдельно разрешён как
withdrawal. Parent cache cleanup не удаляет retained I targets.

Downgrade блокируется, если есть хоть один nonterminal I. Сначала остановить
новые writers, оставить совместимый worker/publisher, drain до receipts либо
явно согласованных cancellations, проверить SQL active I=0 и отсутствие unhandled initial batch heads, только
затем purge terminal I и drop I→batch header в FK порядке. Не переключать binary на старый writer путь
при живом backlog и не превращать downgrade в drop accepted work. При outage
DB/Redis drain ждёт восстановления; force-drop fallback не предлагается.

## 10. Минимальный будущий touch list и test gate

После отдельного одобрения: одна additive migration, I и download header models/repositories; typed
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
Дополнительная pacing/cancellation future matrix приведена в5.1.

## 11. Повторный gate после review ebb4cf6

[Каноническое решение](https://github.com/nmetluk/whois-watcher/issues/95#issuecomment-7590232616)
согласовало пять основных групп в принципе. Они не предлагаются к повторному
согласованию: per-subscription/no-coalescing, actual attempt+SQL receipt,
FK opt-out/retention/no-backfill, writer coverage/Wishlist alignment, honest
pending/opt-in commit_unknown и прежний API admission сохранены.

Сейчас на review только конкретная correction:

1. Download header table и I identity/ordinal/size/epoch slot fields с CHECK/
   composite FK/unique/indexes; writer row staging и cleanup/downgrade refs.
2. Serial unconfirmed head внутри batch, future slots/_defer_until/expiry,
   first-publication freeze/cursor и Job/None/consumer races, lease/epoch fencing,
   restart rebasing только неопубликованного tail. Никакого global lookup SLA
   или устранения всего previously-published overdue worker backlog.
3. Раздельные cancellation/confirmed rollback/ambiguous commit/known commit+
   publisher failure outcomes: cleanup и re-raise CancelledError, не503 wrapper.
4. Exact future deterministic pacing/cancellation matrix5.1; сейчас без новых
   runnable tests/experiments/DDL execution.

До письменного решения в Issue/PR: task **claimed**, PR **draft**, ADR **proposed**,
F04 **open**. Не выполнять submit/in_review/done, migration/product implementation
или deploy; остальные задачи не брать.


## Review correction: transient original followup identity

[Code review P2-1](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284049717):
регистрация add/_track использует parent key и отдельный `v1:user_id:original`
member для каждого normalised FQDN. Legacy integer member по-прежнему означает
только domain его ключа; отсутствующие original identities не угадываются.
Reader принимает и legacy original-domain key при direct original flush.
Перед каждым send — scoped current UserDomain lookup (user+original+parent),
не только User lookup. Карточка поддомена содержит real RU/EN original banner
и явно подписанные WHOIS данные родителя. Отписанные/foreign пары не получают
followup. Hint storage/send остаются best-effort после durable commit; новая
notification durability/history/таблица не добавляются.
