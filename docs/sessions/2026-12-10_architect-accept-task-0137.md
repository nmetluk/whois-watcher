# Приёмка TASK-0137 и назначение TASK-0136

Дата:2026-12-10. Роль:архитектор. PR #88 / Issue #87.
Принят final head `a598d439e63b5bde2a05cb052c26cd2a85985a28`,
validated code `85648b1e1f87181b473b1b3d3e83297364b5693f`.
[Review](https://github.com/nmetluk/whois-watcher/pull/88#pullrequestreview-6277816144).
Блокирующих замечаний в scope задачи не осталось.

Рассмотрены весь source diff, session и новые26 unit/PostgreSQL cases.
Один ASCII/range parser/TypeGuard, group_fields re-exports и repository guards
без изменения сигнатур. Detail/DELETE/subdomain SQL вынесен из handlers,
сохранены scoped queries и DTO/cache parent-vs-original routing. Невалидные
paths/JSON не выполняют business queries; foreign/missing эквивалентны.
Delete False/exception/commit failure не возвращают success. Commit/deletion/
FK membership/foreign tracked/Wishlist/cache invariants подтверждены tests.
F02 action/schema/count/cap/transaction redesign остаётся следующей0136,
bulk processed=0 fallback не исправлен и не объявляется закрытым.

Независимо локально: Python3.12 —296 ID/groups/settings/auth/transport/
portfolio unit tests; Python3.11 —36 ID/auth/transport tests. Локальный полный
PostgreSQL/Redis run/production/mobile проверки архитектором не заявляются.
[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48521156248)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48521156370)
подтверждены checks/логами:1891 backend +146 frontend, Ruff/Black/mypy179,
четыре real PostgreSQL overflow regressions, MAX/ordinary committed deletion/
ownership и repository no-SQL tests PASSED. Прочие guards сохраняются.
Runtime/Node lock/override/RequestKey/auth/HMAC/TTL/CORS/workflow/VDS/schema
не менялись; known metadata exception/TASK-0143 и dev TASK-0144 не скрыты.

PR слит с --match-head-commit, merge
`1d7d6f92c239921f8a47bf3d8e972ebcff4ba693`. Fast-forward main и CLI done
подтвердили настоящий merge, записали status/merge_commit/INDEX. Issue #87
закрывается после публикации состояния. F03 закрывается в коде main,
production этими действиями не обновлён, миграций нет.

Следующее единственное назначение:
[TASK-0136 / Issue #89](https://github.com/nmetluk/whois-watcher/issues/89).
После чтения bulk handler/GroupRepository.attach/audit и frontend helper
уточнены strict payload/actions/IDs/group contract, cap raw list200,
dedup/empty no-op и processed от реальных changed rows. Mixed domain IDs
меняют только собственное подмножество без foreign/missing disclosure;
target group требует ownership. Одна transaction/rollback, bounded batch
queries, controlled errors без SQL leakage, audit после commit, точный
client helper contract без новой UI-фичи. Прежние одиночные group semantics,
FK/caches/Wishlist и все runtime/auth/ID guards сохраняются.

Новый main/claim/ветка/PR, session/submit/final checks. Только synthetic
обычные tests, без production/deploy/schema/queue/rate-policy расширения.
F01/F03 закрыты в main, другие findings open. Очередь после136:
139→142→138→140→141→144, отдельные назначения. TASK-0143 пересматривается
по upstream условиям, TASK-0144 dev tooling сохраняется. Старый план всех19
рекомендаций/TASK-0111…0131/общий0129 не потерян. Документы: handoff validate/
INDEX, локальные links, diff check и hooks.
