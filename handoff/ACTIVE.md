# Текущее назначение

**Обновлено: 2026-12-12.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю — TASK-0114, фаза2 после design gate

[TASK-0114](tasks/TASK-0114-unified-release.md) /
[Issue113](https://github.com/nmetluk/whois-watcher/issues/113) /
[draft PR114](https://github.com/nmetluk/whois-watcher/pull/114).
[Gate review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6292222115)
принял docs15b7bce: D1–D6 accepted-design с binding refinements в task/review.
Это не accepted implementation/merge/done или production permit.

Сохранить claim8610726/branch/PR114/phase1 session, ordinary merge свежего main,
INDEX CLI; branch ADR049/design→accepted-design с refinements, новый phase2
session. Не новый claim/ветка/PR. Разрешена реализация sealed paired release/
stdlib control+private agent/manual backup/journaled maintenance/readiness/
compatible rollback. Current worker/scheduler cron topology,047/048/auth/rate/
active Limits/SDK/locks/VDS-fork policy сохранить. Полный scope/tests в task.

Typed receipts/source/artifact gates без self-dependency и bypass; private
loopback probing без public header/query bypass; durable child/taint/unknown
recovery. Low-space только bounded controlled fixtures, не shared resource
exhaustion. Только свои synthetic PG/Redis/ARQ/Nginx/OCI, не production/live
Telegram/WHOIS/DNS/SSL/SSH. Draft до implementation+code CI, затем ready/submit/
status/final-SHA CI/review. Не self-merge/done/deploy/следующие задачи.

Q114-01/02: одобрены pinned job-local Buildx и rootless BuildKit remote через
existing protected RootlessKit/slirp, missing Compose — exact job-local pin.
Existing Docker daemon/store/provisioner/host settings не менять. Full scope/
SHA/isolation/RUNNER_TRACKING_ID/cleanup/native-proof constraints в task.
Native OCI gate остаётся нерешённым до настоящих tests; не fallback/skip/privileged.

Q114-03: одобрен explicit docker-containerd-platform-manifest-v1 adapter во
всех release paths: runtime descriptor ID отдельно от sealed config digest,
bounded independent daemon readback/Compose observed ID proof. No circular
payload identity/OR fallback/CI-only bypass. Full scope/controls в task; native
успех/acceptance пока не заявлены.

Q114-04 (history, current window Q114-12 ниже): Release contract40min hard/
35min controller,
другие jobs/resources/operation deadlines прежние. Nominal reserve не путать
с actual cleanup margin после setup. First app defect отдельно исправить,
fail-fast/full matrix/no weakening сохранить. C1 historical fallback fix проверен
в working PR7434660/e48,4targeted tests PASS/thread resolved; main product
ещё не merged. Current-own guards и Q5 exact network-ID checks сохранить.

Q114-05: approved CI-only fresh dual network — internal owned для backend/data,
ordinary ingress только Nginx, два random127.0.0.1 bindings. Exact allocation/
network IDs persist до attached start, strict membership/empty-network cleanup,
early tiny actual capability stage до heavy builds. Не production topology/
public exposure/новые tools/daemon policy. Полный scope/guards/limitations в task.
Native success/implementation acceptance ещё нет; same task/branch/draft PR114.

Q114-06: approved private light inspect entry/fd singleflight и exact D5
accounting.120s original/smaller caller, ОДИН20s renew window includingTTLwait,
max3controller full executions/role TOTAL across startup+renewal; certified
starting/busy cheap, failed/timeout charged/no fourth. Fatal contradictions
не retryable: narrow private exit2 mapping allowed, positive predicates unchanged.
No cached healthy proof/resources/deadline expansion. Full bindings/tests в task.
Both candidate images должны содержать revised probe; native proof ещё нет.

Q114-07: approved narrow charts.py lazy Matplotlib/Agg/pyplot/DateFormatter
inside existing render to_thread; fallback там же. API/layout/PNG/cron/60s/caps
не меняются. Actual first cold eligible chart через existing ARQ + настоящий PNG/
controlled send должен пройти60s/0.25CPU/384MiB; import-only/startup/ARQ None не
success proof. No preload/cache env/resources/general import cleanup. Full task
bindings/component+native gates прежние; d362 failure не считается исправленным.

Q114-08: approved fresh-owned long-lived bot/worker/scheduler0.40 CPU EACH,
separately-created helpers incl cold-chart/backup/migrations EXPLICIT0.25, memory/
Pids unchanged. No shipping Target/runner/daemon/global policy change.1.90 is
steady sum, not peak/global2CPU proof; existing single-helper overlap2.15 accounted
explicitly in task. docker exec shares containing quota, not per-process0.25.
Full caps/component/native/code/final CI proof pending, no acceptance/production.

Q114-09: approved managed role-owned fresh inspection через private Unix IPC,
same CLI/stdout/exit. Same fd теперь authoritative SERVER-owned до actual work+
cleanup completion; typed lifecycle/peer+inode+instance guards. Closed wire v1,
requestId+absolute monotonic deadline,2admitted handlers/no queued FULL/no healthy
cache. Reuse existing engine/new session, no per-probe shared engine disposal.
Schema/reset/dump standalone;120/10/20+3full/CPU/helpers прежние. Bindings/tests в
task; full native proof pending, current c169f15 failure не accepted/fixed.

Q114-10 (history, superseded by Q114-12): hard50min/work_budget default45min,
в двух прежних CI местах, supersedes historical40/35. Per-operation/probe/HTTP/
job/TTL/resource/routing guards прежние; nominal5min не minimum. Actual work
до first rollback smoke33m57.86s, second mandatory scenario ещё не запускался;
новый
public_auth failure отдельный owned no-store fixture defect, source fix in scope.
Full BOTH lost-ack/recovery/rollback/047/048/native matrix обязателен, no acceptance.

Q114-11: approved ONLY whois_intents.py same check_domain import moved AFTER
non-None Receipt guard, before exact existing await. UUID/epoch/SQL claim/commit/
receipt/CAS/parent_busy/exceptions/registry неизменны. Fresh import + actual valid/
stale PG/ARQ controls/mutation; fixture сохраняет реальный publisher и stale6 vs
seed7, не negative early-return. Consume30s/nested20s/caps прежние; total window Q12.
First rollback и second cutover достигнуты, final receipt/stale proof ещё нет.

Q114-11 cancellation addendum:253d75f/docs CI48890673056 cancelled AFTER Owned
start, final cleanup receipt отсутствует → UNKNOWN отдельно от db6a. Before next
heavy: bounded actual entry/signal/owned cleanup regressions; narrow CI-only
SIGINT+SIGTERM/restore/reentrancy fix allowed в task bounds, не новые timers/
resources/repair permissions. No more docs-only active-cancel loops/skip CI.

Q114-12: CURRENT ONLY Release contract hard60min/work default55min + SAME
pytest child -u/--capture=tee-sys, all other args/strict warnings/capture fixtures/
error exits/scenarios/bounds unchanged. Work55 includes all bootstrap/build/test,
nominal5min не minimum. Actual45min cutoff confirmed, unfinished native phase
unknown; neither55fits nor Redisfix claimed. Before-heavy actual argv live-marker/
expected-failure control, then full unchanged matrix/current SHA CI обязательны.

## Очередь и границы

Текущая только0114 phase2. Conditional143/147 open/unassigned;0127/0128 и
отдельный0129/план19 сохранены. Production не обновлялся; будущая выкатка,
включая bootstrap/adoption, требует отдельного поручения и fresh verified
manual pg_dump. Никаких production migration/deploy/restore и удаления volumes.

## Завершено

- TASK-0113: [PR112](https://github.com/nmetluk/whois-watcher/pull/112), merge
  `764889eac8f7f9872a4bf3610b13a7f1a2551085`, CLI done подтвердил merge.
  [Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291825541)
  закрыл R113-01/02/03; final57f184e exact-head CI2241backend/417frontend/PG/
  Redis/migrations/lint/types/build/icons/Handoff зелёный. Freshness5nullable
  columns/retained completed result/typed readonly RUEN/TZ/asOf/bounded reads,
  card size/config-context guards приняты. Production не обновлялся.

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
