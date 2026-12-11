# TASK-0113 — design gate принят, phase2 разрешена

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. Issue111 / draft PR112.
Reviewed docs SHA `8ef48e64194e2237353e1157965c57f141bf9b06`, inspected main
`106344eeec3d3e5e8ffd62d68f1364f4b2933cee`.
[Review/решение](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6290498508),
[proposal](https://github.com/nmetluk/whois-watcher/blob/8ef48e64194e2237353e1157965c57f141bf9b06/docs/freshness-design.md).
PR не merged, task не done/in_review, новых миграций/DDL не исполнялось.

Прочитаны design/ADR048/session и реальные models/repositories/workers/clients/
facade/schedulers/read consumers. Независимо подтверждено: email update_fail
не сохраняет attempt clock, SSL/email UPDATE-only не пишет первый fail без row;
raw error.message не сохраняет безопасную typed provenance. Existing4success
поля повторно не нужны. Type vocabularies/source/partial result paths сверены.

Приняты все6групп конкретного пакета:5nullable metadata cols/closed CHECK/
no backfill/defaults/tables/indexes; retained-result vs successful snapshot/
negative no_https/partial/DENIC semantics; narrow4writers/repositories/client
incomplete+first-failure/facade origin adapters; tracked-only typed DTO/bounded
own-intent hints; readonly card/RUEN/saved TZ/privacy/explicit bot action boundary;
coordinated writer-read cutover/rollback и metadata-only invalidation перед
re-enable после old-writer period, только dev/CI tests/docs на этой задаче.

Уточнения закреплены review+task: clean legacy available/stale только по known
success+recorded attempt equality+отсутствие failure evidence; ambiguous→unknown,
no observation→never, без code backfill/выдуманных дат. Email fallback только
по предложенному equality/no-error правилу. V1 contradictions не healthy.
Atomic code/time/snapshot/receipt и один completion instant без изменения
scheduler/last_changed formulas; all shaping callers включая dashboard/top5,
строго1added indexed intent batch/detail read, meaningful behavior matrix.

[Baseline exact docs CI](https://github.com/nmetluk/whois-watcher/actions/runs/48675211123)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48675211141)
подтверждены API/логами: все3checks SUCCESS,2140backend (378.72s)/392frontend/
PG/Redis/baseline migrations/Ruff/Black/mypy/lint0/types/build/icons,
actualNode22.23.5/npm10.9.9. Эти тесты не проверяют proposed schema/DTO, только
неизменённый baseline. Product diff отсутствует, validate146/diff чистые.
Повторного full local PG/Redis запуска в gate review не было.

Разрешена phase2 в существующих claim a762bde/branch task/0113-per-subsystem-freshness/
PR112. Обычный merge свежего main, сохранённый phase1 session/claimed metadata;
ADR048 accepted-design с review refinements до source, новый phase2 session.
Concrete task/ACTIVE/STATE/план публикуются в main до handoff. Это не accepted
implementation, не merge/done и не production permission. Сам submit только
после полного code/non-draft/green CI, затем status commit/final CI/review.

Новых задач/PR не создавать, conditional143/147/0114/0127/0128/общий0129 и
план19сохранены. Significant departure — precise Issue question до расширения.
Production/user data/live probes/load/deploy не входят, future release требует
отдельного поручения и свежего verified pg_dump. Prod schema не менялась.
