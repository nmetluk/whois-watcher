# TASK-0140 — bounded batch SQL WebApp import

2026-12-10, Codex. [Issue97](https://github.com/nmetluk/whois-watcher/issues/97),
ветка `task/0140-webapp-import-batch-sql`, отдельный новый PR после принятой0138.

Старт — чистый clone актуального main
`dd4ac5eba63483b7e6dd89de6dfd8d740dbd1ffe`; прочитаны AGENTS/CLAUDE,
handoff README/ACTIVE/STATE/task/EXECUTOR, Issue97 и принятый ADR047/design.
Frozen Python3.12 dependencies/hooks установлены; CLI claim --owner codex
опубликован коммитом `34f8bf5`. Прежняя ветка138 и чужие checkout сохранены.
F06 остаётся open до архитектурной приёмки кода; production не обновлялся.

## Свежий baseline и результат

Измерен текущий код после merged138, до изменения import service, на отдельных
маленьких synthetic cold imports с разными registrable parents. SQLAlchemy
cursor events на собственном PostgreSQL; домены/params/пользовательские данные
не публикуются. Count охватывает business service→repositories, без seed/cleanup,
COMMIT transport и pool/driver SELECT1. Исторический аудит60 SQL не использован
как текущий baseline.

| Уникальные cold rows | До: SQL / SELECT / INSERT | После, chunk200: SQL / SELECT / INSERT |
|---|---|---|
| 1 | 9 / 6 / 3 | 7 / 4 / 3 |
| 10 | 90 / 60 / 30 | 7 / 4 / 3 |
| 20 | 180 / 120 / 60 | 7 / 4 / 3 |

Число запросов больше не растёт по отдельной записи внутри chunk. На небольших
cap4/query-shape tests: sizes1/3/4→7 SQL,5/8→12,9→17. Для distinct successful
cold imports:2 global lock/count +5 на непустой chunk (existing read, actual
subscription insert, warm parent read, cache ensure, per-subscription I insert).
Duplicates/limits/warm paths пропускают ненужные writes; это query contract,
не wall-clock/throughput SLA и не нагрузочная проверка.

## Изменения

- Typed `DomainService.add_many_for_user` и `BatchAddResult` для import без
  ненужной загрузки display WHOIS payload. Shared validation helper с single
  add: IDN/PSL правила не скопированы в отдельную ветку с drift.
- Один прежний user lock/count на writer batch. Chunk existing sets scoped
  по user; duplicate прежде quota, даже при exhausted/over-quota. Quota
  выбирает новые имена в исходном input order, не RETURNING order.
- Переиспользован existing `bulk_add_created` с ON CONFLICT/RETURNING actual
  ORM rows. Статусы и stage привязаны к actual domain/IDs. Missing RETURNING
  row — already_tracked, не новая подписка/intent.
- Batch warm-parent set по прежнему expiry-not-null правилу, включая stale
  expiry; ambiguous/no expiry→pending. Cold parents bulk ensure без изменения
  existing cache fields; один I на каждую actual-created subscription,
  несколько originals одного parent не coalesce.
- Repository `stage_tracked_many`: один bounded INSERT RETURNING, без N flush/
  refresh. Общая с single stage проверка persisted identity/parent; download
  header/ordinal path и Wishlist APIs остаются прежними.
- `WEBAPP_IMPORT_CHUNK_SIZE` / positive Limits default200, range1…1000. Текущие
  subscription/intent inserts по4 bind parameters на строку, cap1000 оставляет
  максимум4000 против asyncpg32767; reads/cache ensure также bounded. Byte/
  record caps и parse truncation/413 поведение не менялись.
- `import_portfolio` использует typed batch results, сохраняет все прежние
  counters, legacy imported=sum(added,added_pending,already_tracked), invalid/
  duplicate/positions/первые5 errors и exact total. UI/wire DTO не изменены.

Вся работа остаётся в одном прежнем get_whois_mutation_session: chunks не
commit, Redis не вызывается до commit, ошибка после первого chunk откатывает
T/C/I всего batch. Ordinary unknown COMMIT остаётся commit_unknown, source
cancellation пробрасывается, explicit retry не дублирует I. Publisher/consumer/
receipt/recovery/download/health/пинning/retention ADR047 не перепроектированы.

Existing rows/notes/flags/overrides/groups, foreign data и независимый Wishlist
сохранены. Single-add/bot/download API не ломались; новый bulk entrypoint имеет
один production caller import_portfolio, callers проверены через rg и autospec.
Schema/models/migrations/locks/override/TASK0143/workflows/VDS/assets/auth/
HMAC/TTL/CORS/API rate policy/tooling141/144 не изменялись.

## Verification

[Новые real PG/Redis/HTTP/ARQ regressions](../../tests/integration/test_webapp_import_batch.py)
и [typed boundaries](../../tests/unit/test_import_batch_service.py):

- Несколько small sizes/границы chunks, фиксированные batch SELECT/count
  shapes, bind budget; signed standalone/mounted HTTP import с настоящим
  Redis admission, те же SQL counts.
- Commit→новый Session: warm/cold/ambiguous, stale expiry, IDN/same-parent
  originals,205 rows, exact counters/IDs/intents, duplicate-before-limit,
  partial quota/input order, concurrent same-user imports/single add.
- Existing notes/flags/groups/foreign/Wishlist сохранение, no coalescing;
  RETURNING reverse-order regression с actual ORM и spec/autospec.
- Реальная ошибка после staged first chunk→whole rollback/no Redis job.
  Реальный COMMIT+потеря reply наобоих signed entry forms→503commit_unknown,
  новые Session видят rows/I; explicit retry только already_tracked.
  Pre/post-confirmed COMMIT cancellation остаётся исходным CancelledError.
- До commit publisher не видит I. После commit настоящий ARQ Job содержит
  committed UUID; настоящий Worker/consumer записывает cache+SQL receipt.
  Mock None не используется как доказательство созданной job.
- Существующие transfer fixtures обновлены под batch API без ослабления
  CSV/TXT/Unicode/formula/export/root>1MiB/DTO/rollback/ownership assertions;
  failure injection теперь после второго настоящего bulk stage, chunks1.

Local frozen verification на собственных временных PostgreSQL16/Redis7 с
random loopback ports и synthetic offline data:

- Целевой backend набор: **85 passed**.
- Полный Python3.12 backend: **2123 passed**, включая migration round-trip и
  принятые0138/auth/rate/portfolio/bulk/ID/CSV/DENIC/callback guards.
- Python3.11 batch/single-add/mutation/transport/FSM/ARQ: **55 passed**.
- Fresh-process first signed strict-warnings на3.11/3.12: по **2 passed**.
- Ruff/Black/mypy strict **189 source files**, handoff validate141/diff чистые.
- Frontend: **345 passed**, production build прошёл. Изменённые файлы
  прошли pre-commit hooks. Full exact-SHA CI/evidence закрепляются ниже.
  Новых migrations нет; dev/CI использует принятый head.

Production/external/Telegram-network/load/deploy probes не выполнялись.
Архитектурных вопросов, требующих расширить согласованную схему, не возникло.
После полного зелёного code CI — non-draft/submit, отдельный status commit,
полный CI конечного SHA и передача архитектору; самостоятельно merge/done и
следующие задачи не выполнять.

## Published code CI и submit

[PR #98](https://github.com/nmetluk/whois-watcher/pull/98), code head
`26bdf3b53545da2d23cf3fe27d099bf8abce8dab`:
[полный CI success](https://github.com/nmetluk/whois-watcher/actions/runs/48617503727)
— **2123 backend / 345 frontend**, build/lint/types и PostgreSQL/Redis/migration
checks; [Handoff success](https://github.com/nmetluk/whois-watcher/actions/runs/48617503337).
[Issue evidence](https://github.com/nmetluk/whois-watcher/issues/97#issuecomment-7596404751).

PR non-draft. Canonical CLI submit проверил этот code SHA и записал
`in_review`/`validated_head_sha`. Отдельный status/evidence commit сохраняет
эту проверенную привязку; полный CI его конечного SHA проверяется отдельно,
результат публикуется в PR/Issue перед передачей архитектору. Это передача на
review, не принятие F06 и не разрешение self-merge/done/deploy.
