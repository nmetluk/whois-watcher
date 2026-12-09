# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0108 — импорт файлов и экспорт CSV](tasks/TASK-0108-webapp-import-export.md)**,
[Issue #77](https://github.com/nmetluk/whois-watcher/issues/77).
Продолжить **существующий [PR #78](https://github.com/nmetluk/whois-watcher/pull/78)**
в ветке `task/0108-webapp-import-export`. TASK-0104–0107 — done.
Новый claim/ветку/PR не создавать. Из чистой копии fetch, открыть эту ветку,
интегрировать документы актуального main и через CLI перевести in_review →
claimed для исправления, затем снова submit/CI точного head.

## Результат ревью — исправить в том же PR

Проверен `f5a6a05b3f6bea4149d2e146a329cd70c7ef83d7`, CI зелёный, но найден P2:
CSV parser делит обычный Unicode-текст ячейки через str.splitlines.
Собственный export с note=`memo\u2028unexpected.example.com` содержит одну
CSV-запись; повторный HTTP import добавляет unexpected.example.com как домен.
[Review](https://github.com/nmetluk/whois-watcher/pull/78#pullrequestreview-6269546663).

Сохранить текст ячеек, разбирать CSV по его CR/LF framing, не только менять
quoting собственного export. Нужны regressions U+2028/U+2029/U+0085/VT/FF,
внешний корректный CSV, настоящий renderer/parser и HTTP/PostgreSQL round-trip
без новых записей/queue jobs из note. Сохранить comments, multiline, позиции,
лимиты, formula protection и /download. Отчёт:
`docs/sessions/2026-12-10_architect-review-task-0108.md`.
Merge отложен; TASK-0109 пока не начинать.

## Исходный scope сохраняется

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

Повторно проверить P2 и принять TASK-0108 по текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — TASK-0109 и дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
