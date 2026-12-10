# TASK-0144 — Python dev refresh принят, назначена TASK-0145

Дата:2026-12-10. Роль:архитектор. PR #102 / Issue #101.
Принят head `1fc0a151f539df3477d3c5046e6663253375b252`, validated code
`5f32522d5757fb0ad3c1db42e63f75b9f57c579e`.
[Review](https://github.com/nmetluk/whois-watcher/pull/102#pullrequestreview-6287895926),
merge `88389d8f3e7adc14bb636242f02c286ace1a00b5` подтверждён GitHub и CLI done.
Match-head merge, product/production не обновлялись этим tooling change.

Проверены первичные advisories/ranges/ecosystem и prerequisites, без PoC:
[Black cache floor26.3.1](https://github.com/psf/black/security/advisories/GHSA-3936-cmfr-pm3m),
[Black Action floor26.3.0](https://github.com/psf/black/security/advisories/GHSA-v53h-f6m7-xcgm),
[Action affected26.9/26.10, fixed26.10.1](https://github.com/psf/black/security/advisories/GHSA-cg8m-r9f2-5wm2),
[pytest floor9.0.3](https://github.com/advisories/GHSA-6w46-j5rx-g56g).
Feed ranges/duplicates не приравнены primary reachability/инцидентам. PyPI JSON
выбранных5dev versions подтверждает non-yanked/Python engines/pytest constraints.

[Upstream AnyIO1271](https://github.com/agronholm/anyio/issues/1271) подтверждает
CallSpec2 strict startup warning pytest9.2. Выбор patched9.1.1<9.2 обоснован
с сохранением runtime AnyIO4.14.2; ни warnings/plugin disable, ни runtime bump.
Новая conditional TASK-0147 сохраняет последующее снятие cap отдельным scoped
планом, не назначена сейчас и не блокирует future audit146.

Независимо через uv export сравнены universal runtime requirements/markers:
идентичны. Lock changed5dev+added pytokens и project dev metadata; прямые runtime
constraints не менялись. Inventory JSON: наобоих interpreters full91/6raw/4GHSA
→92/0known, runtime60/0→60/0, без ignores. Build-system/hooks не приписан project
audit0. Это current known-feed scope, не отсутствие любых рисков. uv pip check
самостоятельно дал ровно1known aiogram→aiohttp mismatch143, graph не supported.

Четыре изменённых Python файла AST dump identical без attributes, включая
SQL literals/revision IDs обеих existing migrations. SVG/TASK0090 строго
old bytes+один final newline. Formatter-only commit отделён, line100/target
py311+py312, Ruff/rules/excludes/Node/workflows/auth/rate/schema semantics прежние.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48638352548)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48638352388)
подтверждены API/логами:2123 backend passed (362.90s),380 frontend/lint0/build/
icon/PG/Redis/migrations/Ruff/Black327/mypy success. Nonfatal cache annotation
не скрыта; install/lint/test/build выполнены успешно. Независимо frozen3.12
process-wide -Werror CallSpec2 import без warning,122 targeted auth/transport/
mutation/domain/handoff tests; изолированный frozen3.11 strict auth15 passed.
Full local PG+Redis2123 наобоих interpreters/first signed/cov6 документированы
исполнителем, здесь real DB/Redis не повторял. Validate143/diff чистые.

Назначена только TASK-0145 / Issue #103: fresh npm full/omit-dev/primary matrix,
patched compatible dev graph/Node22 CI/React+browser contracts, frozen npm ci/
lint0/380+tests/build/full code+status CI. Local reviewer Node26 не подменяет
Node22 engine support. Runtime/unsupported peer/override/Node minimum changes
сначала precise Issue question; source/UI behavior/ADR047/Python guards сохраняются.

После145 — отдельный audit146 новой сессией; сейчас open/unassigned. Conditional
143/147/план19рекомендаций/общий0129 сохранены. Production/deploy/миграции не
выполнялись и не поручены; будущий production требует отдельного поручения и
свежего verified pg_dump. Закрытие Python dev не означает closure Node risks.
