---
id: TASK-0135
title: Runtime dependencies: security refresh и transport review
status: claimed
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134]
branch: task/0135-runtime-dependencies-transport-caps
owner: codex
session: ""
pr: ""
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/85
---

# TASK-0135 — Runtime dependencies: security refresh и transport review

**Severity:** high. **Основание:** [F01 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

Обновить совместимый Python runtime lock после triage текущих advisories;
защитить штатные transport limits, сохранив auth/CORS/TTL. uv.lock фиксирует
уязвимый aiohttp 3.12.15; первичные GHSA-6mq8-rvhq-8wgg и
GHSA-24c4-3p7v-29cm применимы к серверу и BodyPartReader.read_chunk.
Это подтверждённое version/call-path evidence; exploitation не проверялся.

Scope: pyproject/uv.lock, startup aiohttp и bounded upload при необходимости,
соответствующие regression tests. Проверить все runtime advisory packages
из audit отдельно от dev/build graph; не обновлять лишь aiohttp до первого
исторического patched version. Сохранить матрицу advisory/affected/fixed/
reachable/unresolved и объяснить игнорируемые записи. Node tooling graph
также triage, если включается в security refresh; не считать static dist
Vite dev-server. Не выполнять нагрузочные/эксплуатационные демонстрации.

## Проверки и DoD

Обычные auth/root/subapp/upload/parser tests с небольшими synthetic данными;
совместимость aiogram/whoisit/X509/DNS; актуальный pip-audit и npm audit с
разделением runtime/build/dev. Advisory applicability подтверждать первичными
ссылками и кодом. Полный PostgreSQL/Redis CI, тесты/formats/types/build.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Назначение архитектором — 2026-12-10

[Issue #85](https://github.com/nmetluk/whois-watcher/issues/85).

TASK-0134 принят в [PR #84](https://github.com/nmetluk/whois-watcher/pull/84).
Это первая и единственная назначенная задача исправлений. Новый claim из
актуального чистого main, ветка `task/0135-runtime-dependencies-transport-caps`,
один новый PR. Аудиторские сессии и старые task-ветки не продолжать.

### Уточнённый scope

Python runtime security refresh: pyproject.toml/uv.lock и совместимые
минимальные изменения startup/upload/tests только при реальной необходимости.
Обновить прямые и транзитивные runtime зависимости, сначала aiohttp и DNS/X509
пути; менять связанные framework constraints допустимо в пределах сохранения
aiogram 3/async/DI и действующих сервисных контрактов. При необходимости поднять
устаревший upper bound (например cryptography) обосновать совместимость.
Не ограничиваться минимальным историческим patched release: перед выбором
целевой версии сверить текущие первичные advisories/release notes.

Архитектор независимо проверил первичные
[GHSA-6mq8-rvhq-8wgg](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-6mq8-rvhq-8wgg)
(affected <=3.13.2, fixed 3.13.3) и
[GHSA-24c4-3p7v-29cm](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-24c4-3p7v-29cm)
(affected <=3.14.3, fixed 3.14.4). В текущем lock aiohttp 3.12.15;
сервер и BodyPartReader.read_chunk используются. Наличие patched 3.14.4
не означает автоматически отсутствие более новых advisories к моменту работы.
Эти конкретные affected ranges в финальном runtime lock недопустимы.

Проверить весь runtime inventory из аудита, а не только aiohttp. Сохранить
матрицу package/version/advisory/affected/fixed/использование/решение и источники.
Отделить исправленное обновлением, неиспользуемые условия из advisory и
действительно unresolved; число записей audit не равно exploitable incidents.
Не скрывать advisory ignore без объяснения и не обещать нулевой риск.
Неразрешённый reachable high/critical с доступным исправлением — не закрытый
F01; конфликт resolver/отсутствие fix — явный вопрос в Issue/PR с вариантом.
Не откатывать безопасность ради зелёных тестов и не ослаблять проверки.

Node tooling здесь только актуальный inventory/классификация; package-lock,
ESLint/Node/Vite/CI upgrade оставить TASK-0141/отдельному решению. Не смешивать
с TASK-0136…0142, outbox/API rate limits, схемой, миграциями или фичами.
Не менять workflows/VDS routing/tmpfs/random ports/permissions, icon assets,
auth/CORS/initData TTL и release version. Metadata lock должна соответствовать
pyproject; runtime обновление фиксируется явным lock diff, не случайным sync.

### Проверки и обратная передача

- Поддерживаемые Python 3.11 и CI Python 3.12: resolve/install, релевантные
  tests/imports. Не заявлять поддержку 3.14 по случайно выбранной системе.
- Frozen runtime/full inventory + повторный dependency audit; первичные ссылки
  и reachability notes, отдельные runtime/dev/build выводы. Никаких примеров
  эксплуатации, resource-exhaustion tests и внешних/production probes.
- Обычные небольшие auth/root/subapp/upload/parser tests: valid и invalid
  bodies, реальные file/JSON/лимиты/chunked envelope, controlled errors до
  бизнес-записи; новая библиотека не должна менять byte/count/rollback
  контракт и безопасную static/API раздачу. Если startup defaults меняются,
  проверить настоящий root app/subapp и соответствующие клиенты.
- Совместимость aiogram webhook/ARQ DI, proxy/direct WHOIS/PSL offline,
  async DNS, X509 fixtures и SSL invariants, CSV/IDN/parser и database paths.
  Сохранить 0104–0110/auth/ownership/handoff/DENIC/64-byte/Unicode CSV guards.
- Ruff/Black/mypy, unit/integration PostgreSQL/Redis CI, frontend tests/build,
  handoff validate. Добавлять тест только для конкретного изменившегося
  поведения/риска; не дублировать поведение библиотеки массовыми probes.
- Session с baseline/final pins и triage matrix, reproducible frozen commands,
  limitations и результатами. Зелёный CI кода → submit → отдельный status
  commit → все checks конечного SHA → PR архитектору. Самостоятельного merge,
  production/deploy/миграций и следующих задач нет. Только synthetic данные.
