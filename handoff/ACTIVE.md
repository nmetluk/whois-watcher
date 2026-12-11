# Текущее назначение

**Обновлено: 2026-12-11.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю — доработка TASK-0113 в том же PR112

[TASK-0113](tasks/TASK-0113-per-subsystem-freshness.md) / [Issue111](https://github.com/nmetluk/whois-watcher/issues/111)
/ draft [PR112](https://github.com/nmetluk/whois-watcher/pull/112).
[Review6291360426](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291360426)
head9179aba подтвердил green2218backend/406frontend CI, но нашёл R113-01/02 P2
и R113-03 P3. Implementation не принят/не merged/done, root вернул PR в draft.

Существующий claim/branch/PR112 сохранить. CLI in_review→claimed, обычный merge
свежего main, INDEX CLI, без нового claim/ветки/PR/force push. Phase1/phase2
reports сохраняются, fixes — новый session. Все3пункта/точные tests в task/review:

- R113-01: actual public HTTP success отклоняется при phone clock на1min позади.
  Разрешено required DTO freshness.asOf (тот же server evaluation now), не
  новая DB column. Reader temporal checks относительно asOf, не Date.now;
  strict ISO/relative/state/future guards сохраняются. Update design/ADR/shared
  producer fixtures/real fetch+App skew positive/negative controls.
- R113-02: actual /whois sender4105parsed chars после добавления freshness,
  старые payload blocks3105; Telegram4096limit. Narrow bounded composition/
  compact or safe semantic/HTML split, preserve useful data/escaping/buttons/
  controlled failures. Actual sender RUEN/IDN, valid HTML/every message bounded.
- R113-03: bot scheduled при global DNS off, WebApp disabled. Propagate actual
  config context/typed bool в read-only formatter; real RUEN/bot entry coverage
  global off/on + tracking/mute/WHOIS unaffected, no new checks/jobs/policy.

Accepted design gate048 остаётся, schema ровно5nullable columns/one revision;
остальной approved phase2 package/rollout/privacy/queries/receipt/cancellation
сохранён. No new history/force-check/queue guarantees/deps/tooling/runner policy.
Meaningful red→green, full code CI→ready/CLI submit→status commit→final-SHA CI→
повторное review. Не self-merge/done/deploy/production migration/следующая задача.

## Очередь и границы

Текущая только0113 review fixes. Conditional143/147 open/unassigned;0114/0127/
0128/отдельный0129 и план19 сохранены, не брать сейчас. A146-01/02 закрыты в
main, новая freshness implementation ещё не принята. Production не обновлялся;
future deploy/migration требует отдельного поручения и fresh verified pg_dump.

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

Следующее review — исправления R113-01/02/03 в том же PR112, после code CI/
submit/status SHA CI. Проверять server asOf coherence без client clock coupling,
actual bounded bot message composition и DNS settings parity, прежний полный
phase2 matrix/schema/atomicity/rollout/DTO/queries. Новые departures — отдельно
в Issue. Не мержить до приёмки. Conditional143/147/общий0129/backup gate сохранить.
