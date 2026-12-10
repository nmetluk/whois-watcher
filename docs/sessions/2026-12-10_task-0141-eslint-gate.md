# TASK-0141 — восстановлен WebApp ESLint gate

2026-12-10, Codex. [Issue #99](https://github.com/nmetluk/whois-watcher/issues/99).
Чистая отдельная копия от main `06d4ba9b30eaaf69d8f6fea23e676106a217c804`,
ветка `task/0141-webapp-eslint-gate`; CLI claim --owner codex опубликован
`23f48e0efbc0f7dc89e00d51ff71a57e6717c9ac`. Прочитаны AGENTS/CLAUDE,
handoff contract/ACTIVE/STATE/task/EXECUTOR, Issue99 и приёмка140.
Frozen Python3.12/Node lock dependencies и обязательные hooks установлены.
Прежняя ветка140 и чужие checkout сохранены. F07 open до приёмки кода.

## Свежий baseline → результат

После claim выполнен настоящий `npm run lint -- --format json` на исходном
коде: exit1, **31 errors / 15 warnings**, не исторические31/13.

| Rule | Before | After |
|---|---:|---:|
| @typescript-eslint/no-explicit-any | 7 errors | 0 |
| @typescript-eslint/no-unused-vars | 2 errors | 0 |
| react-hooks/immutability | 1 error | 0 |
| react-hooks/refs | 3 errors | 0 |
| react-hooks/set-state-in-effect | 13 errors | 0 |
| react-hooks/exhaustive-deps | 15 warnings | 0 |
| no-control-regex | 1 error | 0 |
| no-empty | 4 errors | 0 |

`npm run lint` теперь `eslint . --max-warnings=0`, exit0, **0 errors / 0
warnings**. Весь прежний source/test scope и eslint.config.js неизменны:
нет новых disables/ignores, изменения severity, --quiet или warning budget.
Existing legacy suppressions не расширялись; новые intentional rule exceptions
не понадобились. Dependency/lockfiles не обновлялись. Lint0 не означает audit0:
Node dev residuals остаются отдельной open/unassigned TASK-0145; Python0144 и
conditional override0143 не изменены.

## Изменения и поведение

- Typed navigation stack/targets и test deferred portfolio responses заменяют
  найденные any. Typed detail props используют существующий WebAppDomain,
  необязательные flags/subCount остаются optional. Toast timer принадлежит
  компоненту и очищается на unmount. Scroll ref объявлен до callback, который
  им пользуется; сохранены scroll capture/reset/RAF restore при card→back.
- `useRead`: loading/error/data принадлежат конкретному fetcher+retry revision.
  Effect подписывается на Promise, cleanup локальным флагом отсекает late
  replies/StrictMode/unmount. Loading derived при смене запроса, нет sync state
  reset в effect. Manual retry создаёт новую revision, без automatic replay.
- Portfolio/Wishlist используют этот lifecycle. Matching response callbacks
  (`useEffectEvent`) получают актуальные onLoaded/clear/page correction handlers
  без refs, записываемых при render, и без fetch loop при новой callback identity.
  Сохранены typed wire reader, group404/foreign scoping, query/filter/sort/group/
  page/back/scroll, empty last-page correction. Calendar/Alerts correction — на
  matching completed response; category/page event очищает ownership pending и
  invalidates navigation, cleanup защищает unmount.
- Domain forms/membership/detail/subdomain actions reset по domain identity через
  keyed child. Старый save/reload не переносит pending/error/draft в новый домен.
  Начальное loading задано state initializer; mount-only reads обновляют state в
  Promise callbacks, retry event выставляет loading/reset явно. Mutation pending,
  подтверждённый save/reload, saved RU/EN, false/null inheritance сохранены.
- Cleanup захватывает стабильный объект non-DOM generation ref, затем меняет
  счётчик на актуальном объекте; это не stale captured numeric generation.
  Import File/input/manual retry и generation fencing остаются прежними.
- Python-compatible query strip использует явный codepoint predicate для
  полного прежнего whitespace набора, включая NEL/VT/FF/U+001C…1F, исключая BOM.
  Внутренние control chars сохраняются. DTO validation/SSL whitespace issuer/
  DENIC unknown/Wishlist legacy echo не ослаблены.
- Пустые optional Telegram catches содержат объяснение best-effort поведения
  unsupported/browser clients; network/Telegram tests не заявляются.
- В существующий WebApp CI добавлен обязательный `npm run lint` после npm ci,
  до npm test/build. Required job name, test/build/prebuild icon check, VDS/fork
  routing/permissions/timeouts/concurrency/random ports/tmpfs не изменялись.

## Проверки

- **380 frontend tests** (прежние345 сохранены), production build/tsc/icon check.
- Новые RU/EN App StrictMode → old malformed200 → current query failure/manual
  retry → unmount → поздний reply не подменяет новый view, через реальные
  fetch/API/DTO boundary и настоящие локали.
- Новые RU/EN component tests: старый settings PATCH pending/rejection при смене
  domainId не блокирует/не перезаписывает новый draft; настоящий post-membership
  reload старого domainId не меняет новый checkbox. Реальные fetch/JSON/settings
  readers, без no-op mocked hooks или mock locale.
- Все29 Python whitespace codepoints: strip только по краям, внутренние chars
  и BOM сохраняются. Existing portfolio fixtures/runtime reader tests проходят.
- Existing rate/commit_unknown input+File, add/settings/groups/Wishlist/import/
  CSV, paging/scroll/back/late responses regressions остаются зелёными.
- Frozen Ruff/Black (327 files), mypy strict (189 source files), handoff validate
  (142 tasks) прошли. Links/diff/changed-file hooks и full exact-head CI evidence
  записываются при публикации/submit ниже.

Backend/product SQL/schema/migrations/ADR047/assets/fonts/auth/rate policy/
locks/override не менялись. Локальные Postgres/Redis для этой frontend задачи
не поднимались; полный backend/PG/Redis/migration execution проверяется в CI.
Production/external/load/Telegram-network/mobile probes и deploy не выполнялись.
Архитектурных вопросов или scope departures нет. Один PR, code CI→CLI submit→
отдельный status commit→full final-SHA CI→архитектурное review; не merge/done и
не следующая задача.

## Code CI и submit

[PR #100](https://github.com/nmetluk/whois-watcher/pull/100), code/validated head
`2ade94346dc33cf06153bb36a84a3bd9a26f754b`:
[полный CI success](https://github.com/nmetluk/whois-watcher/actions/runs/48626748264)
— **2123 backend / 380 frontend**, обязательный lint0, tsc/build/icon check,
Ruff/Black/mypy и реальные PostgreSQL/Redis/migration checks.
[Handoff success](https://github.com/nmetluk/whois-watcher/actions/runs/48626748218),
[VDS smoke всех трёх runner success](https://github.com/nmetluk/whois-watcher/actions/runs/48626748053).
[Issue evidence](https://github.com/nmetluk/whois-watcher/issues/99#issuecomment-7597622493).
Links/diff/mandatory changed-file hooks прошли; рабочая ветка опубликована.

PR non-draft, canonical CLI submit проверил code SHA и записал in_review/
validated_head_sha. Отдельный status/evidence commit сохраняет эту привязку;
полный CI его конечного SHA и все дополнительные checks проверяются отдельно,
ссылки/результат публикуются в PR/Issue перед передачей архитектору. Submit не
повторяется ради SHA коммита статуса. F07 остаётся open до приёмки кода;
самостоятельных merge/done/deploy/следующих задач нет.
