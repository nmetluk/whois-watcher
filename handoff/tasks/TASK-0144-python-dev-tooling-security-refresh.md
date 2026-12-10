---
id: TASK-0144
title: Python dev tooling: security refresh и compatibility
status: open
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0135]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0144 — Python dev tooling security refresh

## Основание и границы

В TASK-0135 Python runtime audit стал0known records, но final full export
сохранил Black24.10/pytest8.4.2:6raw/4GHSA. Матрица и первичные ссылки —
`docs/sessions/2026-12-10_task-0135-dependency-triage.md`, раздел Python dev-only
residuals. Это tooling inventory, не доказанные production incidents;
условия применимости и тяжесть требуют актуального review. Записи deferred,
не ignored и не признаны безопасными.

Отдельный open follow-up сохраняет этот долг после runtime приёмки. Пока
не назначен, claim/fixes не разрешены. При назначении: актуальный main,
новая ветка `task/0144-python-dev-tooling-security-refresh`, один PR.
Сверить текущие первичные advisories/release metadata, подобрать исправленный
поддерживаемый Black/pytest и связанные pytest-asyncio/plugins/pre-commit
constraints. Нынешние Black<26/pytest<9 не ослаблять молча; обосновать новые
границы и миграции fixtures. ESLint code/CI — TASK-0141, Node dev security refresh — TASK-0145; не смешивать.

Сохранить frozen reproducibility, Python3.11/3.12, strict warnings/mypy и
anti-drift/реальный PostgreSQL+Redis suite. Не выключать tests/warnings/rules
ради обновления и не скрывать advisory ignore. Если новый formatter требует
форматирования, отделить/обосновать mechanical diff от поведения; локали/
подсистемы/бизнес-логика не переписываются. Workflow изменения только после
явного назначения с сохранением VDS/forks/timeouts/tmpfs/random ports.

## Проверки и результат

Матрица baseline/final pins/advisory/preconditions/fix/deferred, runtime vs
dev/build, compatibility pytest-asyncio/plugins/hooks. Полный PostgreSQL/Redis
CI, Ruff/Black/mypy, frontend tests/build, handoff validate/INDEX, локальные
ссылки/diff check. Session и submit после зелёного CI, отдельный status commit,
проверить его SHA и вернуть PR архитектору. Производственные данные/services,
эксплуатационные/нагрузочные сценарии, схема/миграции/deploy не поручены.
Known aiohttp exception/TASK-0143 не скрывать и не снимать вне её gate.
