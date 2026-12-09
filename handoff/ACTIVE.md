# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0110 — реальные счётчики и статистика](tasks/TASK-0110-webapp-statistics.md)**,
[Issue #81](https://github.com/nmetluk/whois-watcher/issues/81).
Начать с чистого актуального main через новый claim; ожидаемая ветка
`task/0110-webapp-statistics`, один новый PR. TASK-0104–0109 — done.

Задача: общие SQL агрегаты всего своего портфеля вместо sample100,
StatsScreen и согласованные dashboard KPI/distribution/top risks/health.
Сохранить predicate/UTC parity с PortfolioQuery и отдельные Wishlist counts.
Calendar получает полный month heat и настоящую paginated agenda/day;
Alerts — scoped paginated журнал с category filter и отдельным domainId.
Read state отсутствует: честный unavailable вместо ложного успеха.
Typed contracts, RU/EN, loading/error/empty/retry/late guards и App/PostgreSQL
regressions обязательны. Полный контракт — в task, не только этот абзац.

История old/new, свежесть подсистем и ICS остаются TASK-0111/0113/0123.
Сохранить add/settings/groups/Wishlist/import-export/portfolio/auth/handoff,
Unicode CSV, DENIC/51-52 callbacks и VDS/frontend CI. Не читать production
данные. Вопросы по схеме/scope — Issue/PR до реализации.
Результат — session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Другие задачи не начинать.

## Завершено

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

Принять TASK-0110 по исходным критериям и текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
