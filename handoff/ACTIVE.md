# Текущее назначение

**Обновлено: 2026-12-09.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0108 — импорт файлов и экспорт CSV](tasks/TASK-0108-webapp-import-export.md)**,
[Issue #77](https://github.com/nmetluk/whois-watcher/issues/77).
Начать с чистого актуального main через новый claim; ожидаемая ветка
`task/0108-webapp-import-export`, один новый PR. TASK-0104–0107 — done.

Задача: настоящий TXT/CSV upload и summary всех AddStatus/ошибок/дубликатов,
сохранение legacy JSON/imported, byte/record caps и rollback при сбое;
реальный authenticated CSV attachment и download собственного портфеля.
В task описаны parser/header/quoted multiline/IDN/BOM, формулы в текстовых
ячейках, root/subapp body cap и import/export round-trip. Переиспользовать
csv_io/DomainService; расширенный preview/undo/group assignment — TASK-0124.
Сохранить add/settings/groups/Wishlist/auth/handoff, DENIC unknown,
51/52-byte callbacks, общий /csv/download и VDS CI.

Вопросы — Issue/PR, результат — session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Другие задачи не начинать.
Прежний запрет перехода к TASK-0108 отменён приёмкой TASK-0107.

## Завершено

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

Принять TASK-0108 по исходным критериям и текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — TASK-0109 и дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
