# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Продолжается **[TASK-0138 — DB↔queue boundary](tasks/TASK-0138-webapp-queue-commit-boundary.md)**,
[Issue #95](https://github.com/nmetluk/whois-watcher/issues/95), **фаза 2:
реализация согласованного дизайна** в существующих claim/ветке
`task/0138-webapp-queue-commit-boundary`/[PR #96](https://github.com/nmetluk/whois-watcher/pull/96).
Новый claim/ветку/PR не создавать. Интегрировать свежий main обычным merge;
предыдущие и чужие checkout сохранить.

[Повторный gate review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282855725)
согласовал конкретный ADR047/design head
`8b13e381ce12b621b8f6a2efc9067ddfa45b80b8`: две additive таблицы intent/download
header, serial initial batch slots/_defer_until/epoch fencing, atomic cache+
SQL receipt и исходный CancelledError после cleanup. Старые ограничения
«только docs» относятся к завершённой фазе 1; теперь разрешена реализация
по полному назначению фазы 2 в конце task. F04 остаётся open до приёмки кода.

Разрешены product changes по caller matrix/touch list, одна additive Alembic
revision от актуального head, выполнение новой схемы на собственных временных
dev/CI PostgreSQL, bounded synthetic PostgreSQL/Redis/ARQ regressions, RU/EN
pending/commit_unknown UI и bot paths. ADR047 отметить accepted-design со
ссылкой на gate; это не принятие готового механизма. Actual Job/None/kept
result, crash/restart/CAS, download initial eligibility/cursor/holes/TTL,
cache+receipt atomicity и commit cancellation — обязательные test gates.

Сохранить admission TASK-0142 до business transaction; publisher outage после
commit даёт stored pending, не rollback503. Общий get_session остальных callers
не переписывать. Не добавлять history, coalescing, historical backfill или
Telegram delivery guarantee. При существенном отклонении от согласованной
схемы/протокола сначала вопрос в GitHub, не молчаливый redesign.

Task остаётся claimed, PR draft во время работы. Перед сдачей: session,
релевантные проверки и полный зелёный CI кода; затем non-draft/CLI submit,
отдельный status commit и полный CI конечного SHA, передача на review.
Самостоятельно merge/done/deploy и следующие задачи не выполнять.

Locks/override/RequestKey/auth/bulk/portfolio/rate/VDS/assets и прежние guards
сохраняются. Production/external/load/Telegram-network/production migration/
deploy не назначены. Production потребует отдельного поручения и свежего
проверенного pg_dump по AGENTS.md; текущая dev/CI migration этого не заменяет.

## Очередь после текущей приёмки

Предварительно: 0140→0141→0144, каждое назначение отдельно после полной0138.
TASK-0143 conditional upstream metadata exception removal сохраняется.
F01/F02/F03/F05/F08 закрыты в коде main; F04/F06/F07 open. F04 — текущая0138,
дизайн согласован, реализация ещё не принята. TASK-0144 dev advisories/план19рекомендаций/
TASK-0111…0131/общий0129 сохранены. Fix-then-go не означает production-ready:
release/verified backup gate остаётся, production текущими merge не обновлялся.

## Завершено

- TASK-0142: [PR #94](https://github.com/nmetluk/whois-watcher/pull/94), merge
  `b73450457fabb8fa5f86d6c4b2a29c4692f24c4c`. F08 закрыт в коде main:
  typed Redis admission/atomic multi-budget TTL/429/503/no side effects,
  active Limits/DI/HEAD/exemptions и RU/EN owned error/manual retry states.
  Exact-head CI1991 backend +337 frontend зелёный, CLI done подтвердил merge.

- TASK-0139: [PR #92](https://github.com/nmetluk/whois-watcher/pull/92), merge
  `9c797263b3dd3be283e5b975693388fae6c1bd2e`. F05 закрыт в коде main:
  typed runtime portfolio contract/real producer fixtures/error/retry/state
  guards; SSL issuer P2/Wishlist negative tests P3 исправлены до merge.
  Exact-head CI1926 backend +277 frontend зелёный, CLI done подтвердил merge.

- TASK-0136: [PR #90](https://github.com/nmetluk/whois-watcher/pull/90), merge
  `604ce32f3fe3cea81da92781c1c510c7bbe61a23`. F02 закрыт в коде main:
  strict bulk contract, scoped actual counts/batch queries/atomic rollback,
  post-commit audit/typed client. P2 active app Limits исправлен до merge.
  Exact-head CI1924 backend +153 frontend зелёный, CLI done подтвердил merge.

- TASK-0137: [PR #88](https://github.com/nmetluk/whois-watcher/pull/88), merge
  `1d7d6f92c239921f8a47bf3d8e972ebcff4ba693`. F03 закрыт в коде main:
  ID parser/guards, scoped detail/delete, committed deletion/ownership.
  Exact-head CI1891 backend +146 frontend зелёный. F02 bulk count не менялся.

- TASK-0135: [PR #86](https://github.com/nmetluk/whois-watcher/pull/86), merge
  `f6ea519cbd4538fa77df93556ea10bee298a61a8`. F01 устранён в main runtime:
  audit0known records, совместимость/RequestKey gate приняты. Exact-head
  CI1865 backend +146 frontend зелёный. Metadata exception остаётся явным,
  TASK-0143 open; dev-only residuals — TASK-0144, production не обновлялся.

- TASK-0134: [PR #84](https://github.com/nmetluk/whois-watcher/pull/84), merge
  `4de7754767fcf2b60b68be77e601daa3e30b180b`. Аудит принят как fix-then-go:
  F01 high, F02–F05/F08 medium, F06/F07 low; findings ещё не исправлены.
  1857 backend +146 frontend exact-head CI зелёные; product tree не менялся.

- TASK-0110: [PR #82](https://github.com/nmetluk/whois-watcher/pull/82), merge
  `582f824f95bb5a290d76e678baf94961e8cbe259`. Агрегаты/статистика и read
  сценарии приняты; 1857 backend + 146 frontend, пять PostgreSQL tests зелёные.

- TASK-0109: [PR #80](https://github.com/nmetluk/whois-watcher/pull/80), merge
  `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`. Пагинация/поиск приняты;
  1757 backend + 114 frontend, PostgreSQL health/50k/parent routing зелёные.

- TASK-0108: [PR #78](https://github.com/nmetluk/whois-watcher/pull/78), merge
  `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`. CSV P2 исправлен и принят;
  1695 backend + 107 frontend, пять PostgreSQL separator regressions зелёные.
- TASK-0107: [PR #76](https://github.com/nmetluk/whois-watcher/pull/76), merge
  `5d0edf3394829ea38702716f8612cfe9ab92918f`. Оба P2 исправлены и приняты;
  1601 backend + 94 frontend, PostgreSQL DENIC/rollback/cleanup зелёные.
- TASK-0106: [PR #74](https://github.com/nmetluk/whois-watcher/pull/74), merge
  `f7a0670d374e537e91a1e09fd3744cf795f4a2cc`. Группы приняты;
  1512 backend + 78 frontend, PostgreSQL ownership/cascade/filter зелёные.
- TASK-0105: [PR #72](https://github.com/nmetluk/whois-watcher/pull/72), merge
  `a424d873525f3ef0cb564137204ca6ed03688a5f`. Настройки приняты;
  1443 backend + 64 frontend в CI, PostgreSQL round-trip/ownership зелёные.
- TASK-0104: [PR #66](https://github.com/nmetluk/whois-watcher/pull/66), merge
  `89807bbca245b6896a646c1da3c33830ccb43203`. Добавление домена принято;
  1298 backend + 16 frontend в CI, три VDS smoke зелёные.
- TASK-0133: [PR #69](https://github.com/nmetluk/whois-watcher/pull/69), merge
  `99afc37fc8014e8bdbc937d2f75e5d17472ac2b6`. Проверяемый handoff принят.
- Все done подтверждены новым CLI через GitHub. Production этими merge
  не обновлялся; настоящий мобильный Telegram smoke не заявляется.

## Архитектору

Сначала review draft ADR047/schema/protocol/caller/test proposal TASK-0138.
Не мержить docs proposal как готовую0138 и не разрешать первую миграцию
до конкретного решения в Issue/PR. Затем тот же branch/PR для реализации
в принятом scope. Не терять TASK-0143/0144; после service-core/release общий0129.
