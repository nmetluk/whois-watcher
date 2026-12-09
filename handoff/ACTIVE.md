# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0109 — пагинация и поиск портфеля](tasks/TASK-0109-webapp-portfolio.md)**,
[Issue #79](https://github.com/nmetluk/whois-watcher/issues/79).
Начать с чистого актуального main через новый claim; ожидаемая ветка
`task/0109-webapp-portfolio`, один новый PR. TASK-0104–0108 — done.

Задача: серверные rows/count/order до LIMIT/OFFSET, глобальная стабильная
сортировка/health parity, одинаковые UTC фильтры, поиск/страницы всего
портфеля, group/Wishlist ownership и batch caches. Typed state переживает
карточку и сохраняет page/query/group/scroll; guards не дают старому ответу
переписать новый. Dashboard links реально устанавливают правильный filter,
глобальные агрегаты/StatsScreen остаются TASK-0110. Полный контракт — в task.
Сохранить add/settings/groups/Wishlist/import-export/auth/handoff, Unicode CSV,
DENIC/51-52 callbacks и VDS/frontend CI. Не читать production данные.

Вопросы — Issue/PR, результат — session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Другие задачи не начинать.
Прежний запрет перехода к TASK-0109 отменён приёмкой TASK-0108.

## Завершено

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

Принять TASK-0109 по исходным критериям и текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — TASK-0110 и дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
