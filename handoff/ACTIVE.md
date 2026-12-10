# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0135 — Python runtime security refresh](tasks/TASK-0135-runtime-dependencies-transport-caps.md)**,
[Issue #85](https://github.com/nmetluk/whois-watcher/issues/85).
Аудит TASK-0134 принят, findings 0135…0142 остаются open. Новое исполнение
передаётся сессии исполнителя, не продолжается в аудит-ветке.
Чистый актуальный main, hooks, новый claim --owner codex; ожидаемая ветка
`task/0135-runtime-dependencies-transport-caps`, один новый PR.

Обновить совместимый Python runtime lock и проверить весь runtime advisory
inventory. Матрица применимости/решений и первичные источники обязательны;
сохранить Python3.11/CI3.12 и все текущие контракты/регрессии. Только обычные
локальные tests/synthetic данные, без эксплуатационных/нагрузочных сценариев.
Resolver conflict рассмотрен: разрешён только временный aiohttp override
>=3.14.5,<3.15 при сохранённых aiogram[redis]3.22/Redis5/ARQ0.28. Это допуск
к дополнительным compatibility tests, не подтверждение upstream поддержки.
Точные границы, metadata mismatch и removal-follow-up — в task/Issue #85.
Существующий claim сохранить, интегрировать новое main обычным merge.
Дополнительно разрешена механическая миграция только User/auth-result request
context на общие typed RequestKey, без смены auth/JSON semantics; все readers/
fixtures и first-signed-request strict-warnings gates — по разделу task.
Полный scope, запрещённые affected ranges, проверки и DoD — в task, не только
в этом абзаце. Node graph только inventory; package-lock/CI и API rate limit/
outbox/прочие findings не смешивать. Не читать production данные.

Результат — session/triage + submit + CI конечного SHA на review.
Самостоятельного merge/deploy/миграций и следующих задач нет.

## Очередь после текущей приёмки

Предварительный порядок: 0137 → 0136 → 0139 → 0142 → 0138 → 0140 → 0141.
Это не назначение всех задач сразу. Следующий task выдаёт архитектор после
review; low F06/F07 не скрываются и остаются в плане. Политики F04/F08
зафиксированы в TASK-0138/0142, конкретный outbox ADR/schema ещё на review.
Прежний план 19 рекомендаций/TASK-0111…0131 и общий audit TASK-0129 сохранены.
Fix-then-go не означает production-ready: новые releases требуют отдельной
приёмки исправлений и прежнего backup/release gate. Deploy не поручен.

## Завершено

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

Принять TASK-0135 по final lock/advisory matrix/compatibility и точному CI.
Затем назначать остальные audit fixes по evidence, перед TASK-0138 рассмотреть
его ADR/schema без молчаливой смены контракта. Findings закрывать по реальным
PR/проверкам, не по done самого аудита. После полного service-core/release
остаётся TASK-0129 с его собственными зависимостями.
