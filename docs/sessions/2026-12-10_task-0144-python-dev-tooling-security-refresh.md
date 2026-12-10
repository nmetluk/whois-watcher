# TASK-0144 — Python dev tooling security refresh

2026-12-10, Codex. [Issue101](https://github.com/nmetluk/whois-watcher/issues/101).
Чистая отдельная копия от main `f2a9fb560ecf7d8c4005b38615e5a75c4ec2a5a8`,
ветка `task/0144-python-dev-tooling-security-refresh`; CLI claim --owner codex
опубликован `cd10c5f`. AGENTS/CLAUDE/handoff contract/ACTIVE/STATE/task/EXECUTOR,
Issue101 и приёмка141 прочитаны. Frozen dependencies/hooks установлены; старую
ветку141 и чужие checkout сохранил. Другие задачи не брал.

## Frozen baseline / final inventory

[Санитизированный package/record/alias inventory](2026-12-10_task-0144-python-tooling-inventory.json).
Дата проверки2026-12-10, uv0.11.16, отдельный pip-audit2.10.1, Python3.11.15 и
3.12.13. Не installed environment как единственный источник: requirements
получены `uv export --frozen --no-emit-project --no-hashes`, runtime дополнительно
`--no-dev`; audit `--no-deps --disable-pip -r export.txt -f json`. Auditor запущен
изолированно выбранным interpreter, с native macOS markers, без ignores/PoC.
Универсальные runtime requirement pins+markers before/after идентичны.

| Scope, на каждой Python версии | Baseline packages / raw / unique GHSA | Final packages / raw / unique GHSA |
|---|---|---|
| Full с dev | 91 / 6 / 4 | 92 / 0 / 0 |
| Runtime no-dev | 60 / 0 / 0 | 60 / 0 / 0 |

Full minus runtime — dev-only packages/transitive graph (31→32); added pytokens.
Installed editable project добавляет ещё1 distribution:92→93. Повторные записи
одного PYSEC/GHSA не отдельные incidents. Fresh результаты совпали с историческим
числом6raw/4GHSA, но получены заново, не приняты из отчёта0135.

Runtime/build/dev разделены: Black/pytest/plugins — dev, не image runtime.
Изолированный build requirement `hatchling` не менялся и не входит в эти frozen
runtime/full exports; ему не приписывается audit0. Hook environments также
отдельны от project export; Black hook согласован26.12.0, all-files проверен.
Known Node dev residuals остаются TASK-0145, это не npm security assessment.

### Primary advisory matrix и applicability

| Package / raw→unique | Primary affected / fixed | Prerequisite и решение |
|---|---|---|
| Black24.10,2 одинаковых PYSEC-2026-2121→1GHSA | [GHSA-3936-cmfr-pm3m](https://github.com/psf/black/security/advisories/GHSA-3936-cmfr-pm3m): primary<26.3.1 /26.3.1, high | Cache filename зависит от attacker-controlled python-cell-magics. Checked-in args/config это не задают, но PR может менять formatter config; не объявляется принципиально unreachable. Dev/CI risk, не runtime incident. Version fix26.12.0. |
| Black24.10,1PYSEC→1GHSA | [GHSA-v53h-f6m7-xcgm](https://github.com/psf/black/security/advisories/GHSA-v53h-f6m7-xcgm): GitHub Actions<26.3.0 /26.3.0, high | Upstream psf/black Action+use_pyproject/untrusted version. Наш CI запускает uv CLI/pre-commit, не этот action. PyPI feed maps pip package; primary ecosystem отличается. Не ignored; tooling version обновлена. |
| Black24.10,1CVE→1GHSA | [GHSA-cg8m-r9f2-5wm2](https://github.com/psf/black/security/advisories/GHSA-cg8m-r9f2-5wm2): primary26.9.0/26.10.0 /26.10.1, high | Upstream Action required-version/use_pyproject. Primary exact affected versions уже, чем feed mapping baseline24.10. Не выдаётся за reachable CLI vulnerability. Обновлено26.12.0, final feed record исчез. |
| pytest8.4.2,2 одинаковых PYSEC-2026-1845→1GHSA | [GHSA-6w46-j5rx-g56g](https://github.com/advisories/GHSA-6w46-j5rx-g56g):<9.0.3 /9.0.3, moderate | UNIX local filesystem/tmpdir conditions, dev runner. Не production incident, не проверялось эксплуатацией. Обновлено9.1.1≥fixed floor. |

Raw entries/aliases/fix_versions сохранены в inventory; claims applicability
основаны на primary descriptions, checked-in workflow/config/source, без PoC,
нагрузки, Telegram/production/external-system probes. Audit0 — known feed records
на этой дате, не отсутствие любых рисков. Неразрешённых security records в этих
двух exports не осталось; expected metadata exception143 сохраняется отдельно.

## Выбор версий / resolver / compatibility

До изменения checkout опубликован
[before/after metadata/resolver plan](https://github.com/nmetluk/whois-watcher/issues/101#issuecomment-7598588343).
Scratch resolver поменял только5 dev packages и добавил pytokens0.4.1;
реальные runtime pins/aiogram-Redis-ARQ/единственный aiohttp override сохранены.
Новые major bounds обоснованы разрешённым task scope, не advisory ignores.

| Tool | Baseline | Final bound / lock | Evidence / compatibility |
|---|---|---|---|
| Black |24.10.0, hook24.4.2|>=26.12,<27 /26.12.0, hook26.12.0|[Release](https://black.readthedocs.io/en/stable/change_log.html), [metadata](https://pypi.org/pypi/black/26.12.0/json): Python>=3.11, non-yanked stable; latest stable/supported Black, содержит fixes. |
| pytest |8.4.2|>=9.1.1,<9.2 /9.1.1|[Release](https://doc.pytest.org/en/stable/announce/release-9.1.1.html), [metadata](https://pypi.org/pypi/pytest/9.1.1/json), fixed tmpdir floor9.0.3; latest compatible patched9.x candidate для неизменённого AnyIO, не latest upstream9.2. |
| pytest-asyncio |0.23.8|>=1.5,<2 /1.5.0|Old metadata pytest<9 конфликтует с security floor. [New metadata](https://pypi.org/pypi/pytest-asyncio/1.5.0/json): pytest>=8.4/Python>=3.10; [migration](https://pytest-asyncio.readthedocs.io/en/stable/how-to-guides/migrate_from_0_23.html). |
| pytest-cov |4.1.0|>=7.1,<8 /7.1.0|[Metadata](https://pypi.org/pypi/pytest-cov/7.1.0/json): pytest>=7/coverage>=7.10.6. Existing coverage7.14 unchanged; current stable plugin, bounded --cov smoke. |
| pytest-docker |3.2.5|>=3.2.6,<4 /3.2.6|[Metadata](https://pypi.org/pypi/pytest-docker/3.2.6/json): pytest>=6.2,<10, current stable patch; existing service fixtures preserved. |
| Ruff / hook lint+format |0.3.7 /v0.4.10|не менялись|Black/Ruff convergence решена AST-neutral trailing comma. No rule/severity/ignore changes. |
| mypy/pre-commit/coverage |1.20.2/3.8.0/7.14.0|не менялись|Frozen installs/types/all-files hooks compatibility. |

### Отклонённый pytest9.2 candidate — warnings не скрыты

Initial latest-stable candidate pytest9.2.0 не проходит startup: frozen
AnyIO4.14.2 autoloaded pytest plugin импортирует private CallSpec2 и получает
PytestRemovedIn10Warning под прежним filterwarnings=error. Первичный
[upstream issue1271](https://github.com/agronholm/anyio/issues/1271) описывает этот
точный gate. AnyIO является shared runtime dependency: не обновлял его или
новые typing-extensions requirements ради dev migration, не отключал plugin.

Выбран pytest9.1.1; direct CallSpec2 import под process-wide `python -W error`
не выдаёт warning. Затем такой же process-wide startup прошёл collect2123,
first-signed standalone/mounted и full suites. Это не warning suppression через
порядок применения pytest config. <9.2 — явная compatibility граница до отдельной
runtime migration, не security downgrade ниже9.0.3. Latest9.2 не назван compatible.
Промежуточный Issue comment ошибочно назвал AnyIO4.14.0; фактически4.14.2,
уточнение опубликовано в последующем evidence, inventory содержит точный pin.

У pytest-asyncio явно заданы function fixture/test loop scopes по прежней
семантике suite. Нет custom event_loop overrides/async session-scope fixtures;
другие fixture/test adaptations не понадобились. minversion=9.1.1 согласован.
Strict warnings/markers/config/auto asyncio, все tests/assertions/plugins
сохранены. Новые tests не добавлялись, прежние не удалялись/не skipped.

`uv pip check` обеих версий: ровно1expected mismatch before/after —
aiogram3.22.0 requires aiohttp>=3.9,<3.13, installed3.14.5. TASK-0143 сохраняется;
не весь graph upstream-supported. Новых mismatches нет. Redis5.2.1/ARQ0.28.0,
все runtime direct/transitive pins/overrides неизменны.

## Mechanical commit и границы

Dev config/pins/hook commit `b10c809` отделён от formatter-only `b4d1fdd`.
В formatter commit4 Python файла: repository whois_intents, health logging test
и2 existing migrations. AST dump before/after идентичен без attributes, включая
SQL literals/revision IDs. Нет новой migration/DDL/semantic schema changes.
Trailing comma удерживает Black26 и прежний Ruff в общей stable форме nested
multiline SQL call, без новых excludes/fmt skips. line100/target py311+py312 прежние.
Known EOF drifts logomark.svg/TASK0090 — строго original bytes +один newline;
геометрия/графика/чужие status fields не менялись.

Backend business/API/auth/HMAC/TTL/CORS/ADR047/import SQL/rate/ownership, Node
lock/deps/source/ESLint gate, VDS/fork routing/permissions/timeouts/concurrency/
random ports/tmpfs не изменялись. Локальные migrations — существующий baseline
head на своей временной PostgreSQL/Redis, не production/schema rollout.

## Проверки и передача

Frozen Python3.11.15/3.12.13 installs успешны. На3.12 full process-wide strict
suite с настоящими PostgreSQL16/Redis7: **2123 passed**, first signed отдельным
fresh process: **2 passed**. На3.11 fresh signed: **2 passed**, full strict PG/Redis suite: **2123 passed**.
pytest-cov7.1/coverage7.14 bounded smoke: **6 passed** с --cov, без изменения
coverage policy/thresholds. Existing transport/FSM/ARQ/outbox/
import/auth/rate/ownership/CSV/DENIC/51–52callbacks/handoff assertions сохранены.

Frontend **lint0 / 380 tests / build/tsc/icon check** зелёные. Ruff/Black327,
mypy189, validate143, all-files hooks, links/diff проходят. Полный code CI,
CLI submit/отдельный status commit/full final-SHA CI evidence закрепляются ниже
перед передачей архитектору. Это review, не самостоятельные merge/done/deploy.
Production/external/load/Telegram-network probes не выполнялись; другие задачи,
Node145/комплексный audit146/conditional143 не брались. Архитектурных вопросов,
требующих изменить runtime/schema/product scope, не осталось.

[PR #102](https://github.com/nmetluk/whois-watcher/pull/102);
[compatibility decision/results](https://github.com/nmetluk/whois-watcher/issues/101#issuecomment-7598797070).
Собственные loopback PostgreSQL/Redis остановлены после обеих full suites;
проверялись только synthetic данные и существующие dev migrations.

## Published code CI и submit

Code/validated head `5f32522d5757fb0ad3c1db42e63f75b9f57c579e`:
[full CI success](https://github.com/nmetluk/whois-watcher/actions/runs/48636096075)
— **2123 backend /380 frontend**, Ruff/Black/mypy, lint0/tsc/build/icon check и
реальные PostgreSQL/Redis/migration gates.
[Handoff success](https://github.com/nmetluk/whois-watcher/actions/runs/48636095972).
[Issue full evidence](https://github.com/nmetluk/whois-watcher/issues/101#issuecomment-7598926258).
PR102 non-draft. Canonical CLI submit проверил code SHA и записал
validated_head_sha/in_review. Отдельный status/evidence commit сохраняет эту
привязку; полный CI его конечного SHA проверяется отдельно, затем результат
публикуется в PR/Issue и передаётся архитектору. Submit не повторяется ради
SHA коммита статуса. Самостоятельных merge/done/deploy/следующих задач нет.
