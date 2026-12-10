# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0137 — единая валидация domain ID](tasks/TASK-0137-webapp-domain-id-range.md)**,
[Issue #87](https://github.com/nmetluk/whois-watcher/issues/87).
TASK-0135 принят, новая baseline включает fixed runtime/shared RequestKey и
известный ограниченный aiohttp override. Чистый актуальный main, hooks,
новый claim --owner codex; ожидаемая ветка `task/0137-webapp-domain-id-range`,
один новый PR. Прежнюю ветку зависимостей/чужие checkout сохранить.

Устранить bigint bind500 до domain/cache SQL через общий parser/validator
и scoped repository guards всех domain paths; минимальная JSON ID проверка
bulk, без полного F02 redesign. GET detail/DELETE/subdomain membership SQL
перенести из этих handlers с сохранением DTO/ownership/commit/caches/Wishlist.
Точные statuses/ranges/проверки/границы — в task, этот абзац их не заменяет.
Сохранить runtime lock/override, typed RequestKey, transport/FSM/ARQ и все
0104–0110 guards. Только обычные synthetic локальные tests. Production,
схема/миграции/deploy/auth policy/workflows/VDS/Node lock не меняются.

Результат — новый session + submit + CI конечного SHA на review.
Самостоятельного merge/deploy и следующих задач нет.

## Очередь после текущей приёмки

Предварительно: 0136→0139→0142→0138→0140→0141→0144, каждое назначение
отдельно после review. TASK-0143 — снятие временного metadata exception при
совместимом upstream graph; пересматривать по её критериям, не скрывать.
F01 закрыт в коде main, остальные F02–F08 остаются open. TASK-0144 отдельно
сохраняет Python dev-only Black/pytest advisories после runtime refresh.
Решения F04/F08 в TASK-0138/0142, конкретный outbox ADR/schema ещё на review.
Старый план 19 рекомендаций/TASK-0111…0131 и общий audit0129 сохранены.
Fix-then-go не означает production-ready: release/backup gate остаётся,
production текущими merge не обновлялся.

## Завершено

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

Принять TASK-0137 по HTTP/PostgreSQL boundaries/ownership и точному CI,
затем выдать следующее отдельное назначение. Не закрывать F02 по ID guard,
не терять TASK-0143/0144. Перед TASK-0138 рассмотреть конкретный ADR/schema.
После полного service-core/release остаётся TASK-0129 со своими зависимостями.
