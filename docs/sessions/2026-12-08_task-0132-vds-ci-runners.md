# TASK-0132 — CI на личных VDS

**Дата:** 2026-12-08 · **Ветка:** `task/0132-vds-ci-runners` · **Исполнитель:** Codex

## Выполнено

Зарегистрированы три отдельных repository runner'а в общем пуле
`whois-watcher-ci`. На каждом — отдельный Linux-пользователь без sudo,
rootless Docker со своим socket/storage, linger и systemd-служба runner'а.
Существующие службы других проектов сохранены. GitHub runner 2.338.2,
Docker 29.10.1; бинарники Docker принадлежат root. Во время bootstrap
обнаружено отсутствие `runsvc.sh` в корне архива: CLI копирует штатный
`bin/runsvc.sh` перед стартом службы. После исправления все три runner'а online.

Добавлены маршрутизация CI по меткам, переключатель `CI_RUNNER_POOL=vds`,
timeout/concurrency и read-only `GITHUB_TOKEN`. PostgreSQL и Redis используют
случайные порты на localhost вместо общих 5432/6379. Существующие проверки
и их имена сохранены. Отдельный smoke проверяет каждый VDS.
После первых smoke обнаружены оставшиеся анонимные тома сервисов.
Для последующих запусков данные PostgreSQL/Redis переведены в ограниченные
tmpfs (512/64 MiB); после удаления контейнера данные исчезают.

Найден скрытый запуск Compose в CI: переопределённая `docker_services`
зависит от родительской фикстуры, которая выполняла Compose до проверки `CI`.
В CI её setup/cleanup отключены; используются только GitHub-managed services.
Локальные команды pytest-docker сохранены через штатные функции плагина.

В настройках GitHub установлена политика одобрения всех внешних участников.
Штатные fork PR остаются на GitHub-hosted CI; ограничение публичного
постоянного runner'а явно описано в `docs/ci-runners.md`.
YAML-условие само по себе не защищает от изменения workflow во внешнем PR.

## Проверки

- `actionlint 1.7.12`: чисто.
- Ruff / Black / mypy: чисто, 164 source files.
- Unit bootstrap: 6 passed (checksum, extraction, отсутствие token в ошибке,
  отсутствие повторного root-вызова изменяемых runner-файлов).
- Полный [GitHub CI на VDS](https://github.com/nmetluk/whois-watcher/actions/runs/47943605836):
  **1196 passed**, включая интеграции и round-trip миграций на PostgreSQL;
  Ruff / Black / mypy и WebApp build зелёные.
- [Smoke каждого VDS](https://github.com/nmetluk/whois-watcher/actions/runs/47943605773):
  все три зелёные, включая rootless Docker, tmpfs и реальные PostgreSQL/Redis.
- [Handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/47943605751):
  зелёный, 101 задача.
- Начальные неиспользуемые тестовые тома удалены только из отдельного rootless
  Docker этого проекта; глобальная очистка Docker хоста не выполнялась.

## Эксплуатация

Повторяемая установка: `scripts/provision_ci_runner.py` (локально Python/gh/ssh,
целевая ОС Ubuntu 24.04 x64). SSH-доступ и адреса хостов не публикуются.
Долгоживущий GitHub credential на VDS не копировался; регистрация через
короткоживущий token в stdin SSH. Существующая регистрация проверяется без
повторного исполнения bootstrap от root.

Rootless Docker и отдельный пользователь снижают риск на общих CI-хостах;
они не дают гарантий одноразовой VM. Перед одобрением внешнего workflow
обязателен review конкретного SHA. Docker static binaries требуют отдельного
обновления в окно обслуживания. Откат новых запусков на GitHub-hosted CI —
`CI_RUNNER_POOL=github`, с отменой и перезапуском уже назначенных jobs.

Production приложения, схема и данные БД этой задачей не менялись.

## PR

[PR #67](https://github.com/nmetluk/whois-watcher/pull/67) слит 2026-12-08 по поручению
владельца: merge `e1ef68799a44f10cff8826ada92517c02e75a7dc`.
Runner'ы зарегистрированы, `CI_RUNNER_POOL=vds` включён, CI main на VDS зелёный:
[CI](https://github.com/nmetluk/whois-watcher/actions/runs/48004058231),
[handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48004058249).

## Коммиты

- `fcd5147` — пул VDS, bootstrap CLI, документация и smoke.
- `b46ea1d` — убрать лишний Compose setup/cleanup в CI.
- `4801460` — tmpfs для данных CI-сервисов на постоянных runner'ах.
