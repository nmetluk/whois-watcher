# TASK-0138 — принята реализация ADR047, назначена TASK-0140

Дата: 2026-12-10. Роль: архитектор. PR #96 / Issue #95.
Принят конечный head `74ffd2998f818f0223a0e7f619aaa851b8c9098c`,
validated code head `ae830f142133220bd5037830252429017aa9ab99`.
[Review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284939237),
merge `e95601305286d4224b2a1975802094184da7d5fc`, подтверждённый GitHub.
Merge выполнен с match-head текущего SHA. CLI done подтвердил реальный merge;
INDEX/STATE/ACTIVE/audit/план обновлены. F04 закрыт в коде main.

Повторно проверен diff исправлений к ранее рассмотренному4677f83. P2-1 закрыт:
versioned transient user/original hints, current scoped ownership/parent перед
send, real RU/EN original banner + parent WHOIS formatter, legacy compatibility.
Actual registration→flush tests покрывают IDN/multiple/unsubscribe/foreign/
parent/legacy/hint failures. Notification guarantee/таблицы не расширялись.

P2-2 закрыт: repository snapshot по existing index work sets, active count/age/
states/attempts/errors и явно retained completion; confirmed CAS+commit отдельно
от claims/superseded/errors; aggregate health/streak/cooldown/recovery, periodic
snapshot, shared disposable Redis telemetry/fallback и существующий hourly report.
Production structlog JSON renderer test сохраняет aggregates без private payload.
Telemetry loss может сбросить ops streak, но не durable intent/recovery.

Core ADR047/модели/миграция/SQL receipt/cache atomicity/epoch-token fencing/
download eligibility/commit_unknown/source cancellation/admission после прошлого
review сохранены. Runtime/Node locks/override/auth/rate/VDS/assets не менялись.
No historical backfill/coalescing/Telegram durability/global lookup SLA.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48602790935)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48602790974)
подтверждены API/логами: 2095 backend passed (329.23s), 345 frontend passed,
PostgreSQL/Redis/migration/lint/types/build success. Независимо локально74
followup/production-logging/mutation/core tests прошли; validate141/diff чистые.
Реальный local PG/Redis run повторно не выполнялся, integration gates проверены
в CI. Предыдущее code review независимо прогоняло все345 frontend/build,
frontend fix diff отсутствует. Это review/тесты, не новый комплексный аудит.

Следующее единственное назначение — TASK-0140 / Issue #97: clean свежий main/
hooks/claim, отдельная ветка/PR, typed bounded batch SQL import с сохранением
всех ADR047/summary/order/quota/ownership/PSL/CSV/rate/auth guards. Новая schema/
migration и production не назначены. Требуется свежий SQL baseline после138,
query-count tests/реальные PG commits/concurrency/rollback/HTTP/ARQ evidence,
без нагрузочных/внешних проверок. Полная спецификация — в task/ACTIVE.

F06/F07 остаются open; далее141→144 после отдельной приёмки140, conditional0143
и план19рекомендаций/общий0129 сохранены. Production/deploy/production migration
не выполнялись и не поручены; отдельное поручение и свежий проверенный pg_dump
перед production остаются обязательны. Новая migration существует только в main
и dev/CI evidence, её наличие не означает исполнение на production.
