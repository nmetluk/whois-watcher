# Текущее назначение

**Обновлено: 2026-12-11.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю — ФАЗА 2 TASK-0113 разрешена

[TASK-0113](tasks/TASK-0113-per-subsystem-freshness.md) / [Issue111](https://github.com/nmetluk/whois-watcher/issues/111)
/ существующий draft [PR112](https://github.com/nmetluk/whois-watcher/pull/112).
[Gate review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6290498508)
принял design docs head8ef48e6. Это accepted-design, не implementation/merge/done.
Фаза1 baseline CI2140backend/392frontend зелёный, proposed source не исполнен.

Сохранить существующий claim a762bde/claimed metadata/ветку
`task/0113-per-subsystem-freshness`/PR112/phase1 session. Обычным merge включить
свежий origin/main, INDEX пересобрать CLI, без нового claim/ветки/PR/force push.
На branch сначала отразить accepted-design ADR048 и обязательные уточнения
review; phase2 вести новый session. Все детали — действующий phase2 scope task.

Одобрены:5nullable columns (4typed result codes + email attempt), одна additive
revision от актуального head/no defaults/backfill/new tables/FK/indexes;
retained-result/success/partial/negative semantics; narrow4writer/repository/
client-provenance/first-failure/facade adapters с atomic metadata/receipt;
tracked-only typed DTO/own-intent pending/bounded reads, readonly card/cache
reload, bot origin/RUEN/saved timezone/privacy; coordinated writer/read rollout/
rollback с metadata-only invalidation перед re-enable. Только dev/CI migration
и rollout tests/docs, production execution не разрешено.

Legacy codes не backfill. Clean read-only legacy available/stale допускается
лишь по known success+recorded attempt equality+no failure evidence; ambiguous
unknown/no observation never. V1 contradictions не healthy. Все shaping callers,
включая dashboard/top5, и query counts проверить; максимум1added indexed intent
batch/detail lookup. No fake dates из queue/read/now/cancel; no extra lookups
на GET. Scope не расширяет scheduler/alerts/ADR047 delivery guarantees/общую
API modernization/tooling/runner policy. Значимое отклонение — Issue question.

Сохранять existing2140backend/392frontend/lint0/icons/auth/ownership/IDs/admission/
active Limits/SDK cleanup/DTO/CSV/DENIC/ADR047/import guards. Полные PG/Redis/
migration/producer-fetch/App/bot t()/TZ/query/cancellation regressions и relevant
3.11/3.12 проверки. Draft/claimed до полной реализации+green code CI, затем
ready/CLI submit→status commit→final-SHA CI→review. Не self-merge/done/deploy/
production migration/следующая задача. Legacy phase1 запрет кода снят только
в конкретном accepted scope phase2, описанном в task и gate review.

## Очередь и границы

Текущая0113 только указанная phase2. Conditional143/147 open/unassigned,
0114/0127/0128/отдельный0129 и все19рекомендаций сохранены, не брать сейчас.
A146-01/02 закрыты в main, новый freshness scope ещё не принят как implementation.
Production этими merge не обновлялся; отдельное поручение и fresh verified
pg_dump перед будущим deploy/migration остаются обязательны.

## Завершено

- TASK-0149: [PR #110](https://github.com/nmetluk/whois-watcher/pull/110), merge
  `410f2ec9fd2a7e4a63bc8d41ae88f74fa897730f`. A146-02 закрыт в коде main:
  owned theme/BackButton disposers→React cleanup, SDK identity/capture/partial
  fallback/event delivery/navigation guards. Exact-head CI2140 backend/392
  frontend/Handoff зелёный, CLI done подтвердил merge. Независимо lint0/392/
  tsc/build/icon прошли. Production/реальный mobile smoke не выполнялись.

- TASK-0148: [PR #108](https://github.com/nmetluk/whois-watcher/pull/108), merge
  `105dcc454fd00c8f8707e88ecaba50e2adaccc27`. A146-01 закрыт в коде main:
  active settings Limits/lazy fallback/public factories/DTO/guards. Exact-head
  CI2140 backend/380 frontend/Handoff зелёный, CLI done подтвердил merge.
  Независимо205 targeted3.12 и fresh signed3.11 strict2passed. Production не обновлялся.

- TASK-0146: [PR #106](https://github.com/nmetluk/whois-watcher/pull/106), merge
  `b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`. Независимый audit main3fed1e8:
  GO для проверенного remediation scope, два low findings сохранены отдельными
  TASK-0148/0149 (A146-01/02 теперь закрыты в коде main), новых critical/high/medium
  аудитом не подтверждено.
  Exact-head CI2123 backend/380 frontend/Handoff зелёный, CLI done подтвердил
  merge. Product/schema/workflows/locks/production не менялись audit PR.

- TASK-0145: [PR #104](https://github.com/nmetluk/whois-watcher/pull/104), merge
  `1073f1e8a5037ce6e57376760b02ca271deace23`. Patched Node dev tools/primary
  matrix:18 affected nodes/25GHSA→0known records; runtime5entries/constraints,
  browser target/CI Node22 и существующие380tests/lint0 сохранены. Exact-head
  CI2123 backend/380 frontend/Handoff зелёный, CLI done подтвердил merge.
  Production не обновлялся; audit0 не означает отсутствие любых рисков.

- TASK-0144: [PR #102](https://github.com/nmetluk/whois-watcher/pull/102), merge
  `88389d8f3e7adc14bb636242f02c286ace1a00b5`. Patched Python dev tools/primary
  matrix/frozen compatibility, full export6raw/4GHSA→0known records на3.11/3.12,
  universal runtime pins+markers идентичны; expected metadata143 остаётся.
  Formatter AST/SQL/EOF-only proof, exact-head CI2123 backend/380 frontend
  зелёный, CLI done подтвердил merge. Production не обновлялся.


- TASK-0141: [PR #100](https://github.com/nmetluk/whois-watcher/pull/100), merge
  `168ee19b1c5e58034f121fbdf7a967a0cbc7ebbd`. ESLint31errors/15warnings→0/0,
  обязательный lint0 CI, hook lifecycle/current state/typed validation guards
  сохранены. Exact-head CI2123 backend/380 frontend +3VDS smoke зелёные,
  CLI done подтвердил merge. F07 закрыт в коде main, production не обновлён.


- TASK-0140: [PR #98](https://github.com/nmetluk/whois-watcher/pull/98), merge
  `bfb589ec92750b6930388c495200591fbdf7958b`. Typed bounded import SQL/actual
  IDs/input order/quota/atomic T-C-I сохранены, cold10rows90→7 SQL при chunk200.
  Exact-head CI2123 backend/345 frontend зелёный, CLI done подтвердил merge.
  F06 закрыт в коде main, production не обновлялся.


- TASK-0138: [PR #96](https://github.com/nmetluk/whois-watcher/pull/96), merge
  `e95601305286d4224b2a1975802094184da7d5fc`. ADR047 durable subscription intent/
  SQL receipt/recovery, initial download slots/epoch fencing, commit_unknown/
  cancellation и backlog health приняты. Followup original identity/ownership
  и ops P2 исправлены до merge. Exact-head CI2095 backend/345 frontend зелёный,
  CLI done подтвердил merge. F04 закрыт в коде main, production не обновлялся.


- TASK-0142: [PR #94](https://github.com/nmetluk/whois-watcher/pull/94), merge
  `b73450457fabb8fa5f86d6c4b2a29c4692f24c4c`. F08 закрыт в коде main:
  typed Redis admission/atomic multi-budget TTL/429/503/no side effects,
  active Limits/DI/HEAD/exemptions и RU/EN owned error/manual retry states.
  Exact-head CI1991 backend +337 frontend зелёный, CLI done подтвердил merge.

- TASK-0139: [PR #92](https://github.com/nmetluk/whois-watcher/pull/92), merge
  `9c797263b3dd3be283e5b975693388fae6c1bd2e`. F05 закрыт в коде main:
  typed runtime portfolio contract/real producer fixtures/error/retry/state
  guards; SSL issuer P2/Wishlist negative tests P3 исправлены до merge.
  Exact-head CI1926 backend +277 frontend зелёный, CLI done подтвердил merge.

- TASK-0136: [PR #90](https://github.com/nmetluk/whois-watcher/pull/90), merge
  `604ce32f3fe3cea81da92781c1c510c7bbe61a23`. F02 закрыт в коде main:
  strict bulk contract, scoped actual counts/batch queries/atomic rollback,
  post-commit audit/typed client. P2 active app Limits исправлен до merge.
  Exact-head CI1924 backend +153 frontend зелёный, CLI done подтвердил merge.

- TASK-0137: [PR #88](https://github.com/nmetluk/whois-watcher/pull/88), merge
  `1d7d6f92c239921f8a47bf3d8e972ebcff4ba693`. F03 закрыт в коде main:
  ID parser/guards, scoped detail/delete, committed deletion/ownership.
  Exact-head CI1891 backend +146 frontend зелёный. F02 bulk count не менялся.

- TASK-0135: [PR #86](https://github.com/nmetluk/whois-watcher/pull/86), merge
  `f6ea519cbd4538fa77df93556ea10bee298a61a8`. F01 устранён в main runtime:
  audit0known records, совместимость/RequestKey gate приняты. Exact-head
  CI1865 backend +146 frontend зелёный. Metadata exception остаётся явным,
  TASK-0143 open; dev-only residuals — TASK-0144, production не обновлялся.

- TASK-0134: [PR #84](https://github.com/nmetluk/whois-watcher/pull/84), merge
  `4de7754767fcf2b60b68be77e601daa3e30b180b`. Аудит принят как fix-then-go:
  F01 high, F02–F05/F08 medium, F06/F07 low; findings ещё не исправлены.
  1857 backend +146 frontend exact-head CI зелёные; product tree не менялся.

- TASK-0110: [PR #82](https://github.com/nmetluk/whois-watcher/pull/82), merge
  `582f824f95bb5a290d76e678baf94961e8cbe259`. Агрегаты/статистика и read
  сценарии приняты; 1857 backend + 146 frontend, пять PostgreSQL tests зелёные.

- TASK-0109: [PR #80](https://github.com/nmetluk/whois-watcher/pull/80), merge
  `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`. Пагинация/поиск приняты;
  1757 backend + 114 frontend, PostgreSQL health/50k/parent routing зелёные.

- TASK-0108: [PR #78](https://github.com/nmetluk/whois-watcher/pull/78), merge
  `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`. CSV P2 исправлен и принят;
  1695 backend + 107 frontend, пять PostgreSQL separator regressions зелёные.
- TASK-0107: [PR #76](https://github.com/nmetluk/whois-watcher/pull/76), merge
  `5d0edf3394829ea38702716f8612cfe9ab92918f`. Оба P2 исправлены и приняты;
  1601 backend + 94 frontend, PostgreSQL DENIC/rollback/cleanup зелёные.
- TASK-0106: [PR #74](https://github.com/nmetluk/whois-watcher/pull/74), merge
  `f7a0670d374e537e91a1e09fd3744cf795f4a2cc`. Группы приняты;
  1512 backend + 78 frontend, PostgreSQL ownership/cascade/filter зелёные.
- TASK-0105: [PR #72](https://github.com/nmetluk/whois-watcher/pull/72), merge
  `a424d873525f3ef0cb564137204ca6ed03688a5f`. Настройки приняты;
  1443 backend + 64 frontend в CI, PostgreSQL round-trip/ownership зелёные.
- TASK-0104: [PR #66](https://github.com/nmetluk/whois-watcher/pull/66), merge
  `89807bbca245b6896a646c1da3c33830ccb43203`. Добавление домена принято;
  1298 backend + 16 frontend в CI, три VDS smoke зелёные.
- TASK-0133: [PR #69](https://github.com/nmetluk/whois-watcher/pull/69), merge
  `99afc37fc8014e8bdbc937d2f75e5d17472ac2b6`. Проверяемый handoff принят.
- Все done подтверждены новым CLI через GitHub. Production этими merge
  не обновлялся; настоящий мобильный Telegram smoke не заявляется.

## Архитектору

Следующее review — реализация TASK-0113 в том же PR112, после code CI/submit/
status SHA CI. Gate accepted-design не означает accepted code. Проверять5cols/
atomic writers/legacy state/DTO/readonly card/timezone/privacy/rollout и полный
behavior matrix; новые schema/protocol departures рассматривать отдельно в Issue.
Не мержить docs-only PR как завершённую0113. Conditional143/147, общий0129 и
production backup gate сохранить.
