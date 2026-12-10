# Приёмка TASK-0139 и назначение TASK-0142

Дата:2026-12-10. Роль:архитектор. PR #92 / Issue #91.
Принят final head `f148a3edc6ff788acdb8d50568a1d5d32d26485b`,
validated code `a7f45d46410b7740e049fcaa14b405ee0f3105de`.
[Повторное review](https://github.com/nmetluk/whois-watcher/pull/92#pullrequestreview-6280239287).
Блокирующих замечаний в scope не осталось.

P2 исправлен одной заменой nonempty→str для SSL issuer с сохранением
missing/null/wrong-type guards. Настоящий offline DER parser→SSLCache→
standalone/mounted HTTP producers→shared JSON→actual frontend fetch test
принимает whitespace issuer, контроль отличается только issuer. Parser/
cache/wire API не менялись. P3: четыре независимых missing Wishlist field
cases имеют positive wish control/правильный envelope/query; mutation
evidence подтверждает отказ именно по выбранному guard. Query/mode tests
отдельны. Остальной reviewed runtime portfolio/state/legacy-mode scope
не менялся; предыдущий обзор source/fixtures/App tests остаётся применимым.

Независимо локально повторены2 canonical HTTP producer tests, все277
frontend tests и build — зелёные. [CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48549207232)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48549207240)
подтверждены checks/логами:1926 backend,277 frontend, PostgreSQL/Redis,
Ruff/Black/mypy/build success. Локальный полный PostgreSQL/Redis suite и
реальный Telegram/production smoke архитектором не заявляются.

PR слит с --match-head-commit, merge
`9c797263b3dd3be283e5b975693388fae6c1bd2e`. Fast-forward main и CLI done
подтвердили настоящий merge, записали status/merge_commit/INDEX. Issue #91
закрывается после публикации состояния. F05 закрыт в коде main; production
deploy/миграций/чтения production данных не было.

Следующее единственное назначение:
[TASK-0142 / Issue #93](https://github.com/nmetluk/whois-watcher/issues/93).
Прочитаны ADR043, все текущие API routes, CORS/auth/typed dependencies,
root Redis lifecycle, bot limiter (не меняется), Limits, requestResponse
и UI error paths. Ранее утверждённые budgets сохранены. Уточнены read/HEAD/
export и write/narrow route accounting, fixed TTL windows от admitted
request, атомарное multi-budget admission/TTL/Retry-After,503fail-closed
до body/business SQL, auth-before-limiter, borrowed Redis ownership/DI.
У Lua нельзя предполагать rollback runtime errors: все inputs/state читаются
и валидируются до записей. Redis/network ambiguity не запускает бизнес
handler/компенсацию/автоматический replay. Возможная потеря Redis counters
не объявляется durable guarantee; outbox0138 отдельно.

Frontend сохраняет machine codes/status/Retry-After и представляет rate
ошибки RU/EN в существующих error states без потери input/File/query/state
и обхода generation guards. Нет автоматического повторения mutations.
Все consumers generic errors нужно сверить, не ограничиваться переводом
Error.message, который screen отбрасывает. CORS допускает только expose
Retry-After по прежнему origin; HMAC/TTL/origins/credentials неизменны.
Small-budget real Redis/signed factory/fetch/UI gates без нагрузки/внешних
проверок; новые Limits/ADR/docs входят в исполнительский PR.

Clean актуальный main/hooks/new claim/branch/PR, новый session, code CI→
submit→отдельный status commit→CI конечного SHA→review. Locks/override/
RequestKey/auth/bulk/portfolio/VDS/schema/assets сохраняются. F01/F02/F03/
F05 закрыты в main, F04/F06/F07/F08 open; очередь после142:138→140→141→144.
TASK-0143/0144 и план19рекомендаций/общий0129 сохранены. Production/deploy/
миграции/self-merge и следующие задачи не назначены.
