# TASK-0138 — исправления двух P2 после code review4677f83

2026-12-10, Codex. Та же ветка `task/0138-webapp-queue-commit-boundary`,
[PR96](https://github.com/nmetluk/whois-watcher/pull/96),
[Issue95/review assignment](https://github.com/nmetluk/whois-watcher/issues/95#issuecomment-7593093830),
[review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284049717).

Main `88370042ca0fd16a881b98a7041e5766ef2fcb4d` интегрирован обычным merge
`3455ca7`; прочитаны актуальные AGENTS/CLAUDE, handoff/ACTIVE/STATE/task и
architect-review session. CLI in_review→claimed, без нового claim/ветки/PR.
Согласованный schema/protocol gate не переоткрывался. Предыдущие и чужие
checkout сохранены; F04 open до приёмки реализации.

## P2-1 — original FQDN/current ownership followup

Общий helper регистрирует versioned `v1:user_id:original` Redis set member под
canonical parent key. Несколько originals одного user/parent больше не
схлопываются. Duplicate одной пары безвреден. TTL600s и transient best-effort
поведение сохранены; hint exception после commit не превращает saved pending
в failed write.

Flusher читает новые и legacy user-id-only members, удаляет только прочитанный
snapshot members, сохраняет поздние другие SADDs. Legacy integer определяет
только domain ключа, без угадывания потерянных originals; direct original-key
legacy flush также поддерживается. Перед каждым send проверяется текущая
scoped UserDomain (user/original/parent); удалённые/foreign записи пропускаются.
Для поддомена — настоящий RU/EN subdomain banner с original FQDN и отдельно
настоящий formatter WHOIS родителя. Parent/IDN/registry-specific WHOIS semantics
не переписываются. Notification table/outbox/новых guarantees нет.

[Regression tests](../../tests/unit/test_pending_followups.py) используют реальные
cmd_add/_track→registration→flusher→t()/formatter и strict spec/autospec границы:
RU/EN, два originals, IDN, duplicate, unsubscribe/foreign, parent/legacy formats,
invalid hint и storage failure после commit. Сетевых Telegram/WHOIS calls нет.

## P2-2 — backlog/progress/aggregated ops diagnostics

Без новых SQL tables/columns/indexes/migrations: repository snapshot по уже
согласованным индексам. Ordinary active/published work — partial due index;
unconfirmed download tail — materialized active batch set + indexed per-batch
range, без сканирования terminal history. Bounded group rows: active count,
oldest age, states, attempts/max attempts/error classes; retained completed/
latest SQL receipt явно не all-time counters.

Typed TickProgress отделяет attempted claims от confirmed live publication +
SQL publish CAS/commit. CAS0 — superseded; missing/terminal/invalid/unknown —
error classes. Last successful publish tick — confirmed>0 без tick errors;
idle/claims/частично failed tick не выдаются за clean success.

Error streak считает failed observations (включая агрегированный batch), не
число claims. Empty backoff ticks не сбрасывают streak. После10 ошибок один
aggregated degraded warning, повтор не чаще300s; recovery сбрасывает streak и
даёт info. Periodic info/snapshot60s, также snapshot при progress/errors,
не более одного на tick. Дополнительная backlog warning требует одновременно
count>=1000 и age>=3600s, не задаёт новый global lookup SLA. Positive Limits/env
задают пороги/интервалы.

Disposable shared Redis `ops:whois_intents`, TTL24h, WATCH/one transaction без
retry loop; process-local fallback при Redis outage. В существующий hourly ops
report добавлены только validated aggregate scalars/error classes и sample/
last-success timestamps. Новых monitoring subsystem/health endpoints/history
нет; telemetry не участвует в intent recovery/SQL receipt. После утраты Redis
telemetry streak может начаться заново; это не утрата durable intent. Domain,
UUID, note, секреты и exception payload не попадают в diagnostics. Per-RPC
warning полностью удалён, не заменён новым per-row alert. Health использует
structlog: существующий stdlib bridge не переносит extra fields в JSON.
Отдельный fresh-process production-renderer regression подтверждает наличие
агрегатов в настоящем JSON и отсутствие private exception/domain payload.

[Реальные PG/Redis tests](../../tests/integration/test_whois_intent_diagnostics.py):
active tail/count/age/states/error/attempts/completion и EXPLAIN existing index
paths; shared repeated publication/reconcile errors, actual cron/Job+Redis loss,
normal progress, clean recovery/streak reset, many failed rows→one signal,
backoff/cooldown/periodic info, Redis-down fallback и explicit malformed ops data.
[Design уточнён](../outbox-design.md) фактическими semantics без новой схемы.

## Verification

Только собственные временные PostgreSQL16/Redis7 на random loopback ports,
существующая additive dev migration; synthetic/offline data. Production,
production migration, внешние WHOIS/Telegram/network/load probes не выполнялись.

- Python3.11 frozen review+protocol+transport/FSM/ARQ: **107 passed**.
- Fresh-process first signed strict-warnings gates на3.11/3.12: по **2 passed**.
- Целевой промежуточный набор на3.12: **102 passed**; затем добавлен cooldown case.
- Ruff/Black/mypy strict: **189 source files**, все прошли.
- Полный Python3.12 frozen backend: **2094 passed** (129.31s), real PG/Redis,
  migration round-trip и все принятые guards. Финальный точный code SHA CI — ниже.
- Production renderer + real Redis diagnostics: **17 passed** на3.12 и3.11.
- Handoff validate141, changed-file hooks и diff whitespace прошли;
  protected schema/locks/workflows/assets diff относительно4677f83 пуст.

Runtime/Node locks, explicit override/TASK0143, models/DDL/migration (относительно
reviewed head4677f83), workflows/VDS/assets/auth/HMAC/TTL/CORS/API rate policy
сохранены. Core CAS/lease/receipt/download/commit cancellation tests сохранены.
Архитектурных вопросов, требующих расширить согласованную схему, не возникло.
До code CI задача claimed; после зелёного CI — повторный submit, отдельный status
commit/full final-SHA CI и повторное review. Self-merge/done/deploy/следующие
задачи не выполняются.

## Повторная сдача после полного code CI

Финальный code head **`ae830f142133220bd5037830252429017aa9ab99`**:
[полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48600794621)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48600794668) —
success. **2095 backend / 345 frontend passed**, PG/Redis/migration round-trip,
lint/types/build зелёные. Local2094 выше предшествовал отдельному новому
production-renderer case; этот case включён в полный code CI2095. Renderer+
real Redis diagnostics также отдельно прошли по17 на3.11/3.12.

PR96 после этих checks переведён в ready. Повторный CLI submit проверил
published session/PR/CI и записал in_review, `validated_head_sha=ae830f1...`.
Далее отдельный status/evidence commit и full exact-head CI нового SHA;
submit ради SHA статуса не повторяется. Финальные SHA/checks закрепляются
в Issue95/PR после проверки и передаются архитектору. Собственные temporary
PG/Redis остановлены, файлы и чужие/предыдущие checkout сохранены. F04 open;
merge/done/production/deploy не выполнялись.
