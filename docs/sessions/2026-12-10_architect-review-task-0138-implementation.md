# TASK-0138 — code review, два P2 до merge

Дата: 2026-12-10. Роль: архитектор. PR #96 / Issue #95.
Проверен конечный head `4677f83b84110b21b611823e4a2355745be5fc05`,
code validated_head_sha=d27fffeaa7473667925a51ecd00b8f3c32941244.
[Review/inline findings](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284049717).
PR open/non-draft, task in_review; merge/done не выполнялись. Schema/ADR047
приняты как design ранее; ниже review готового кода, не повторный schema gate.

Проверены writer actual-created/user lock/duplicate-before-quota/caller DI,
additive models/migration/FK/CHECK/index/retention/downgrade guard, publisher/
reconcile/epoch/token CAS/leases, download initial slots/cursor/anchor/holes,
consumer receipt/cache atomic hooks/parent compare-delete, mutation commit/
cancellation control flow, bot errors и frontend typed pending/commit_unknown.
Frozen ARQ/aiogram dispatch source сверены; locks/workflows/assets не менялись.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48591069523)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48591069679)
подтверждены API/логами: 2048 backend passed (272.47s), 345 frontend passed,
PostgreSQL/Redis/migration/lint/types/build success. Локально независимо 116
целевых backend tests и все345 frontend tests/build прошли. Реальные PG/Redis
integration gates локально повторно не запускались; их execution подтверждён
финальным CI, не подменён unit mocks. Checkout после проверки возвращён на main.

## P2-1: pending followup потерял original identity

Изменённые cmd_add/_register_pending_followup используют parent key и только
user_id member. Flusher читает int user IDs и форматирует parent WhoisData
без original subscription/ownership lookup. Design8 требует original display/
ownership при canonical parent WHOIS. Несколько originals одного user/parent
дедуплицируются в одного члена Redis set, а сообщение называет parent.

Воспроизведение — ordinary bounded offline source check, не production:

1. Настоящие cmd_add и _flush_pending_followups/реальный formatter; внутренние
   зависимости spec/autospec, AsyncMock только для awaitable boundary. Service
   add_for_user отдаёт два synthetic added_pending для sub.example.com и
   other.example.com. User/Message/Redis/Bot/AsyncSession/repository specs явные.
2. Redis SADD/SMEMBERS/DELETE реализованы локальным set store; queue/DB не
   подключаются. Затем flusher вызывается с parent WhoisData(example.com).
3. Результат: pending_add_replies=2; registry={pending_add_followup:example.com:
   {1}}; followup_count=1; оба original_domain_in_followup=false; первая строка
   «🌐 <b>example.com</b>». Сетевых/реальных Telegram операций не было.

Исправить transient registry identity/legacy compatibility и актуальную own
subscription перед send, original display для каждого FQDN. Нужны actual
registration→flush regressions RU/EN, IDN, multiple same parent, unsubscribe/
foreign/parent/legacy, best-effort hint failure после commit. Новых durable
notification guarantees/схемы для этого не нужно.

## P2-2: согласованная backlog/ops диагностика отсутствует

Static inspection: design5 Metrics/ops health остаются спецификацией. В новом
repository нет snapshot active count/oldest age/error groups; publisher не
отчитывается о progress/last successful tick. Его единственный warning идёт
на каждое RPC exception, а missing/terminal/invalid observation только retry/
retire state. Operational view/агрегированный health path отсутствуют во всём
новом code path. Attempts/returned total отражают claims, не успешные publish.

Нужен минимальный repository-owned indexed snapshot + bounded aggregated
reporting согласно design: backlog age/count, error/progress, повторные
publication/reconcile failures и recovery/error streak reset. Без per-row spam/
секретов/domain payload/нового monitoring subsystem/production probes. При
необходимости существенного schema deviation сначала вопрос в Issue.

Исправления назначены в той же task/branch/PR, обычный merge main и CLI
in_review→claimed; затем regressions/session/full code CI/submit/status SHA
CI и повторное review. F04 open; production/deploy/миграции production/следующие
задачи не выполнялись. Остальные принятые guards/очередь/locks/override/VDS
сохранены. Локальная proof не называется real PostgreSQL/Redis/Telegram test.
