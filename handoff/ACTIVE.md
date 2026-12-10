# Текущее назначение

**Обновлено: 2026-12-11.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0149 — lifecycle подписок Telegram SDK](tasks/TASK-0149-telegram-sdk-subscription-cleanup.md)**,
[Issue #109](https://github.com/nmetluk/whois-watcher/issues/109).
TASK-0148 / PR #108 принят, merge `105dcc454fd00c8f8707e88ecaba50e2adaccc27`;
CLI done подтвердил merge. A146-01 закрыт в коде main. A146-02 из принятого
независимого audit146 остаётся open до приёмки0149.

Clean отдельный clone от свежего main, frozen dependencies/hooks/CLI claim
TASK-0149 --owner codex; одна ветка `task/0149-telegram-sdk-subscription-cleanup`,
один PR. Предыдущие/чужие checkout сохранить, другие задачи не брать.

Scope: syncTheme возвращает owned disposer и App effect возвращает cleanup;
проверить соседние setupBackButton/back effect/onClick-offClick и исправить
аналогичную утечку при source/ordinary regression evidence. Capture точного
SDK instance/callback, снимать только свои handlers, idempotent cleanup и
partial/absent SDK fallback без изменения навигации/theme UX. При отсутствии
optional off-method деактивировать свой callback; физическое удаление без
метода не обещается. MainButton flows/global Any migration не добавлять.

Meaningful regression A146-02, настоящий App/StrictMode/Set identities/event
delivery/unmount/remount/callback replacement/show-hide/partial SDK. Не только
mock call counts; сохранять все380+tests/lint0/rules/full scope/tsc/build/icon/
state/late/unmount/pending/query/File/scroll/manual retry guards. Полный scope
и DoD — task/Issue109. SDK primary methods — официальная Telegram документация.

Frontend SDK bridge/effect/tests, свой session/task/INDEX. Runtime React/fonts/
icons/locks/engines/browser target/DTO/auth/rate/backend/schema/migrations/outbox/
workflows/VDS/forks policy не менять. Production/пользовательские данные/external/
нагрузочные/Telegram-network проверки не назначены; mobile smoke не заявлять.
Full code CI → CLI submit → status commit → final-SHA CI → review.
Не self-merge/done/deploy/следующая задача. Существенный новый дефект/расширение
scope — точным вопросом с evidence в Issue до такой правки.

## Очередь после текущей приёмки

Текущая0149 закрывает оставшийся low finding audit146. Conditional0143
(aiohttp metadata override) и0147 (pytest/AnyIO cap) open/unassigned. После0149
архитектор отдельно назначает следующий шаг принятого плана; сейчас не брать
следующие фичи. План19рекомендаций/TASK-0111…0131 и общий release0129 сохранены.
GO audit146 не заменяет реальный mobile/ops review или verified backup gate.
Production этими merge не обновлялся; future deploy/migration требует отдельного
поручения и свежего verified pg_dump.

## Завершено

- TASK-0148: [PR #108](https://github.com/nmetluk/whois-watcher/pull/108), merge
  `105dcc454fd00c8f8707e88ecaba50e2adaccc27`. A146-01 закрыт в коде main:
  active settings Limits/lazy fallback/public factories/DTO/guards. Exact-head
  CI2140 backend/380 frontend/Handoff зелёный, CLI done подтвердил merge.
  Независимо205 targeted3.12 и fresh signed3.11 strict2passed. Production не обновлялся.

- TASK-0146: [PR #106](https://github.com/nmetluk/whois-watcher/pull/106), merge
  `b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`. Независимый audit main3fed1e8:
  GO для проверенного remediation scope, два low findings сохранены отдельными
  TASK-0148/0149 (A146-01 теперь закрыт, A146-02 open), новых critical/high/medium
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

Следующее review — TASK-0149 / Issue109. Проверять identity/capture SDK/disposal,
реальную доставку событий/Set callbacks/StrictMode/unmount/remount/partial SDK и
сохранение navigation/async guards. CI конечного head. Не закрывать A146-02 до
merge исправления. Затем отдельно назначить следующий шаг плана; conditional
143/147, общий0129 и production backup gate сохранить.
