# TASK-0159 — Возобновление после исправления IPC

[Назначение](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8255299033) · [PR #142](https://github.com/nmetluk/whois-watcher/pull/142) · [Исходный отчёт реализации](2026-12-31_executor-task-0159-release-tool-artifacts.md)

Продолжил существующие claim и ветку `task/0159-release-tool-artifacts` с `8a934e206c48cb043ce2dcb79568f4235c0e1a4d`. Ранее два Linux backend на этом SHA упали при распаковке единственной записи из stderr в after_connect. Все 65 тестов артефактов в этих попытках прошли. Предыдущий CI сохранил как историю. [Решение о паузе](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8247335593)

Исправление из TASK-0160 вошло через обычный merge `23427057bca3f8454d599d95d3ef741e631bc83d`. После конфликта производный `handoff/INDEX.md` пересобран штатным CLI из обеих карточек. Результат включает оба порядка событий общего stderr, проверку завершения настоящего IPC handler и строгие отрицательные контроли. Реализация загрузчика, его тесты и неактивные шаблоны совпадают с исходным head #142. [Отчёт TASK-0160](2026-12-31_executor-task-0160-release-ipc-stderr.md)

## Проверки интеграции

- Frozen Python 3.11.15 и 3.12.13, `tests/unit/test_release_*.py` — по 618 passed и 23 существующих Linux-only skips на macOS. Набор включает артефакты, bootstrap и детерминированные IPC-регрессии. На macOS для IPC сохранены прежние подмены Linux peer/POLLHUP.
- Ruff, Black, mypy (220 source files), all-files hooks, handoff validate и `git diff --check` прошли. Активные workflows и lock совпадают с main.
- На CI проверяется штатная прямая загрузка. Артефактные запросы покрыты локально синтетическим транспортом и ZIP. Реальную подготовку и доставку не запускал. Публикация активных шаблонов, включение и измерения пропускной способности требуют назначения отдельно.
