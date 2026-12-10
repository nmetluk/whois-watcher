# Приёмка TASK-0136 и назначение TASK-0139

Дата:2026-12-10. Роль:архитектор. PR #90 / Issue #89.
Принят final head `df7fb2b062c71ed3ae10b51ab92a8f26dd444144`,
validated code `2bcbaff512d4ebca65b78c200884fac6e7001f56`.
[Повторное review](https://github.com/nmetluk/whois-watcher/pull/90#pullrequestreview-6278802344).
Блокирующих замечаний в scope не осталось.

Исходный bulk count и transaction scope рассмотрены в первом review.
Предыдущий P2 active app Limits закрыт: request.config_dict/WEBAPP_LIMITS,
lazy global fallback только при отсутствии config. Четыре HTTP regressions
проверяют standalone/mounted public factories в обоих направлениях cap1/200,
no business session/SQL/audit при413 и отсутствие eager fallback. Пятый
case проверяет app без config. Fixture создаёт реальные Limits до factory;
старый raw cap до dedup и cancellation guard сохранены. За пределами reader
service/repository/client/count/transaction семантика не менялась.

Независимо локально повторены37 backend bulk/ID и7 frontend fetch-boundary
tests — зелёные. [CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48533520145)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48533520650)
подтверждены checks/логами:1924 backend и153 frontend, PostgreSQL/Redis,
Ruff/Black/mypy/build success. Real PostgreSQL actual counts/ownership/
duplicates/repeat/empty/concurrency/bounded queries/rollback/audit tests
PASSED. Локальный полный PostgreSQL/Redis suite архитектором не повторялся.
Locks/override/RequestKey/auth/HMAC/TTL/CORS/workflow/VDS/schema сохранены.

PR слит с --match-head-commit, merge
`604ce32f3fe3cea81da92781c1c510c7bbe61a23`. Fast-forward main и CLI done
подтвердили настоящий merge, записали status/merge_commit/INDEX. Issue #89
закрывается после публикации состояния. F02 закрыт в коде main, а не в
production; deploy/миграций/чтения production данных не было.

Следующее единственное назначение:
[TASK-0139 / Issue #91](https://github.com/nmetluk/whois-watcher/issues/91).
Прочитаны настоящий portfolio/wishlist handler, producers, PortfolioQuery,
fetchPortfolio, ListScreen/App и общие domain/read types. Уточнены strict
runtime page/item/query validation из unknown до state updates, явные
tracked/Wishlist union DTO и fetch/App error/retry guards. Особый legacy
portfolio wish без group не возвращает filter/sort/q; только для него
разрешено отсутствие echo с честной metadata из запроса. Для tracked и
wish+group echo обязателен. Wire API не меняется. Cache null, DENIC unknown,
negative IDs, display-date vs ISO differences, past-last page correction,
request state/back/scroll/late guards сохраняются. Реальные producer/HTTP
fixtures должны защитить совместимость frontend reader с backend DTO.

Clean актуальный main/hooks/new claim/branch/PR, новый session, code CI →
submit → отдельный status commit → CI конечного SHA → review. Runtime/
locks/override/RequestKey/auth/bulk/VDS/schema не меняются. F01/F02/F03
закрыты в main, F04–F08 open; очередь после139:142→138→140→141→144.
TASK-0143/0144 и план19рекомендаций/общий0129 сохранены. Только обычные
synthetic локальные tests, без production/external/нагрузочных сценариев,
миграций/deploy. Самостоятельный merge и следующие задачи не назначены.
