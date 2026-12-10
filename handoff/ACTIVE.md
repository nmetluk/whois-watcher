# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0145 — Node dev tooling security refresh](tasks/TASK-0145-node-dev-tooling-security-refresh.md)**,
[Issue #103](https://github.com/nmetluk/whois-watcher/issues/103).
TASK-0144 принят и слит в PR #102, merge
`88389d8f3e7adc14bb636242f02c286ace1a00b5`; CLI done подтвердил merge.

Clean отдельная копия от свежего main, frozen Python/Node dependencies/hooks/
CLI claim TASK-0145 --owner codex; одна новая ветка
`task/0145-node-dev-tooling-security-refresh`, один PR. Старую ветку144/
чужие checkout сохранить, другие задачи не брать.

Scope: fresh full/omit-dev npm audit + primary GHSA/upstream release/engine/
peer metadata, patched stable compatible dev/build/tooling versions/constraints/
package-lock и необходимые compatibility adaptations. Исторический18 affected
nodes/omit-dev0 из0135 не текущая security assessment; сравнивать records/IDs/
package nodes и reachability, не incidents. Никаких advisory ignores/PoC/probes.

CI Node22, reviewer local Node26: фиксировать оба, support CI22 доказывать
engine metadata/npm ci/lint0/test/build в текущем CI. Routine обоснованные dev
major upgrades разрешены при сохранении current Node/React/browser contracts.
Новые engine minimum/Node CI major/runtime React-fonts-icons/unsupported peer
or override graph сначала точным вопросом в Issue; independent triage продолжать.

Сохранять lint0/rules/scope/current-state/late/unmount/pending/File/input/
query/page/scroll/DTO и все backend/ADR047/auth/rate guards. Node refresh не
меняет Python144/known override143/pytest cap147. Полные scope/DoD в task.
Session/primary matrix/PR/Issue, frozen npm ci+lint0/380+tests/build/icon/full
PG+Redis code CI→CLI submit→status commit→final SHA CI→review. Не self-merge/
done/deploy/production/schema/migrations/внешние или нагрузочные проверки.

## Очередь после текущей приёмки

Текущая0145; после её приёмки — комплексный audit0146 в новой отдельной сессии,
без совмещения с реализацией. Audit146 сейчас open/unassigned, claim/audit не
назначен. Conditional0143 и новый conditional0147 (pytest/AnyIO cap) сохраняются,
тоже без claim/fixes сейчас. Исходные F01…F08 закрыты в коде main, Python dev144
принят; это не closure Node residuals/новых risks/production-ready.
План19рекомендаций/TASK-0111…0131/общий0129 сохранены. Production текущими merge
не обновлялся; отдельное поручение и fresh verified pg_dump перед deploy/migration
обязательны.

## Завершено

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

Сначала review draft ADR047/schema/protocol/caller/test proposal TASK-0138.
Не мержить docs proposal как готовую0138 и не разрешать первую миграцию
до конкретного решения в Issue/PR. Затем тот же branch/PR для реализации
в принятом scope. Не терять TASK-0143/0144; после service-core/release общий0129.
