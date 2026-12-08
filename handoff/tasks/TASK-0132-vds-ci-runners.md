---
id: TASK-0132
title: CI: пул личных VDS runners и безопасное переключение
status: done
milestone: operations
adr: ""
area: infra
depends_on: []
branch: task/0132-vds-ci-runners
owner: Codex
session: docs/sessions/2026-12-08_task-0132-vds-ci-runners.md
pr: https://github.com/nmetluk/whois-watcher/pull/67
created: 2026-12-08
merge_commit: e1ef68799a44f10cff8826ada92517c02e75a7dc
---

# TASK-0132 — CI на личных VDS

## Цель

Перевести GitHub Actions на пул из трёх предоставленных владельцем Linux VDS,
сохранив полный backend CI, WebApp build и handoff validation.

## Контекст

Все три VDS уже обслуживают другие проекты; нельзя выдавать CI этого
репозитория общий rootful Docker socket или менять чужие runner-службы.
Репозиторий публичный: требуется обязательное одобрение всех внешних
участников и штатная маршрутизация fork PR на GitHub-hosted runners.

## Изменения по файлам

- `.github/workflows/ci.yml`, `handoff-validate.yml`: общий пул по меткам,
  переключатель `CI_RUNNER_POOL`, минимальные permissions, job timeouts,
  checkout без сохранения credential, случайные localhost-порты сервисов.
- `.github/workflows/runner-smoke.yml`: отдельная проверка каждого VDS.
- `.github/actionlint.yaml`: перечень пользовательских меток runner'ов.
- `scripts/provision_ci_runner.py`: воспроизводимая установка через SSH,
  отдельный пользователь, rootless Docker, systemd, checksum runner archive.
- `tests/unit/test_ci_runner_provisioning.py`: защита checksum/extraction,
  исключений с token и повторного запуска bootstrap.
- `tests/integration/conftest.py`: отключить лишний Compose setup/cleanup
  родительской фикстуры в CI, где сервисами уже управляет GitHub runner.
- `docs/ci-runners.md`: установка, эксплуатация, переключение и ограничения.

## Миграции БД

Не требуются. Production бота в этой задаче не развёртывается.

## Инварианты

- Все проверки и имена существующих required checks сохранены.
- Пул включается только после регистрации трёх online runner'ов.
- PostgreSQL/Redis доступны только через случайные localhost-порты.
- Пользователь runner'а без sudo, Docker rootless, PAT не копируется на VDS.
- YAML-условие маршрутизации не объявляется границей безопасности;
  ограничения постоянных публичных runner'ов описаны явно.
- Повторная установка не исполняет изменяемый job'ом bootstrap от root.

## Требования к тестам

`actionlint`, Ruff/Black/mypy, unit-тесты bootstrap, полный CI на реальных
PostgreSQL/Redis и smoke всех трёх VDS.

## Definition of Done

- [x] Workflow и CLI реализованы
- [x] Три runner'а зарегистрированы и online; переключатель включён
- [x] Локальные lint/type/actionlint и unit-тесты bootstrap проходят
- [x] Полный backend CI и WebApp build зелёные на VDS
- [x] Smoke всех трёх VDS зелёный
- [x] Per-session отчёт заполнен результатами CI
- [x] PR открыт, handoff validation проходит

## Ссылки

- [Эксплуатация runner'ов](../../docs/ci-runners.md)
