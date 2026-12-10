---
id: TASK-0141
title: WebApp: восстановить ESLint gate
status: done
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0134, TASK-0140]
branch: task/0141-webapp-eslint-gate
owner: codex
session: docs/sessions/2026-12-10_task-0141-eslint-gate.md
pr: https://github.com/nmetluk/whois-watcher/pull/100
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/99
validated_head_sha: 2ade94346dc33cf06153bb36a84a3bd9a26f754b
merge_commit: 168ee19b1c5e58034f121fbdf7a967a0cbc7ebbd
---

# TASK-0141 — WebApp: восстановить ESLint gate

**Severity:** low. **Основание:** [F07 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

npm run lint сейчас завершается с 31 errors/13 warnings; CI WebApp job
запускает только test/build. Зелёный CI не доказывает frontend lint.

Разобрать типизацию/hooks/current ESLint errors без глобального отключения
правил, добавить npm run lint в существующий WebApp CI. Сохранить tests/build,
VDS routing/fork policy/permissions/timeouts. Не расширять до UX redesign;
исправления hooks должны сохранять current-state/late/unmount поведение.

## Проверки и DoD

npm run lint/test/build зелёные; App regression для затронутых hooks и
реальные RU/EN. Полный CI точного head и status commit; не снижать проверки
и не заменять rule failures blanket eslint-disable.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Назначение после TASK-0140 — 2026-12-10

Единственное назначение — [Issue #99](https://github.com/nmetluk/whois-watcher/issues/99).
TASK-0140 принят в PR #98, merge `bfb589ec92750b6930388c495200591fbdf7958b`.
Fresh clean main/hooks/frozen dependencies/CLI claim --owner codex; отдельная
ветка task/0141-webapp-eslint-gate, один PR. Старую ветку140/чужие checkout
сохранить. Другие задачи не брать; dependencies0134/0140 должны быть done.

### Свежий baseline и scope

На продукте после140 локально npm run lint -- --format json: exit1,
31 errors/15 warnings. Исторический аудит31/13 не текущий baseline. Findings:

| Rule | Количество |
|---|---:|
| @typescript-eslint/no-explicit-any | 7 |
| @typescript-eslint/no-unused-vars | 2 |
| react-hooks/immutability | 1 |
| react-hooks/refs | 3 |
| react-hooks/set-state-in-effect | 13 |
| react-hooks/exhaustive-deps | 15 warnings |
| no-control-regex | 1 |
| no-empty | 4 |

Затронуты App/App tests, DomainGroupsPanel/DomainSettingsPanel, portfolio-contract,
telegram/useRead, Alerts/Calendar/Domain/Groups/Import/List/More/Settings/Wishlist
screens. Сверить актуальный baseline после claim, не ограничивать lint старым
списком/не заменять реальный вывод ожидаемым числом.

- Исправить типизацию/реальные hooks findings и привести lint к0 errors/0
  warnings. Сохранить текущие rules/severity и весь текущий source/test lint
  scope. Без --quiet, новых глобальных ignores/blanket disable/снижения severity
  или warning budget. Точечное исключение возможно только для конкретного
  обоснованного intentional pattern с explanation/regression в session/PR,
  не массовая замена правил. Не ослаблять DTO/control-character validation.
- Hooks refactor сохраняет current state и async sequencing: saved RU/EN,
  loading/error/empty/pending/retry, form/File/query/page/group/sort/scroll,
  card/back/add/remove и late/unmount/cancellation guards. Нельзя просто
  удалить dependencies, отключить StrictMode/tests или убрать нужный reset
  ради зелёного lint; сохранить фактическое поведение пользовательских flows.
- CI: обязательный npm run lint в существующем WebApp job, zero warnings
  (--max-warnings=0 в script либо invocation). npm test/build/icon check
  сохранить, не переименовывать required check/не ломать VDS vs fork routing,
  permissions/timeouts/concurrency/random localhost ports/tmpfs. Изменения
  workflow явно назначены этой задачей; обычный авторизованный git push без
  смены secrets/credentials/runner policy. Если есть реальный transport block,
  зафиксировать точную ошибку, не обходить проверку удалением lint или tests.
- Package scripts/config можно менять в пределах lint gate, но существующая
  frozen связка уже запускает ESLint. Dependency/lockfile security refresh не
  назначен: Node dev residuals сохранены отдельно в open/unassigned TASK-0145.
  Не объявлять npm audit безопасным/нулевым на основании lint0; новых пакетов
  для подавления findings не добавлять. Python0144/override0143 не трогать.
- Backend/schema/migrations/ADR047/import SQL/UX redesign/assets/fonts и новый
  функционал не назначены. Если исправление требует архитектурного расширения,
  точный вопрос в Issue до такой правки, не молчаливый rewrite экранов.

### Проверки и результат

Fresh baseline/after lint rules+counts в session, npm run lint с zero warning
budget, все frontend tests/build/icon check и meaningful App/component tests
реально затронутых hooks через настоящие locales/fetch boundaries. Сохранить
existing portfolio runtime reader/DENIC/CSV/ownership/add/settings/groups/
Wishlist/rate/commit_unknown input+File/paging+scroll/late response regressions.
Не tests, зеркалящие формат/YAML/реализацию, и не browser/Telegram claims без
проверки. Production/внешние/нагрузочные/Telegram-network probes не нужны.

Полный backend/frontend CI на настоящих PostgreSQL/Redis/migrations, Ruff/
Black/mypy/handoff/ссылки/diff/hooks. Session + PR/Issue evidence; после code
CI — non-draft/CLI submit, отдельный status commit, полный CI конечного SHA
и передача архитектору. F07 open до приёмки кода; самостоятельно done/merge/
deploy/production/миграции и следующие задачи не выполнять.
