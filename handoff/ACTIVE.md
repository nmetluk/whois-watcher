# Текущее назначение

**Обновлено: 2026-12-09.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0106 — группы и привязка доменов](tasks/TASK-0106-webapp-groups.md)**,
[Issue #73](https://github.com/nmetluk/whois-watcher/issues/73).
Начать с чистого актуального main через новый claim; ожидаемая ветка
`task/0106-webapp-groups`, один новый PR. TASK-0104 и TASK-0105 — done.

Задача: настоящий GroupsScreen, создание/переименование/удаление, привязка и
отвязка доменов, актуальные имена/counts и серверный фильтр группы. В task
описаны явные DTO/валидация, omit/null для color/icon, владение обоими
объектами, идемпотентность и запрос группы до LIMIT/OFFSET. Не подменять
foreign/missing ответом ok и не считать total по текущей странице.
Сохранить принятые add/settings/auth/handoff, RU/EN язык пользователя и VDS CI.

Вопросы — Issue/PR, результат — session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Другие задачи не начинать.

## Завершено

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

Принять TASK-0106 по исходным критериям и текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — TASK-0107 и дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
