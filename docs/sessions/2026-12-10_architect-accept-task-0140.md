# TASK-0140 — принята оптимизация SQL, назначена TASK-0141

Дата: 2026-12-10. Роль: архитектор. PR #98 / Issue #97.
Принят head `03eba2e56e5a55be9472b5c1e2c7b6d63b53d7c4`, validated code
`26bdf3b53545da2d23cf3fe27d099bf8abce8dab`.
[Review](https://github.com/nmetluk/whois-watcher/pull/98#pullrequestreview-6286340215),
merge `bfb589ec92750b6930388c495200591fbdf7958b` подтверждён GitHub и CLI done.
Merge с match-head текущего SHA. F06 закрыт в коде main, production не обновлён.

Прочитаны diff/models interfaces/callers/session и новые PG/typed boundaries.
Shared validation, один owner lock/count, scoped existing/read/actual-created
RETURNING, input-order quota и parent warm/cold policy сохранены. Bounded chunks
и typed bulk stage не создают N SELECT/refresh/count/flush. Каждый actual-created
original получает свой cold I; no coalescing. Вся writer S атомарна, Redis только
через post-commit publisher, ADR047/commit_unknown/cancellation/recovery без изменений.

Recorded fresh baseline после138: cold1/10/20rows9/90/180 SQL→7/7/7 при chunk200.
Real PG query-shape cap4 tests sizes1/3/4→7,5/8→12,9→17: рост по chunks,
не throughput/wall-clock SLA. Проверены205rows/IDs/summary/input order/partial
quota/duplicate-before-limit, concurrent imports+single add, same-parent/IDN,
existing notes/groups/foreign/Wishlist, second-chunk rollback, real unknown
COMMIT/retry/cancellation и actual ARQ Job→consumer SQL receipt.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48620746126)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48620745997)
подтверждены API/логами:2123 backend passed (365.42s),345 frontend, PG/Redis/
migration/lint/types/build success. Локально независимо80 unit/HTTP/mock-boundary
tests прошли, validate141/diff чистые. Новую real PG/Redis suite локально не
повторял, execution проверен по CI. Schema/models/migrations/locks/override/
workflows/VDS/assets/auth/rate policy не изменены; frontend source diff отсутствует.

Следующее назначение — TASK-0141 / Issue #99, ESLint code/hooks и обязательный
lint0 CI с сохранением tests/build/guard behavior. Для постановки независимо
прочитаны текущий ESLint config/package scripts, выполнен npm lint JSON baseline:
exit1,31 errors/15 warnings. Это ожидаемый F07 debt, не провал tests0140.
Rules: no-explicit-any7/no-unused-vars2/immutability1/refs3/set-state-in-effect13/
exhaustive-deps15 warnings/no-control-regex1/no-empty4. Старые31/13 исторические.
Результат не выдаётся за нулевой lint/security inventory.

TASK-0145 создан CLI как отдельный open/unassigned Node dev advisory follow-up
из residual inventory0135. Зависимости0135/0141, claim/fixes пока не назначены;
это сохранение известного долга, не security assessment новых версий. Python
0144/conditional metadata0143/план19рекомендаций/общий0129 сохранены. F07 open.

Назначение141: clean main/hooks/claim/одна ветка/PR, реальные behavior regressions
затронутых hooks/typed validators, не blanket disable/ignore/severity downgrade;
full code CI/submit/status SHA/review. Backend/schema/dependency refresh/UX redesign/
production не назначены. Production/миграции/deploy не выполнялись, отдельное
поручение и fresh verified pg_dump gate будущего production сохраняются.
