# Текущее назначение

**Обновлено: 2026-12-09.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0105 — реальные настройки и профиль](tasks/TASK-0105-webapp-settings.md)**,
[Issue #71](https://github.com/nmetluk/whois-watcher/issues/71).
Начать с чистого актуального main через новый claim; ожидаемая ветка
`task/0105-webapp-settings`, один новый PR. Зависимость TASK-0104 — done.

Задача: согласованные User settings GET/PATCH, реальные профиль/счётчики,
сохраняемые язык/timezone/час/дни WHOIS/SSL, полный доступ к существующим
переключателям и overrides UserDomain с ownership и строгой валидацией.
Точные JSON↔ORM поля, пределы, null/false/partial patch, языковой приоритет
и тесты описаны в task-файле. Не использовать несуществующий default_language
как ORM поле; не показывать фиктивный success или профиль при ошибке.

Вопросы — Issue/PR, результат — session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Другие задачи не начинать.

## Завершено

- TASK-0104: [PR #66](https://github.com/nmetluk/whois-watcher/pull/66), merge
  `89807bbca245b6896a646c1da3c33830ccb43203`. Добавление домена принято;
  1298 backend + 16 frontend в CI, три VDS smoke зелёные.
- TASK-0133: [PR #69](https://github.com/nmetluk/whois-watcher/pull/69), merge
  `99afc37fc8014e8bdbc937d2f75e5d17472ac2b6`. Проверяемый handoff принят.
- Оба done подтверждены новым CLI через GitHub. Production этими merge
  не обновлялся; настоящий мобильный Telegram smoke не заявляется.

## Архитектору

Принять TASK-0105 по исходным критериям и текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — TASK-0106 и дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
