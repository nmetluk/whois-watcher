# Приёмка TASK-0142 и назначение фазы1 TASK-0138

Дата:2026-12-10. Роль:архитектор. PR #94 / Issue #93.
Принят final head `b5893cebeaf0b48afec860e24f5352052dae096c`,
validated code `84b8be232af836f8ef435cc53368490b65fe84b3`.
[Review](https://github.com/nmetluk/whois-watcher/pull/94#pullrequestreview-6281235284).
Блокирующих замечаний в scope не найдено.

Рассмотрены backend diff/Lua/wiring/lifecycle, frontend error paths, новые
tests/docs и адаптация прежних fixtures. Admission после прежней auth/user
lookup, до body/business handler; named narrow routes/HEAD/generic classes/
exemptions по task. EVAL валидирует все arguments/types/canonical counters/
TTL до записей, atomic decline не списывает остальные budgets/не продлевает
окно. Fixed TTL, controlled429/503, cancellation/network ambiguity, borrowed
Redis ownership и active Limits/typed DI соответствуют контракту. Silent
production bypass нет; прежние business fixtures явно inject admitted mock,
а signed/real Redis gates проверяют production wiring.

ApiError сохраняет machine status/code/Retry-After; RU/EN presenter в owned
error states сохраняет drafts/File/query/generation/unmount guards/manual
retry, без automatic replay/false success. Другие503/401/validation/import
errors не подменены rate error. Только expose Retry-After добавлен к CORS;
origins/HMAC/TTL/ARQ lifecycle и locks/override/VDS/schema/assets неизменны.
ADR043/.env/docs честно описывают TTL/error/Redis data-loss semantics.

Независимо локально81 rate/bulk/auth/producer backend tests, все337 frontend
tests и build прошли. [Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48559086032)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48559086098)
подтверждены checks/логами:1991 backend,337 frontend, PostgreSQL/Redis,
Ruff/Black/mypy/build success. Real Redis concurrency/atomic decline/TTL/
bad later key/cold script/shared factories/connection failure/recovery cases
PASSED. Локальный реальный Redis/PostgreSQL suite архитектором не повторялся:
redis-server не доступен через PATH, Docker daemon недоступен; эти gates
подтверждены CI. Production/mobile проверки не выполнялись.

PR слит с --match-head-commit, merge
`b73450457fabb8fa5f86d6c4b2a29c4692f24c4c`. Fast-forward main и CLI done
подтвердили настоящий merge, status/merge_commit/INDEX обновлены. Issue #93
закрывается после публикации состояния. F08 закрыт в коде main, а не в
production; deploy/миграций/чтения production данных не было.

Следующее единственное назначение:
[TASK-0138 / Issue #95](https://github.com/nmetluk/whois-watcher/issues/95),
**только фаза1 proposed ADR/schema до product changes**. Целевая durable
intent + eventual at-least-once гарантия уже утверждена. Конкретный schema/
protocol не принят; сначала reviewable ADR047/design/session и один draft
PR, task claimed без submit/in_review/done. После письменного решения
архитектора продолжение той же ветки/PR, без второго claim/PR.

Предварительно прочитаны DomainService/WhoisFacade queue path, WebApp import/
Wishlist и bot download/Wishlist/subdomain/refresh paths, get_session commit
ordering. Фаза1 должна дополнить полный caller inventory: включая download
post-commit fire-and-forget, direct scheduler/refresh exceptions, warm/cold/
duplicate policies, parent/original identity. В предложении нужны concrete
table/constraints/indexes/DI/state/leases/fencing/dedup/actual Job-vs-None/
kept results/recovery/consumer/retention/UX/migration/test decisions. Completion
и Redis data-loss/ack guarantees определяются явно, без exactly-once claims.
API limiter fail-closed до business transaction остаётся отдельным слоем от
publisher failure после будущего durable commit. History0111/perf0140 и
остальные подсистемы не расширять.

Новых models/repositories/publisher/migration/tests/config/experiments до gate
не назначено. Proposed ADR047 не accepted и F04 не закрыт; будущие dev/CI
миграции только после отдельного решения, production всегда с verified backup.
F01/F02/F03/F05/F08 закрыты в main, F04/F06/F07 open; очередь после полной0138:
140→141→144. TASK-0143/0144 и план19рекомендаций/общий0129 сохранены.
