---
id: TASK-0144
title: Python dev tooling: security refresh и compatibility
status: done
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0135, TASK-0141]
branch: task/0144-python-dev-tooling-security-refresh
owner: codex
session: docs/sessions/2026-12-10_task-0144-python-dev-tooling-security-refresh.md
pr: https://github.com/nmetluk/whois-watcher/pull/102
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/101
validated_head_sha: 5f32522d5757fb0ad3c1db42e63f75b9f57c579e
merge_commit: 88389d8f3e7adc14bb636242f02c286ace1a00b5
---

# TASK-0144 — Python dev tooling security refresh

## Основание и границы

В TASK-0135 Python runtime audit стал0known records, но final full export
сохранил Black24.10/pytest8.4.2:6raw/4GHSA. Матрица и первичные ссылки —
`docs/sessions/2026-12-10_task-0135-dependency-triage.md`, раздел Python dev-only
residuals. Это tooling inventory, не доказанные production incidents;
условия применимости и тяжесть требуют актуального review. Записи deferred,
не ignored и не признаны безопасными.

Отдельный follow-up сохраняет этот долг после runtime приёмки. 2026-12-10
назначен после TASK-0141 / PR #100, merge168ee19: [Issue #101](https://github.com/nmetluk/whois-watcher/issues/101).
Актуальный main/hooks/CLI claim --owner codex, новая ветка
`task/0144-python-dev-tooling-security-refresh`, один PR. Старую ветку141/чужие
checkout сохранить, другие задачи не брать.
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


## Конкретное назначение — 2026-12-10

TASK-0141 принят: merge `168ee19b1c5e58034f121fbdf7a967a0cbc7ebbd`, lint0 и
2123backend/380frontend/3VDS checks зелёные. Dependencies0135/0141 должны быть
реально done до claim. Единственное назначение — эта144/Issue101; 145/146
остаются open/unassigned, conditional143 не брать.

### Baseline и разрешённые изменения

- Current lock при постановке: Black24.10.0, pytest8.4.2, pytest-asyncio0.23.8,
  pytest-cov4.1.0, pytest-docker3.2.5, Ruff0.3.7. pyproject constraints:
  Black<26/pytest<9/pytest-asyncio<0.30/pytest-cov<7. Это наблюдение lock/config,
  не рекомендация оставить эти версии и не fresh advisory assessment.
- В начале получить свежий frozen full/dev и runtime export/audit на3.11/3.12,
  dedup records vs advisory IDs, primary GHSA/upstream release/metadata и
  prerequisites/reachability для каждого остатка. Исторические6raw/4GHSA
  не выдавать за текущие цифры или production incidents. Не запускать PoC,
  эксплуатационные/внешние/нагрузочные проверки; ordinary source/metadata/
  small synthetic compatibility tests достаточны.
- Подобрать patched stable supported Black/pytest и необходимые связанные
  pytest-asyncio/cov/docker/plugins/hooks. **Обоснованные изменения именно dev
  major bounds разрешены этим назначением**, если нужны для подтверждённого
  fix и сохраняют Python3.11/3.12. До изменения показать before/after resolver/
  metadata в session/Issue; рутинные dev upgrades не требуют нового разрешения
  самого решения обновить. Не угадывать версии/не подменять отсутствие fix
  advisory ignore. Если patched supported решения нет — честный scoped вопрос.
- Разрешены pyproject dev constraints/uv.lock, согласованный Black pre-commit
  pin и необходимые test-fixture/plugin compatibility changes. Runtime export/
  pins/aiogram Redis ARQ graph и единственное aiohttp override сохраняются;
  новые shared runtime changes/overrides/product/schema scope сначала вынести
  точным вопросом в Issue. Независимую dev triage продолжать при таком вопросе.
- pip check на3.11/3.12 честно сохраняет известный aiogram→aiohttp mismatch143,
  не называть весь graph upstream-supported. Новые mismatches не скрывать.
  Node lock/deps/ESLint/фронтенд source не менять, dev Node residuals —145.
- Formatter-only diff отделить отдельным коммитом от fixtures/поведения;
  line100/target py311+py312, типизацию/async/repository/locales/CLI semantics
  сохранить. All-files hooks выполнить. Известный EOF drift logomark.svg и
  TASK-0090 допустимо исправить только конечным newline в mechanical commit,
  если hook этого требует: никакой графики/геометрии/шрифтов/чужих status fields.
  Не исключать файлы из formatter/check ради зелёного CI.
- CI compatibility changes только необходимые новым dev tools, с прежними
  VDS/fork routing/permissions/timeouts/concurrency/random ports/tmpfs, full
  tests/build и новым lint0. Не отключать strict warnings, тесты, plugins или
  Rules ради обновления; при реальном blocker показать точный failing gate.

### Проверки и результат

Fresh baseline/final matrix: exact interpreter/dev/runtime pins, raw/dedup
advisories/primary sources/affected-fix-preconditions/reachability/resolved/
deferred, expected metadata exception отдельно. Frozen installs на3.11/3.12,
полный backend suite с настоящими PostgreSQL/Redis наобоих interpreters и
существующие migration/transport/FSM/ARQ/outbox/import/auth/rate/ownership/CSV/
DENIC/51–52callbacks/handoff guards. Fresh-process first signed strict-warnings
standalone/mounted наобоих версиях обязательны после смены test runtime.
Ruff/Black/mypy/pre-commit all-files, frontend lint0/380+ tests/build/icon check
и полный CI точного code и status SHA. Если suite count меняется, объяснить
реальные добавленные tests; удаление/skip старых проверок не способ migration.

Новые session/PR description/Issue evidence; green code CI→non-draft/CLI submit
→отдельный status commit→full final-SHA CI→архитектурное review. Сохранять
product/API/DB semantics и текущие guards; никаких migrations/production/
Telegram/external/load/deploy/self-merge/done/следующих задач. Реальный future
production всё равно потребует отдельного поручения и свежего verified pg_dump.
