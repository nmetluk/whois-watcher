# TASK-0159 — Возобновление после исправления IPC

[Назначение](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8255299033) · [PR #142](https://github.com/nmetluk/whois-watcher/pull/142) · [Исходный отчёт реализации](2026-12-31_executor-task-0159-release-tool-artifacts.md)

Продолжил существующие claim и ветку `task/0159-release-tool-artifacts` с `8a934e206c48cb043ce2dcb79568f4235c0e1a4d`. Ранее два Linux backend на этом SHA упали при распаковке единственной записи из stderr в after_connect. Все 65 тестов артефактов в этих попытках прошли. Предыдущий CI сохранил как историю. [Решение о паузе](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8247335593)

Исправление из TASK-0160 вошло через обычный merge `23427057bca3f8454d599d95d3ef741e631bc83d`. После конфликта производный `handoff/INDEX.md` пересобран штатным CLI из обеих карточек. Результат включает оба порядка событий общего stderr, проверку завершения настоящего IPC handler и строгие отрицательные контроли. Реализация загрузчика, его тесты и неактивные шаблоны совпадают с исходным head #142. [Отчёт TASK-0160](2026-12-31_executor-task-0160-release-ipc-stderr.md)

## Проверки интеграции

- Frozen Python 3.11.15 и 3.12.13, `tests/unit/test_release_*.py` — по 618 passed и 23 существующих Linux-only skips на macOS. Набор включает артефакты, bootstrap и детерминированные IPC-регрессии. На macOS для IPC сохранены прежние подмены Linux peer/POLLHUP.
- Ruff, Black, mypy (220 source files), all-files hooks, handoff validate и `git diff --check` прошли. Активные workflows и lock совпадают с main.
- На CI проверяется штатная прямая загрузка. Артефактные запросы покрыты локально синтетическим транспортом и ZIP. Реальную подготовку и доставку не запускал. Публикация активных шаблонов, включение и измерения пропускной способности требуют назначения отдельно.

## Сдача после Q159-CI-03

Коммит назначения `012f0682dc157296922817292809c0a5b0b9d63f` включён обычным merge.
ACTIVE, STATE и принятая TASK-0160 совпали с main, исходный claim TASK-0159
сохранён. Проверки handoff прошли для 157 карточек.

На SHA кода `c1439939431a4a5e675c321bfca61d4db29d9dff` исходный
[CI](https://github.com/nmetluk/whois-watcher/actions/runs/52977246751/attempts/1)
остановился на получении образов в Release, Restore и браузерной проверке.
Backend исчерпал лимит до pytest. [Разбор](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8256928210)
и [решение о паузе](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8256643368).
Для обеих сетей Release из попытки 1 исход создания и очистки остаётся UNKNOWN.

По [решению о продолжении](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8278258796)
архитектор повторил только неуспешные задания на том же SHA.
[CI, попытка 2](https://github.com/nmetluk/whois-watcher/actions/runs/52977246751/attempts/2)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/52977246881) зелёные.
Подтверждены все шесть проверок. В [журнале backend](https://github.com/nmetluk/whois-watcher/actions/runs/52977246751/job/164473985182)
3257 passed / 27 skipped, включая 65 успешных тестов артефактов и все пять
IPC-сценариев. [Release](https://github.com/nmetluk/whois-watcher/actions/runs/52977246751/job/164473985427)
проверил прямую загрузку Buildx, Compose и BuildKit, прошли 25 тестов за 1468,12 с.

PR переведён в ready, CLI submit сохранил SHA кода в `validated_head_sha`.
Проверки отдельного коммита отчёта и статуса фиксируются в [Issue #141](https://github.com/nmetluk/whois-watcher/issues/141).
Доставка артефактов остаётся выключенной.
