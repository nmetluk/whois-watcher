# Per-subsystem freshness — TASK-0113

**Status: accepted implementation, 2026-12-11.**
[Acceptance review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291825541),
merge `764889eac8f7f9872a4bf3610b13a7f1a2551085`/PR112; R113-01/02/03 closed.
Production migration/deploy remains separately gated. The phase1 proposal and
its original gate below are retained as design history.
[Gate review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6290498508)
and [phase2 authorization](https://github.com/nmetluk/whois-watcher/issues/111#issuecomment-7604818298). Inspected main
`106344eeec3d3e5e8ffd62d68f1364f4b2933cee`.
[Task](../handoff/tasks/TASK-0113-per-subsystem-freshness.md),
[Issue111](https://github.com/nmetluk/whois-watcher/issues/111),
[ADR048](decisions.md#048-per-subsystem-freshness-task-0113).
The original phase1 recommendation and gate conditions below are historical.
Phase2 and review fixes were implemented and accepted as recorded above; the
separate production gate remains in force.

## 1. Recommendation and boundaries

Reuse all four existing last-success fields, the WHOIS/DNS/SSL attempt fields
and all existing next-check/snapshot fields. Recommend **one additive migration
with five nullable columns**: `last_result_code` on each of the four cache tables
and `last_attempt_at` on email_intel_cache only. No new table, history, FK,
index, enum type, default-now, backfill, network endpoint or queue protocol.
The column contract is specified in section5; no DDL/migration is created here.

Why not no-migration: email failure does not persist an attempt timestamp;
WHOIS/SSL/email persist only error.message, which loses typed failure identity.
SSL no_https cannot safely be recovered by parsing an arbitrary provider message.
DNS/email clients reject incomplete snapshots but do not retain typed partial
provenance. Overloading last_error with a magic serialized protocol or guessing
from its text is rejected. Existing success fields alone solve neither gap.

Freshness describes the latest **retained, committed observation**, not every
started/cancelled request or an audit history. Last success is a completed,
accepted data snapshot. SSL's no_https is a negative observation at lastAttemptAt,
not acquisition of a certificate and not a network-down alert; the previous
certificate snapshot/lastSuccessAt is retained. DNS no_dns and email confirmed
absence are successful snapshots. A successful WHOIS query without a public
expiry remains registration-unknown; success is not a free-domain assertion.

No new guarantee of lookup completion time, queue delivery, exactly-once,
per-field history or stronger scheduler policy. ADR047 fencing/receipts,
subscription transaction boundaries, batching, retries and notice guards stay.
Deep email, DNS report and subdomain enumeration are explicitly separate reports,
not inferred fresh from the four basic caches. TASK-0111/0112 and new monitoring
subsystems are not included.

## 2. Source/field inventory at inspected main

Paths below are relative to the repository; linked files are source evidence,
not a claim that current semantics already implement the proposal.

| Subsystem/key | ORM fields already present | What current writers actually mean |
|---|---|---|
| WHOIS / registrable parent | WhoisCache: fetched_at, last_successful_fetch_at, nullable next_check_at, fail_count, last_error | check_domain success sets both dates after lookup, clears failure, writes snapshot. update_fail sets fetched_at=DB now and error/count/next, retaining last-success and snapshot. Empty ensure/bulk_ensure sets neither date. |
| DNS / original FQDN | DNSCache: last_checked_at, last_successful_check_at, nonnull next_check_at default now, last_changed_at, resolution_state, is_reachable, fail_count, last_error | check_dns captures now before resolve; success sets both dates/complete records; failure upsert sets attempt/error/count/next, retains records/last-success. resolution_state becomes error; invalid_domain/disabled do not set unreachable. Repository update_fail exists but worker uses upsert. |
| SSL / original FQDN | SSLCache: last_checked_at, last_successful_check_at, nonnull next_check_at default now, is_reachable, has_certificate, certificate fields, fail_count, last_error | success writes certificate and both dates. update_fail sets DB attempt/error/count/next, retains certificate/last-success; worker sets is_reachable=False except no_https. no_https currently follows failure scheduling/counting, with no typed persisted category. |
| Email basic / original FQDN | EmailIntelCache: fetched_at, last_successful_check_at, nonnull next_check_at default now, is_reachable, MX/SPF/DMARC/DKIM, fail_count, last_error | success sets fetched_at and success; update_fail changes only count/error/next, retaining fetched_at, reachability and records. Therefore fetched_at is not a failed-attempt clock. |

Evidence: [models](../src/db/models.py),
[WHOIS repository](../src/db/repositories/whois_cache.py),
[DNS repository](../src/db/repositories/dns_cache.py),
[SSL repository](../src/db/repositories/ssl_cache.py),
[email repository](../src/db/repositories/email_intel_cache.py),
[check_domain](../src/tasks/check_domain.py), [check_dns](../src/tasks/check_dns.py),
[check_ssl](../src/tasks/check_ssl.py), [check_email_intel](../src/tasks/check_email_intel.py).
Original migrations already created nullable last-success fields; no migration
backfilled them. Existing names are not evidence of a complete attempt journal.

### 2.1 Creation, bootstrap, reader and queue caller matrix

| Callers | Cache/attempt effect today | Proposed freshness behavior |
|---|---|---|
| DomainService.add_for_user/add_many_for_user; WebApp add/import; bot add/track/subdomain; download | Own subscription + missing parent cache ensure + per-created-subscription intent for cold target. Warm tracked add/import reuses cache, duplicate does not create intent. | No timestamp changes for ensure/warm/duplicate/import acceptance. Preserve actual-created IDs, quota/ordered counters and T/C/I atomicity. |
| WebApp/bot Wishlist add/move | Independent Wishlist; new W stages parent intent even warm, duplicate does not. Move preserves W on failure. | Same no-timestamp rule; do not use negative Wishlist IDs as tracked IDs. No freshness work changes wishlist_dto registration semantics. |
| WHOIS scheduler_tick | Due next_check_at rows, batch500, direct check_domain jobs, 5min cron; enqueue does not write cache. | Due is eligibility, not completion/queue proof. No added writes. |
| DNS/SSL/email scheduler ticks | Bootstrap original FQDN rows with next_check_at=now, no attempt/success; due selection requires some unmuted track_* subscriber; batch500, 5min cron. | Bootstrap remains never checked. Nonnull next alone never establishes attempt or success. |
| check_domain / ADR047 consumer | Live lookup; optional receipt validated under SQL lock; stale receipt returns without cache/receipt update; accepted success/error cache+receipt transaction then best-effort fanout. | Result metadata written in exactly the accepted cache/receipt transaction. Missing/late/stale/fenced consumer cannot change freshness. Receipt success/error is not itself a timestamp source. |
| check_dns/check_ssl/check_email_intel | Redis lock; refused lock exits. Worker fetch then cache transaction; fanout/delivery separate (DNS has an existing delivery inside its writer context). | Locks/enqueue are not data. No new receipt/fencing/outbox or delivery-order redesign. Only a committed accepted result advances metadata. |
| WhoisFacade.get_or_fetch via /whois,/check/plain text and explicit bot force-refresh | Fresh cache returns without writes; live result also returns without persistence; failed live can return stale cache. | Never stamp cached/ephemeral live result as stored success. Label live response separately from persisted freshness; stale fallback keeps stored success date and stale warning. |
| Bot _send_whois_card | Existing explicit lookup command may live-fetch WHOIS and bootstrap/enqueue missing basic caches with delivery; formatter reads cached blocks. | Reuse read-only freshness formatter on already read rows; introduce no extra checks. These explicit command actions remain lookup actions, not WebApp card GET. Do not call this command helper to reload freshness. |
| Bot SSL/DNS/email report/on-demand, raw WHOIS, deep-email/subdomain buttons | Existing cache/explicit job actions; deep email reads basic intel but writes only its own deep cache. Enumeration writes its own cache. | No timestamps borrowed across reports. Existing explicit actions are preserved, not silently triggered by metadata rendering. |
| WebApp GET /domain/{id}, /portfolio, dashboard/calendar/alerts; /list and exports | Read scoped repositories; detail WHOIS parent and batch basic caches original; no lookup/enqueue. | Remain read-only; only bounded selects for metadata. No scheduler kick/ensure on GET. |
| cleanup caches; unsubscribe/user cascade | Removes unreferenced cache or own subscription/intent per existing rules. | No created/updated/deleted-at fake freshness; next read missing cache is never/unknown, not healthy. |

Sources: [domains service](../src/services/domains.py),
[transfer](../src/services/webapp_transfer.py),
[Wishlist](../src/services/webapp_wishlist.py),
[WHOIS facade](../src/services/whois_facade.py),
[bot whois](../src/bot/handlers/whois.py),
[bot download](../src/bot/handlers/download.py),
[WHOIS scheduler](../src/tasks/scheduler.py),
[DNS scheduler](../src/tasks/dns_scheduler.py),
[SSL scheduler](../src/tasks/ssl_scheduler.py),
[email scheduler](../src/tasks/email_intel_scheduler.py),
[cron registrations](../src/tasks/arq_config.py),
[intents repository](../src/db/repositories/whois_intents.py),
[publisher](../src/services/whois_intent_publisher.py),
[API](../src/bot/webapp/api.py),
[portfolio repository](../src/db/repositories/webapp_portfolio.py).

### 2.2 Success, negative, partial and cancellation matrix

| Event | Actual source behavior | Contract after approved writer changes |
|---|---|---|
| DENIC fixture, registered with no public expiry/registrar | Parser returns successful WhoisData; worker stamps success, cache lacks persisted is_registered | WHOIS lastSuccess exists, state available/due-stale; no expiry and registration unknown. Never show free because of success timestamp. |
| WHOIS not_found error / no expiry data | Error or successful sparse snapshot are different result types | Typed error keeps last-good; sparse WhoisData can succeed. Neither timestamp nor not_found error is promoted to free. |
| DNS resolved/mx_only/no_dns | Complete DNSRecords including confirmed empty sets is success | Advance success/attempt; no_dns is a valid negative snapshot, no false removed-record alerts from failed queries. |
| DNS incomplete A/AAAA/NS/MX, all resolvers fail | Client rejects snapshot; worker preserves records and success, records error attempt. Complete fallback resolver may succeed. | Mark typed partial only on returned incomplete result; successful complete fallback is ok. No per-field partial success/backfill. |
| Email missing MX/SPF/DMARC/DKIM confirmed via NoAnswer | EmailIntelResult with confirmed empty values | Advance success/attempt; absence is observed, not network failure. |
| Email partial TXT/DMARC/DKIM failure | Client returns EmailIntelError, worker retains last-good, no success advance | Typed partial result, new email attempt timestamp. Keep all confirmed records and existing notice guards; first-fetch/error/DKIM None-vs-empty guards unchanged. |
| SSL certificate including self-signed/whitespace issuer | CERT_NONE parser result is success; cache stores literal issuer | Success dates refer to that snapshot; no trust validation added, accepted whitespace issuer remains valid wire string. |
| SSL no_https/refused endpoint | SSLError(no_https); old certificate retained, no became_unreachable alert for no_https | Negative observation at lastAttemptAt, error=null. lastSuccessAt remains last certificate acquisition. State negative does not prove a trusted certificate or clear historic certificate fields. |
| SSL DNS/network/timeout/invalid certificate | SSLError; old certificate retained, failure next policy | Failed or stale state plus safe error code; distinguish from no_https, no certificate absence inferred. |
| lock skip / disabled / invalid-domain | Lock skip writes nothing; DNS disabled/invalid-domain currently writes failed attempt metadata but not reachability false | Lock skip unchanged. Disabled/invalid-domain result explicitly non-success with safe category; date describes committed task result, not claim that a network request ran. |
| unexpected exception / cancellation before result commit | No successful cache write guaranteed; existing session lifecycle applies | Propagate cancellation, no synthetic success/failure date from cleanup. No journal of interrupted starts. |
| rollback / ambiguous commit / commit then publisher/fanout failure | Confirmed rollback has no persisted result; unknown commit may or may not have result; postcommit fanout cannot undo it | Read actual DB state only; no automatic replay or changing ADR047 outcome policy. Cancellation remains cancellation after cleanup. |

Sources: [DNS client](../src/dns_monitor/client.py),
[email client](../src/email_intel/client.py), [SSL client](../src/ssl/client.py),
[partial regressions](../tests/unit/test_dns_partial_failures.py),
[WHOIS fixtures](../tests/fixtures/whois/example_de.txt),
[session lifecycle](../src/db/session.py), [ADR047 design](outbox-design.md).
Existing check_dns reads WHOIS-NS by original domain; for a subdomain it may
lack parent NS enrichment. This design does not redesign DNS mismatch/fanout;
its WHOIS freshness read uses the already-correct registrable parent mapping.

## 3. Typed read contract

Add `freshness` to tracked detail and tracked portfolio items only. It is an
independent DTO; nullable legacy `ssl`/`dns`/`email` payloads do not suppress it.
Existing health, UTC expiry/day filters, costs, flags and lastCheck wire fields
are unchanged; UI stops presenting legacy lastCheck/"недавно" as a proof of
freshness. Wishlist DTO/negative IDs and legacy wish echo exception remain
independent and unchanged in0113.

```typescript
type Timestamp = string; // ISO8601 UTC, explicit Z or +00:00; nullable below
interface FreshnessV1 {
  version: 1;
  asOf: Timestamp; // required server evaluation instant, never an observation
  displayTimezone: string; // server-validated IANA zone, otherwise UTC
  whois: Observation;
  dns: Observation;
  ssl: Observation;
  email: Observation;
}
interface Observation {
  target: string; // normalized punycode, WHOIS parent or original FQDN
  scope: 'registrable' | 'original';
  lastSuccessAt: Timestamp | null;
  lastAttemptAt: Timestamp | null;
  nextCheckAt: Timestamp | null;
  state: 'never' | 'available' | 'stale' | 'failed' | 'partial' | 'negative' | 'unknown';
  schedule: 'scheduled' | 'due' | 'not_scheduled' | 'disabled' | 'unknown';
  work: 'pending' | 'unknown';
  error: { code: 'timeout' | 'rate_limited' | 'unavailable' | 'invalid_response' |
    'partial' | 'disabled' | 'invalid_domain' | 'not_found' | 'unknown_error' } | null;
}
```

Server Pydantic DTO uses aliases and Literal/enum fields, aware UTC dates and
strict target/scope validation; Python ORM reads use exact model attributes,
not getattr defaults. No public raw error/message or invented observation date.
The required asOf is evaluation metadata, not success/attempt/next or a DB field.
Frontend reads from unknown: finite enum/version, all required fields, target/
scope and ISO/date validity, no coercion of zero/missing/wrong types. A missing
freshness block is accepted only as old-backend compatibility and rendered
"Freshness unavailable"; a present malformed block fails the existing owned
error/retry state, not fake empty/fresh. Export/reuse the tracked item reader for
fetchDomain and validate the new detail block before state updates; do not start
a general detail/API cleanup. Preserve legacy Wishlist item validation and query
state/paging/late guards. Producer HTTP fixtures cover both DTO variants.

### 3.1 Timestamp and state algorithm

- lastSuccessAt is exactly existing WHOIS last_successful_fetch_at, or other
  subsystem last_successful_check_at. Never copy from attempt, next, now, queue,
  receipt, added_at or file import. It denotes accepted persisted snapshot;
  SSL label explicitly says certificate snapshot (no_https distinction above).
- lastAttemptAt maps WHOIS fetched_at / DNS+SSL last_checked_at / new email
  last_attempt_at when v1 result exists. Future writers use one aware completion
  instant after result acquisition, persisted only with result transaction;
  DNS's current pre-resolve clock is normalized for metadata, not new TTL policy.
- Legacy WHOIS/DNS/SSL existing attempt timestamps are retained as recorded,
  with state unknown where outcome is ambiguous; no ordering/duration claim.
  Legacy email with no new attempt column may expose fetched_at as lastAttemptAt
  only when fetched_at equals last-success and no error/count indicates a later
  failure. Otherwise lastAttemptAt=null; old failed time is unrecoverable.
- nextCheckAt is stored cache next_check_at, never recomputed on GET. Nonnull
  bootstrap due is allowed with never checked. A past date means due, not running.
- Cache absent or placeholder with no attempt/success/error: never; optional
  pending work is separate. Clean legacy may be available/stale only when known success equals recorded
  attempt and no last_error/fail_count; this is read-only, never code backfill.
  Other nonempty legacy metadata without result code: unknown (safe error unknown_error if error/count present), retain known
  dates. Never infer no_https by inspecting legacy message text.
- v1 ok: available, or stale if stored next <= server read time. Failure code:
  stale if lastSuccess exists, otherwise failed. Partial: partial with last-good
  shown separately if it exists. SSL no_https: negative, with old certificate
  clearly historic. State is observation freshness, never health/registration.
- schedule is independent: DNS global disabled or own track_* off/is_muted gives
  disabled; shared cache may still update for other subscribers. Retain its raw
  nextCheckAt but label "Your monitoring is off; shared cache may update".
  WHOIS scheduling is shared and not disabled merely by notification mute;
  existing scheduler reads due cache irrespective of notice toggles.
  Eligible nonnull next future=scheduled, past/equal=due; existing WHOIS cache
  null next=not_scheduled (no invented reason); absent cache=unknown.
- work pending only from a nonterminal **own tracked_id** durable WHOIS intent,
  via existing unique-index bounded repository lookup. No foreign work/IDs or
  transport errors disclosed. Other subsystems and direct WHOIS scheduler jobs
  give unknown; no Redis lock/None enqueue guess. Terminal intent is not proof
  of present success and returns work unknown. Intent fields/receipt times never
  overwrite observation dates. This field is not a new job dashboard.

### 3.2 Concrete examples (synthetic instants UTC)

| Stored fact | Output / UI meaning |
|---|---|
| No cache, cold tracked intent ready | whois state never, three dates null, work pending; "Saved; check pending", not "updated now". DNS/SSL/email never/work unknown. |
| DNS bootstrap next=09:00, read10:00, no attempt | never + due + next09:00, success/attempt null. "Not checked; eligible since09:00", not "checked09:00". |
| WHOIS DENIC success08:00, next tomorrow, no expiry | available, success=attempt08:00, error null; "Expiry not published / registration unknown", not free. |
| WHOIS success08:00 then timeout10:00 | stale, success08:00/attempt10:00, safe timeout, next retry from DB. |
| DNS partial10:00 after good08:00 | partial, success08:00/attempt10:00, old records marked last-good; no empty replacement. |
| Email old success08:00, legacy failure with no attempt time | unknown, success08:00/attempt null, error unknown_error; "Latest attempt time not recorded". |
| Email v1 confirmed no MX/SPF/DMARC | available, success=attempt10:00, no error; missing policies are observations, not refresh failure. |
| SSL no_https10:00, old cert08:00 | negative, lastSuccess08:00/attempt10:00, no error; "HTTPS not observed at10:00; certificate data from08:00". Never unreachable alert/healthy badge. |
| WHOIS next null after expired scheduling window | last dates retained, schedule not_scheduled; no fabricated next date or claim monitoring disabled by user. |
| Cancellation/rollback before commit | Last retained DTO unchanged; no "checking now" or successful refresh inferred. |

## 4. Read/query/UX/bot decisions

[WebApp API](../src/bot/webapp/api.py) already scopes tracked detail by uid+valid
positive id. WHOIS reads ud.registrable_domain; basic caches use ud.domain.
[Portfolio service](../src/services/webapp_portfolio.py) shapes joined parent
WHOIS and batch original caches. Reuse those rows; no per-item get/refresh.
One additional batch intent query for current page tracked IDs (<=200), or one
unique tracked_id lookup for detail; repository-only SQL. Existing cache queries
and count/order/LIMIT/OFFSET stay; no global subscribers scan or Redis RPC.
No new index: PK cache lookups and unique tracked_id already cover this access.

UI: overview compact four rows plus full per-subsystem freshness in matching
card tab; a missing certificate/expiry must not hide its freshness row. Last-good
snapshot remains visible with localized stale/partial caption. No unknown=green.
Replace misleading "Данные получены: lastCheck" with the relevant DTO block.
Cache reload action reads GET only, label "Перечитать сохранённые данные" /
"Reload saved data". Disable while pending; success indication only after the
latest successful HTTP+runtime validation, text "Сохранённые данные загружены" /
"Saved data loaded", never "проверено сейчас". HTTP/validation error retains
prior data + owned RU/EN error/manual retry;401/404/429/503 and Retry-After
preserved. No auto resubmit, force-check API or extra network check on open.
Keep active/generation guards, abort/late/unmount/card-back/query/page/scroll,
inputs/File/pending and SDK subscription cleanup regressions.

Bot adds a shared typed freshness formatter called with already loaded rows and
user timezone/language, separate from payload formatters. One compact line per
basic subsystem with last-good/last-attempt/next/result; render all four, including
never/unknown. Pass original identity for DNS/SSL/email and registrable parent
for WHOIS; IDN display is escaped via existing helpers. Existing explicit
/whois,/check/force-refresh/report action semantics stay, but cache-hit/ephemeral
live response is labeled separately and never claimed persisted. On-demand
queued delivery has its existing pending label, not a success date. A None
payload block is not evidence that work was queued: replace blanket None=>pending
fallback with freshness state; transient pending only accompanies an existing
action that actually requested work, never successful data.

WhoisFacade currently exposes is_stale but does not distinguish fresh cache
from successful live data via FacadeResult alone. Add a narrow optional typed
result_origin (cache/live/stale_cache; default None for legacy callers), filled
in its existing return branches. No extra lookup/persistence; None renders
source unavailable. Live data is current-command/unsaved without an invented
persisted timestamp; cache/stale uses stored freshness. Update internal
constructors/fixtures with spec/autospec and grep callers. This provenance
adapter is part of the requested package, not a facade redesign.

Existing format_whois_response/format_ssl_block/format_dns_block/format_email_block and
full-text consumer must not label failure-time fetched_at as "data acquired".
No new bot buttons or network actions. Deep email/subdomain report dates retain
their separate labels; none of their timestamps populates basic freshness.

### 4.1 Localization, timezone, privacy

API timestamps are ISO UTC/null; displayTimezone comes from saved User.timezone,
validated by zoneinfo, invalid/empty legacy value=>UTC. Saved User.language wins
over device; RU/EN keys are explicit, not dynamic raw exceptions. New helper
wraps timezone validation safely without weakening settings validation.
Client Intl.DateTimeFormat uses supplied zone and locale (ru-RU/en-GB), includes
zone/UTC offset with absolute date/time; unsupported zone falls back to visibly
labeled UTC. Bot uses zoneinfo equivalent; naive/invalid source datetime is
unavailable/unknown (diagnostic category only), not interpreted as local time.
DST examples: Europe/Berlin 2026-10-25T00:30Z and01:30Z both02:30 but +02/+01;
2026-03-29T01:30Z is03:30+02. Test midnight/date rollover, null, future/due equality.
Expiry days/global health filters remain UTC calendar-day logic, unaffected.

Labels (RU / EN): "Успешные данные" / "Last successful data";
"Последняя завершённая попытка" / "Last completed attempt";
"Следующая по расписанию" / "Next scheduled";
"Ещё не проверено" / "Not checked yet";
"Время не записано" / "Time not recorded";
"Показаны последние успешные данные" / "Showing last successful data";
"Неполная проверка" / "Incomplete check";
"HTTPS не обнаружен" / "HTTPS not observed";
"Обновление не удалось" / "Refresh failed". SSL success label explicitly
"Сертификат получен" / "Certificate acquired"; no_https is not that success.
Pending work: "Проверка ожидается; время завершения не гарантировано" /
"Check pending; completion time is not guaranteed".

Only closed error categories escape to DTO/logs/locales. Map timeout classes to
timeout, provider rate_limit to rate_limited, parse/parser/certificate failures
to invalid_response, transport failures to unavailable, partial to partial,
DNS disabled/invalid_domain explicitly, NXDOMAIN/not_found to not_found with
subsystem wording (never free-domain assertion); unmapped legacy text=>unknown_error.
No raw last_error/WHOIS contacts/notes/SQL/provider payload/IP/tokens/job UUIDs in
freshness output, logs, metrics or labels. Auth/ownership/IDs/admission/active
Limits/HMAC/TTL/CORS are unchanged. Existing raw report flows are not copied
into freshness and are not redesigned by this proposal.

## 5. Concrete schema and writer proposal

One future Alembic revision from the **then-current actual single head** (inspected
latest source revision is20261210_whois_intents); inspect again before coding.
Five columns, all nullable, no server/client timestamp defaults and no backfill:

| Table | New column | Constraint / meaning |
|---|---|---|
| whois_cache | last_result_code text null | CHECK null or ok/timeout/not_found/rate_limited/parse_error/network_error/unavailable/unsupported_tld |
| dns_cache | last_result_code text null | CHECK null or ok/partial/invalid_domain/nxdomain/no_records/timeout/servfail/resolver_unreachable/disabled/internal_error |
| ssl_cache | last_result_code text null | CHECK null or ok/connection_refused/connection_timeout/tls_handshake_failed/no_https/invalid_certificate/internal_error |
| email_intel_cache | last_result_code text null | CHECK null or ok/partial/nxdomain/dns_unreachable/timeout/dns_error/parser_error/internal_error |
| email_intel_cache | last_attempt_at timestamptz null | Latest committed task result time; no migration from fetched_at |

Use named table-specific CHECK constraints and SQLAlchemy Literal/enum mapping.
A nonnull code requires its attempt timestamp; ok additionally requires existing
last-success nonnull. Email code/last_attempt_at are both null or both nonnull.
No chronological CHECK across clocks is introduced; legacy code-null rows remain
valid. These constraints detect incomplete new writer updates atomically;
no PostgreSQL enum type or new FK/index, because no new relation/query order.
Existing nullable success fields and next_check constraints remain. Keep
last_error as internal diagnostic text for compatibility; public typed category
is new last_result_code, never regex/substring parsing of last_error. The table
above is a design specification, not executed or generated DDL.

Writer touch list for phase2, subject to approval:

1. check_domain success/error and WhoisCacheRepository.update_fail: write
   last_result_code with the existing snapshot/attempt fields, inside the same
   accepted receipt transaction. Error code is existing WhoisError.error_type;
   no extending WHOIS type vocabulary. Cache ensure/bulk_ensure does not set it.
2. check_dns: successful complete result writes ok; failure writes typed source
   code/partial and existing attempt field, preserves good records/success.
   Add default-false typed `incomplete` provenance to DNSError for rejected
   incomplete snapshot in client; do not parse its message or accept partial
   empty records. Complete resolver fallback success remains ok. Preserve
   last_changed_at, mismatch/diff/notice guards and scheduling formula.
3. check_ssl + SSLCacheRepository failure path: write exact SSLError category
   with existing attempt timestamp, preserve success/snapshot. no_https stays
   non-alert/error-branch scheduling as today, classified negative by reader;
   no reachability/has_certificate clearing or synthetic last-success update.
4. check_email_intel + EmailIntelCacheRepository failure: write last_attempt_at
   on success and failure, plus code; retain fetched_at as existing successful
   snapshot clock to avoid changing other freshness consumers. Default-false
   typed incomplete provenance in EmailIntelError for rejected policy/DKIM
   partial branch; MX total failures retain their source error code. Do not
   alter DNS classification, parse semantics, notice streaks or DKIM equivalence.
5. Missing-cache SSL/email failure currently UPDATEs zero rows if no bootstrap;
   repository-owned failure upsert must persist first failure/attempt/code
   without manufacturing good fields. Preserve existing rows/records, fail
   counters and normal retry computation; test both missing/existing paths.
6. All task result metadata writes use one aware completion instant, no date
   on enqueue/cache hit/lock skip/unexpected exception/cancellation before
   result. Commit remains existing context boundary; no pre-network journal,
   common session refactor or cancellation-to-ordinary-error conversion.

This scope explicitly requests the five columns and narrow writer/type adapters
from the architect; it does not silently authorize them. No source/schema/tests
were changed in phase1. A distinct history table or reworking partial delivery,
scheduler/refresher/queue guarantees would require another decision.

### 5.1 Rollout, old data and rollback

- Phase2 first dev/CI temporary PostgreSQL migration upgrade/round-trip and
  committed new-session result tests. No production migration/deploy now.
- Expand schema first; nullable fields mean old rows are honestly unknown.
  No UPDATE-from-attempt, created_at, expiry, now, receipts or scheduler time.
  Old values remain, new metadata only arrives from actual accepted results.
- Cut over all four writer workers together after draining old in-flight tasks;
  do not run old writers alongside readers trusting nonnull new result codes:
  an old writer could otherwise leave a stale code after a new observation.
  Existing queued job names/arguments remain compatible with new workers.
- Then updated API/frontend/bot read contract; old frontend ignores additive
  field, new frontend accepts absent whole field only for old-backend rollout,
  never malformed present field. Nullable code rows use legacy-safe behavior.
- Rollback new readers and writers as a unit (stop/drain new workers first),
  keep additive columns unused. Never leave freshness-aware readers with old
  writers that cannot maintain outcome metadata. Do not drop columns as part
  of routine binary rollback. Before re-enable: drain/stop old writers, invalidate
  all four last_result_code fields to null and email last_attempt_at to null in
  a controlled metadata-only transaction, then start the new writers/readers.
  Preserve every existing success/attempt/next/snapshot field; this discards
  unverifiable v1 metadata, never reconstructs dates. Email pair constraint is
  maintained. Failed invalidation means do not re-enable freshness-aware readers.
  Dev/CI tests cover old-writer mutation between rollback and this re-enable;
  production execution requires separately authorized release/backup procedure.
  Dev downgrade drops five metadata columns/checks after readers/writers stop;
  no source snapshots/intent data removed. It loses freshness metadata, not
  actual domain data. Production release/recovery governed by0114/0127/0129
  and a separately authorized fresh verified pg_dump.

## 6. Phase2 behavior-driven verification matrix

| Layer | Required meaningful cases and assertions |
|---|---|
| Pure mapper / actual ORM | Missing/placeholder/legacy valid and contradictory rows; all source codes; no raw messages; parent WHOIS vs original for IDN/subdomain; success not free; no_cert vs no_https vs unreachable; stale/partial never green; no fake timestamps; finite timestamp/enum validation. |
| Writer + real PG/new AsyncSession | Four success→failure→recovery sequences, records/success retained across failure, code/attempt atomic; email new attempt vs old fetched; DNS/email partial retained records/no false notices; first missing SSL/email failure persisted; confirmed empty result; expired next=null; bootstrap no attempt; concurrent stale receipt/cache transaction rejected; rollback and cancellation don't invent committed result. |
| Migration dev/CI | Actual fresh Alembic head/single head; upgrade existing snapshots, all new fields null, no backfill/default-now; CHECK rejects invalid code; downgrade/re-upgrade retains original snapshots; PG only, not sqlite. |
| Signed HTTP factories | Standalone and mounted auth+admission; own detail/portfolio targets/dates/null/states; foreign/missing/invalid/negative Wishlist IDs retain401/404; denied429/503 before business; opening/retry GET emits no lookup/enqueue/cache ensure. Settings active Limits regressions remain. |
| Bounded repository queries | Detail at most1 own-intent indexed lookup; list one batch intent query on page IDs, existing batch caches reused; compare1/50/200 items without per-row lookups, no global subscription or work scans; query/filter/sort/group/count/offset and health parity unchanged. |
| Producer/consumer | Actual ORM→public HTTP→shared fixture→real fetch unknown-reader; absent block legacy compatibility, malformed present/version/enum/timestamp/target rejected before state; wish legacy missing echo/negative-ID/DENIC and whitespace SSL issuer fixtures retained. |
| UI actual App / RUEN | Four tab/overview rows even payload null, last-good warning after refresh failure, latest valid cache reload toast only after success, pending/disabled/due/never/unknown/partial/no_https examples; error/manual retry with Retry-After, no auto replay; saved locale/TZ; late response/unmount/404/domain-card-back/page/query/scroll preserved. |
| Bot actual t() | Real RUEN formatter placeholders/escaping/timezones, parent banner/original IDs, unknown/never/partial/no_https/error classes, queue acceptance not success, cached vs ephemeral live distinction; no extra lookups from formatter, no changing explicit command behavior. |
| Time | Berlin repeated/missing DST hour with offset, UTC midnight/local date rollover, invalid timezone=>UTC, null/naive source time, past/equal/future next; expiry days remain UTC. |
| Full regressions | Existing2140backend/392frontend, ADR047 receipt/epoch/pacing/cancellation/ops health/import SQL, auth/ID/rate/active Limits/SDK disposers/DENIC/CSV/51-52callbacks; frozen locks/override143/cap147/VDS/forks policy/lint0/icons unchanged. |

Phase1 checks only existing offline tests, hooks/links/diff/handoff and full
unchanged baseline CI. No new runnable tests or migration in this proposal.

## 7. Exact decisions requested at gate

Approve or amend this single recommended package before phase2:

1. Five nullable metadata columns, reuse all success fields, no backfill/new
   tables/indexes; typed code rather than parsing raw error text.
2. Last retained completed-result timestamps; no cancelled-start journal;
   SSL no_https negative-attempt/old-certificate distinction, complete DNS/email
   absence success, partial failure preservation and DENIC unknown.
3. Narrow four-writer/code/incomplete-provenance/first-failure persistence touch
   list and FacadeResult origin adapter, without scheduler/alert/ADR047 redesign.
4. Tracked-only additive typed DTO, independent own-intent pending hint,
   repository bounded reads; legacy Wishlist/health/filter contracts unchanged.
5. Read-only card/cache reload and truthful owned RUEN UX, saved TZ/DST policy;
   explicit existing bot lookup/report commands remain actions, formatter adds
   no extra work. No new live-refresh endpoint.
6. Nullable legacy compatibility + coordinated writer/read rollout/rollback,
   dev/CI-only migration tests in phase2, and the concrete test matrix above.

Until explicit written approval in Issue/task: claimed/draft/proposed, no
product/schema changes, no submit/in_review/done and no next task.

## Phase2 binding refinements

Code-null clean legacy available/stale requires success==recorded attempt and
no diagnostic failure evidence. Ambiguous nonempty rows are unknown, empty
observations never; unknown_error only with diagnostic failure evidence. Invalid
or contradictory v1 times are unknown, never healthy. Known valid dates remain;
no chronological CHECK across clocks. Clock metadata does not change scheduler
or last_changed calculations. All shaping callers including dashboard/top5 use
at most one added indexed own-intent read per page/detail. Source implementation
is authorized by the gate; implementation acceptance is recorded in the status above.


## Implementation review addendum — R113-01/02/03 (2026-12-11)

[Architect review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291360426)
authorizes this narrow refinement of unreleased version1; no new ADR/schema gate.

FreshnessV1.asOf is required aware ISO UTC, the exact instant used by the mapper
for all four states (serialized UTC). All client temporal coherence compares
observations to asOf, never phone Date.now; asOf itself is not compared with the
phone clock. Missing/null/malformed asOf is invalid present DTO. Legacy whole-block
absence remains compatible. Available/stale coherent dates after asOf are invalid;
server future/contradictory observations remain unknown with recorded dates retained.
No database column or new observation is inferred from this evaluation instant.

The bot composes whole existing HTML formatter blocks using parsed character
length, not raw HTML length. Fitting cards stay one message even if escaped raw
HTML exceeds4096; larger cards split between semantic blocks, with existing
buttons/full-details access on the final message. A single oversized atomic block
uses an explicitly labeled complete HTML document with those buttons, rather than
cutting tags/entities or dropping payload/freshness. Send errors propagate through
the existing bot error path: no automatic replay, subsequent chunks or false
success acknowledgement. This is bounded formatting, not delivery architecture.

Bot formatters receive the actual dispatcher Settings.dns_enabled through typed
card entry paths, including callback refresh and awaiting-argument /check. Global
off, own track off or mute disable DNS scheduling display, matching WebApp; WHOIS
is unaffected. No added checks/jobs/network probes or scheduling policy changes.
Five approved nullable columns/one additive revision and all other gate rules stand.
