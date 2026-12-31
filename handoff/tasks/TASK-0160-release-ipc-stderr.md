---
id: TASK-0160
title: Устранить нестабильность теста исчезновения IPC-сокета после подключения
status: done
milestone: release-reliability
adr: ""
area: infra
depends_on: [TASK-0154]
branch: task/0160-release-ipc-stderr
owner: codex
session: docs/sessions/2026-12-31_executor-task-0160-release-ipc-stderr.md
pr: https://github.com/nmetluk/whois-watcher/pull/144
created: 2026-12-31
issue: https://github.com/nmetluk/whois-watcher/issues/143
validated_head_sha: a54ef3be30a43e856ecc87fc4b681e020fdf0e7f
merge_commit: 23427057bca3f8454d599d95d3ef741e631bc83d
---

# TASK-0160 — Детерминированная проверка диагностики IPC

## Назначение

[Issue #143](https://github.com/nmetluk/whois-watcher/issues/143) · [Блокировка #142](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8247248279).
Отдельная чистая копия свежего main, hooks, CLI claim TASK-0160 --owner codex,
ветка `task/0160-release-ipc-stderr`, один PR. В #143 сразу подтвердить ветку и SHA claim.
Ветки #142, #140 и #132 оставить как есть. Не запускать повторов CI.

## Что известно

В [первом](https://github.com/nmetluk/whois-watcher/actions/runs/52915429658/job/163822664014)
и [повторном](https://github.com/nmetluk/whois-watcher/actions/runs/52915429658/job/163834597007)
backend один и тот же after_connect упал на `(note,) = read(captured.err.encode())`.
Парсер вернул больше одной записи. Их содержание и порядок из логов неизвестны.
[Ранее на main](https://github.com/nmetluk/whois-watcher/actions/runs/51794661259/job/160123766990)
также был отказ. [База #142](https://github.com/nmetluk/whois-watcher/actions/runs/52913357363/job/163815861398) прошла.
Клиент в потоке и асинхронный сервер теста пишут в общий stderr. Возможна запись
resident/admission при закрытии клиента до передачи запроса. Это гипотеза.

## Границы и последовательность

1. Разрешены только `tests/unit/test_release_resident.py`, свой task, INDEX и отчёт.
   Сначала на реальном listener, клиенте и сокете установить источники, порядок,
   число и поля событий. Использовать production emit/read и управляемую синхронизацию
   теста. Проверить, когда сервер действительно принял соединение и закончил работу.
   Пустой handlers до accept не доказывает завершение. Не подменять IPC или ошибки.
2. Зафиксировать доказательство в отчёте с подтверждением на Linux в штатном CI.
   Публиковать только проверенные закрытые поля, без сырого stderr, путей и секретов,
   в том числе при провале assertions. Не создавать специально красный запуск CI.
   При дублировании CLI, дефекте продукта или нехватке доказательств остановиться
   и вынести точный вопрос в #143 до изменения ожиданий или объёма задачи.
3. Только по результатам диагностики устранить зависимость теста от планирования.
   Проверить все записи, включая отдельный контракт подтверждённого события сервера.
   Учитывать фильтрацию и лимит выдачи read. Исключить потерю лишних или битых записей.
   Без выбора первой записи, произвольного any, подавления ошибок, sleep, повторов
   до успеха, skip/xfail или подмены production reader. Для инструментирования использовать
   autospec с вызовом оригинала. Не изменять src, scripts, workflows, сроки, ресурсы,
   зависимости, конфигурацию хостов или production. Миграции не требуются.

## Критерии приёмки

- Реальный CLI возвращает 2, stdout ровно по контракту `{"ready":false,"stage":"managed_probe"}`.
  Ровно одна запись cli со status 2 и FileNotFoundError. Для before_connect, after_connect,
  marker соответственно ipc_connect, ipc_socket_after_connect, ipc_marker.
  Сохранить проверки приватности пути, observer.await_count 0/0/1, восстановление
  переименованного пути, завершение обработчиков, Linux peer и существующую поддержку macOS.
- Воспроизводимые проверки порядка событий и строгие отрицательные контроли для потери
  или дубля cli, неверной границы, лишнего или некорректного resident и утечки пути.
- Целевые проверки на Python 3.11/3.12, полный pytest в CI, Ruff, Black, mypy, hooks,
  handoff validate. Отчёт в docs/sessions/ с доказательствами, ограничениями и ссылками.
- Полный зелёный CI кода → ready и штатный CLI submit → отдельный коммит статуса →
  полный CI конечного SHA. При блокировке и при итоговой сдаче новый комментарий в #143
  со ссылками на PR, SHA, проверки и отчёт, затем сообщить архитектору по
  [протоколу](../README.md#передача-между-сессиями). Не повторять submit ради SHA статуса.
  Без самостоятельного merge, done, повторов CI и возобновления других задач.
