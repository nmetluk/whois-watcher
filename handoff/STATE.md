# STATE — живой снимок состояния проекта

> Носитель контекста между сессиями. Любой агент читает это вторым
> (после `handoff/README.md`), чтобы понять «где мы сейчас». Обновляется:
> архитектором после постановки/приёмки задач; исполнитель пишет отдельный
> отчёт в docs/sessions/. Дата последнего обновления — обязательна.

**Обновлено 2026-12-31.** [TASK-0160](tasks/TASK-0160-release-ipc-stderr.md) завершена. Исправление IPC-теста вошло в main через [#144](https://github.com/nmetluk/whois-watcher/pull/144) (`2342705`). По решению владельца возобновлена [TASK-0159](tasks/TASK-0159-release-tool-artifacts.md) в том же [PR #142](https://github.com/nmetluk/whois-watcher/pull/142). После интеграции main нужны новые проверки. [Приёмка и назначение](../docs/sessions/2026-12-31_architect-task-0160-accepted-task-0159.md) · [Очередь](ACTIVE.md).

## Ранее 31 декабря 2026 года

[TASK-0159](tasks/TASK-0159-release-tool-artifacts.md) назначена в [Issue #141](https://github.com/nmetluk/whois-watcher/issues/141). Разработка с выключенной доставкой и проверкой на тестовых данных. Открытый вопрос перед активацией — отдельно согласовать защиту main, окружение, права, обновление набора и реальные замеры. [Решение и ограничения](../docs/sessions/2026-12-31_architect-task-0159.md).

[PR #140](https://github.com/nmetluk/whois-watcher/pull/140) отложен после пяти отказов Release. Успех другой ветки его проверок не заменяет. TASK-0111 остаётся на паузе. Порядок работы см. в [ACTIVE](ACTIVE.md).

## Состояние на 25 декабря 2026 года

**Обновлено 2026-12-25.** Обе задачи глубокого email-анализа приняты. [TASK-0155](tasks/TASK-0155-email-mx-freshness.md) вошла в main коммитом `a2796b7`, [TASK-0156](tasks/TASK-0156-deep-email-post-commit-delivery.md) — `93a0890`. На одном и том же коммите PR #136 репетиция выпуска прошла с шестой попытки. Оба замечания по TASK-0157 закрыты, [PR #138](https://github.com/nmetluk/whois-watcher/pull/138) вошёл в main коммитом `900170d`. Исполнителю назначена [TASK-0158](tasks/TASK-0158-release-buildx-compose-recovery.md) по загрузке Buildx и Compose. [Issue #139](https://github.com/nmetluk/whois-watcher/issues/139) · [Приёмка](../docs/sessions/2026-12-25_architect-task-0157-accepted-task-0158.md) · [Назначение](ACTIVE.md).

## Состояние на 14 декабря 2026 года

**Обновлено 2026-12-14.** Все четыре замечания аудита TASK-0129 закрыты в `main`. Последнее, A129-04, исправлено в PR #130 (`fa48e65`). На PostgreSQL проверено, что карточка запрашивает подписки только для отображаемых имён и применяет ID текущего владельца. [Приёмка](https://github.com/nmetluk/whois-watcher/pull/130#pullrequestreview-6325221127) · [Итог аудита](../docs/sessions/2026-12-14_architect-task-0153-accepted-task-0111.md).

Текущее назначение — реализация [TASK-0111](tasks/TASK-0111-domain-change-history.md) в PR #132. Принята редакция ADR051 `f87f836`. Оба замечания к проекту закрыты. Следующий предмет ревью — работающий код, миграция и проверки записи и доставки. [Решение](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689840498) · [Отчёт архитектора](../docs/sessions/2026-12-14_architect-task-0111-design-approved.md).

A129-03 закрыто коммитом `1296428`. После удаления `orjson` в замороженных окружениях приложения на Python 3.11 и 3.12 осталось 59 сторонних пакетов. [Приёмка TASK-0152](../docs/sessions/2026-12-14_architect-task-0152-accepted-task-0153.md).

TASK-0154 принята в `main` коммитом `cfb4ce3`. Предыдущие таймауты до подтверждения выхода процесса и отдельный отказ готовности сохранены в журнале. [Приёмка диагностики](../docs/sessions/2026-12-14_architect-task-0154-accepted-task-0152-resumed.md).

Блокеры A129-01 и A129-02 закрыты. TASK-0150 проверяет шесть результатов CI для исходного коммита, а руководство TASK-0151 описывает выбор предыдущей пары, ручной бекап, продолжение операции и откат. [Итог проверки](../docs/sessions/2026-12-13_architect-task-0151-accepted-task-0152.md) · [Руководство](../docs/release-operator-guide.md).

## История назначения TASK-0151

**На момент назначения.** A129-01 закрыто в `main`. TASK-0150 вошла коммитом `bb81546ffce19ddea838ef7ad9ee3e96f6ca31df`, CLI подтвердил слияние. Все шесть обязательных проверок финального `1cfc47e` прошли с первой попытки. После слияния проверка исходного коммита по опубликованным метаданным GitHub прошла успешно. [Ревью](https://github.com/nmetluk/whois-watcher/pull/126#pullrequestreview-6320019865) · [CI](https://github.com/nmetluk/whois-watcher/actions/runs/49109329231).

Текущее назначение — [TASK-0151](tasks/TASK-0151-release-operator-guide.md), руководство по управляемому выпуску и откату. A129-02 остаётся открытым блокером аудита. [Issue #122](https://github.com/nmetluk/whois-watcher/issues/122) · [Отчёт архитектора](../docs/sessions/2026-12-13_architect-task-0150-accepted-task-0151.md).

## История назначения TASK-0150

**На момент назначения первого исправления.** Аудит TASK-0129 принят в `main`, merge `0416c365bd85dcc11e46c081f4204ec5dd0e964e`. Исполнителю назначена [TASK-0150](tasks/TASK-0150-release-required-checks.md). [Issue #121](https://github.com/nmetluk/whois-watcher/issues/121) · [Текущее назначение](ACTIVE.md).

Выпуск удерживают A129-01 и A129-02. Сначала дополняем автоматический допуск двумя обязательными результатами CI, затем исправляем порядок обновления и отката в руководстве оператора. A129-03 и A129-04 вынесены в TASK-0152 и TASK-0153. Диагностика нестабильности Release CI заведена отдельно в TASK-0154. Реальный мобильный Telegram остаётся непроверенным. [Аудит](audits/AUDIT-2026-12-13-service-core.md) · [Решения архитектора](../docs/sessions/2026-12-13_architect-audit-0129-remediation.md).

## История назначения TASK-0129

**На момент назначения аудита.** Принял TASK-0128, merge `7e84aab8a9c152004ebfce463687db41d47fd8f3`. CLI подтвердил слияние. Следующее назначение — [TASK-0129](tasks/TASK-0129-audit-service-core.md), независимый аудит WebApp, выпуска и восстановления. [Issue #119](https://github.com/nmetluk/whois-watcher/issues/119) · [Текущее назначение](ACTIVE.md).

На финальном `7cfee92` прошли 18 браузерных сценариев, 417 тестов фронтенда, 2 901 тест бэкенда, 210 проверок восстановления и 25 проверок выпуска. На всех трёх VDS подтверждён запуск Chromium. Первый экран проверен с тестовым SDK в браузере. Проверка на физическом телефоне остаётся открытой. [Приёмка](https://github.com/nmetluk/whois-watcher/pull/118#pullrequestreview-6317286328) · [Отчёт архитектора](../docs/sessions/2026-12-13_architect-task-0128-accepted-task-0129.md).

## История назначения и реализации TASK-0128

**На момент назначения TASK-0128.** TASK-0127 принята и слита в `main` коммитом `d4773d86bb8dba41f42db515a27264d1c0454940`. CLI подтвердил merge и записал `done`. Текущее назначение — [TASK-0128](tasks/TASK-0128-webapp-e2e.md), сквозные тесты WebApp. [Issue #117](https://github.com/nmetluk/whois-watcher/issues/117) · [Текущее назначение](ACTIVE.md).

На конечном коммите `1893bb4` зелёные все восемь проверок. Restore подтвердил содержимое пустой и заполненной баз через новые соединения и очистку тестовых ресурсов. Release прошёл на второй попытке, Restore на третьей. Ранее неустановленные исходы отмены и генерации графика остаются в журнале. Проверка восстановления выключена по умолчанию. [Приёмка PR #116](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6315971590) · [Итог CI](https://github.com/nmetluk/whois-watcher/actions/runs/49027405335) · [Архитекторский отчёт](../docs/sessions/2026-12-13_architect-task-0127-accepted-task-0128.md).

### Проверка первого экрана и среды CI

PR #118, коммит `e33fb62`. В независимом тестовом окружении архитектора 18 сценариев прошли и с локальным Chromium, и с отдельным процессом сервера Playwright. На третьем Linux VDS системный загрузчик остановил Chromium до старта тестов. Исполнителю назначена проверка браузера в официальном образе на всём пуле. [Ревью первого экрана](https://github.com/nmetluk/whois-watcher/pull/118#pullrequestreview-6316224298) · [Решение по окружению CI](https://github.com/nmetluk/whois-watcher/issues/117#issuecomment-7662341828).

## История TASK-0127 до приёмки

## Executor0127 resubmitted for review (2026-12-13 Europe/Moscow)

Repeated CLI submit verified published0d954889 after ALL8 code checks SUCCESS:
backend2901/frontend417/Restore210 (both REAL cases)/Release25native2691.37s.
PR116 ready/task in_review/validated_head_sha=0d954889. Separate status/session
commit requires ALL exact-final checks, including Restore AND Release; no
repeat submit for status SHA. [Current session](../docs/sessions/2026-12-12_task-0127-review-fix-r127-04.md),
[canonical final evidence](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7648490022).
R127-01/02/03/04 accepted/resolved by architect; FULL implementation acceptance
still requires final CI/review. Q127-01 exact180 helper/diagnostics implemented;
no other bounds/pins/policy changed. No merge/done/deploy/production/other tasks;
historical UNKNOWN/G1 residual/ARQ970 coupling preserved.

## Executor0127 Q127-01 implementation checkpoint (2026-12-12)

Architect accepted R127-04 on f22ff3b; all6 Linux controls and actual Restore210
passed, backend2890/frontend417 green. Release stopped before builder on
pinned tool downloads; five exact attempts/stages/exits preserved in Issue115.
[Q127-01](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7659093997)
approves ONLY download180 for both guards + bounded returned-byte diagnostics.
Ordinary merge1bee40e preserved claim/PR116/history; local controls/mutations
and limits in [current session](../docs/sessions/2026-12-12_task-0127-review-fix-r127-04.md).
Full new code/native→submit/status/final CI still pending; CLAIMED/DRAFT, no
acceptance/merge/done/deploy or further policy/resource changes.

## Executor0127 R127-04 review fix (2026-12-12)

[Review6314993223](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6314993223)
accepted/resolved R127-01/02/03 on cbe826b; new P1 installed-child lookup from
unrelated cwd is being fixed in SAME claim/branch/draft PR116. CLI returned
in_review→claimed; [new session](../docs/sessions/2026-12-12_task-0127-review-fix-r127-04.md).
Absolute installed Python entry/sibling paths with local sys.path bootstrap;
no cwd/env/relative-backup-path semantics changes. Fresh stdlib subprocess
controls avoid editable-install masking; real Linux execute/public backup
controls run in pre-app CI. New full code CI→submit→status→final CI required;
old3fc/cbe evidence is history, not verification of the new fix. Default-off,
G1-R01/02/970 coupling/historical UNKNOWN/production boundaries unchanged.

## Historical executor phase2 checkpoints (superseded by current review fix)

## Executor0127 phase2 started (2026-12-12)

Same claim/branch/draft PR116 after ordinary merge f126adf.
[Implementation session](../docs/sessions/2026-12-12_task-0127-implementation.md),
ADR050/design accepted-design with binding task/Issue amendments. New restore
implementation/tests pending, c1 baseline not rebranded. G1-R01/02 residual and
all-jobs970 ARQ coupling explicit, independent0129 input preserved. No production/
real SSH/stores/schema/host edits/other tasks or guessed historical cleanup.

Current implementation checkpoint: exactfe40 CI backend2820/frontend417 passed,
Restore stopped at operational-profile context after138 controls, no reference
hash/restore proof. Completed same-SHA Release retry22passed then the new G1
collector rejected a recreated role against stale bootstrap CID;4pidfd exits
and normal controller exit confirmed, not native acceptance. Revised code A
172d4a4 connects actual same-snapshot/concurrent SOURCE commit→newcluster restore
rehearsal, exact Redis fixture, role-proof-bound metadata and strict unknown-
exit guards. Compiled actual catalog and fresh complete CI still pending;
CLAIMED/DRAFT maintained. Details and honest local/Linux limits in session.

Completed66b exact CI: full old Release25native SUCCESS2938.60s plus actual G1
139→144 package nodes (u10+4dependencies, no changed/removed), offline-V/-G and
4pidfd exits. New Restore captured real40338ba6… catalog and Redis970 capability,
then correctly blocked missing reference; backend2fixture failures/2843passed,
frontend417passed. Code C09f556d binds captured JSON and fixes explicit SQL NULL/
data-stream cap, adds serial empty/populated restore cases. Full new restore/
current+final CI still pending; no ready/submit/validated SHA or acceptance.

## TASK-0127 — accepted-design D1–D6/G1–G3 (2026-12-12)

- [Gate6311607906](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6311607906),
  docs c1df9458826b7d024955381a3fd489dd967e8caa, all4actual checksSUCCESS:
  [CI48940204553](https://github.com/nmetluk/whois-watcher/actions/runs/48940204553),
  backend2647/417frontend/25native2649.66s. Full unchanged0114 baseline,
  не новый restore/capability proof. Initial download120s failure/retry сохранены.
- Same claim e42d3ae/branch/PR116/phase1 session, ordinary merge approving main,
  branch claimed metadata/history сохранить; ADR050/design→accepted-design с
  bindings task/Issue, новый phase2 session. Не новый claim/PR/merge/done.
- D1 ordinary0755/fallback/ONEdump/mixedlegacy+newkeep36 отдельно от enrichment;
  D4 fixed pg16-rowjson-copy-v1/18relation/SET/COPY/HMAC/compiled profile. Actual
  newcluster restore/newconnection/full bounded oracle/ownership/UNKNOWN/cleanup/
  truthful ops обязательны. Manual049 backup/3600/original snapshot отдельно.
- G1 exact Bookworm clientu10; G1-R01(60002/rekey) и R02(negotiation) accepted
  residual, НЕ patched/security-clean. Closed argv/privateoperator endpoint,
  future actual production server/backport/key/policy admission отдельно.
  G2 exact PG16.16/C/nativeamd64/directmanifest/nonroot999/targetnone/caps/source-
  Redis own ordinarybridge. ARM metadata не execution proof, no emulators.
  G3 specific660/960/agent900/CI30-25 + ALL-jobs upstream970 marker coupling,
  ordinary execution60/SQL047lease120 отдельно; actual ARQ/PTTL/loss guards.
- [Архитекторский отчёт](../docs/sessions/2026-12-12_architect-task-0127-design-gate.md).
  Scope/pins/resources/deadlines/test/production guards опубликованы в task main.
  No source/restore/tool/service/DDL/production experiments этим architect commit.
  0065/0128/независимый0129/143/147/план19 и historical0114 UNKNOWN сохраняются.

## История до gate0127 (не текущее назначение)

## Executor0127: phase1 proposal, gate pending (2026-12-12)

Отдельная чистая копия от0c85e946, published claim e42d3ae, TASK-0127 claimed.
[Design](../docs/restore-drill-design.md), proposed ADR050 и
[session](../docs/sessions/2026-12-12_task-0127-design-phase1.md): один concrete
вариант D1–D6, явные G1 transport/runtime, G2 isolated PG image/resources,
G3 per-function/agent/CI admission prerequisites. Только docs/handoff; actual
restore/product/schema/helpers/services/cron/tooling не реализованы/не запускались.
Draft PR/exact docs SHA/checks и канонический gate comment публикуются в
[Issue115](https://github.com/nmetluk/whois-watcher/issues/115).
Phase2 остановлена до письменного решения архитектора; нет submit/in_review/done/
validated_head_sha. Existing offline74tests passed, не новый restore proof.
Исторические UNKNOWN0114/production/0065/0128/0129/143/147 сохранены отдельно.

## TASK-0114 принят, следующее назначение0127 (2026-12-12)

- [Acceptance](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6311031413),
  [PR114](https://github.com/nmetluk/whois-watcher/pull/114), merge
  `d399e983c0df199ce7a243890e676ce70464ddee`. CLI done проверил merge.
  Final76eda052dc18a43525c914fbada6bcec09b698e4 все7checksSUCCESS:
  [CI48931919612](https://github.com/nmetluk/whois-watcher/actions/runs/48931919612),
  2647backend/417frontend/25native2846.41s, PG/Redis/migrations/lint/types/build/
  icons/Handoff/3VDS. R114-01/02 закрыты: fd-serialized takeover с fresh journal/
  current/child/plan checks и bounded actual live-index recovery. Независимо71
  root3.12/macOS cases passed, actual Linux concurrent controls в final native.
- Source/artifact/manual backup gates, durable ownership/journal/unknown, stop
  ALL actual roles, private readiness, compatible app/static rollback/047/048
  приняты в коде. CLIvalidated42a55c6 сохранён; final76eda05 только status/docs.
  Исторические db6a/253d75f cancellation UNKNOWNs и прошлые helper UNKNOWN
  остаются отдельно; normal successful rehearsal не cleanup/causality certificate.
- [TASK-0127](tasks/TASK-0127-backup-restore-drill.md) /
  [Issue115](https://github.com/nmetluk/whois-watcher/issues/115): только source/
  concrete design/ADR gate, один новый claim/branch/draft PR, без restore code/
  новых служб/DDL/production данных. Шесть групп решений в task, phase2 только
  после письменного approval архитектора.0065 offsite/encryption отдельно,
  143/147 unassigned, потом0128/независимый0129/остальные19 рекомендаций.
- [Архитекторский отчёт](../docs/sessions/2026-12-12_architect-task-0114-accepted-task-0127.md).
  Production/bootstrap/adoption/deploy/migration/restore/probes не выполнялись
  и этим назначением не разрешены; отдельное поручение и fresh verified manual
  backup остаются обязательными. Ниже сохранена история предыдущих checkpoints.

## История0114 до приёмки (не текущее назначение)

## Executor R114 fixes submitted — final status CI pending (2026-12-12)

Ready PR114/in_review; CLIvalidated42a55c691287e792a24154f4675943e6ff977364,
validated_head_sha stays code head. Full CI48927256160 all7checksSUCCESS:
2647backend/25dedicated-native skips,417frontend,25native2798.10s incl2new real
Linux process pre-app controls/full BOTH-loss/recovery/rollback/047receipt/048/
OCI/roles/Nginx/coldchart28795ms under unchanged caps. Source/component preliminary
review6310417726 no new comments; final independent acceptance pending.
[Session](../docs/sessions/2026-12-12_task-0114-review-fixes.md),
[canonical final status CI/evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7643786839).
Separate status/session head requires full checks; no repeated submit for status
SHA/no merge/done/deploy/production/next task. Old UNKNOWNs remain separate.

## Prior publication checkpoint (history)

## Executor R114 revised pair publication checkpoint (2026-12-12)

Genuine A e8aed5efd8e4428bb3d223cf4e50920b0c9344ff → B docs prepared locally,
both pushed together after119703d CI48922856947 completedSUCCESS(2632/417/23native).
Old green baseline does not close review R114-01/02. Same claimed/draft PR114,
[review-fix session](../docs/sessions/2026-12-12_task-0114-review-fixes.md).
Both revised snapshots include atomic fd exclusion/fresh journal/current/children
checks and local bounded live-index recovery. Six sensitive mutants restored;
365release units green on each3.11/12; same process controls in Linux pre-app group.
New full code/native/final CI pending, no submit before green/no done/merge/deploy/
production/next task. Prior validated5efaa31 and all UNKNOWNs remain historical.

## Executor TASK-0114 — R114-01/02 review fixes (2026-12-12)

[Review6310138129](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6310138129)
returned119703d for concurrent takeover and stale live-index acceptance. Existing
CI48922856947 not cancelled; no new push until its completion. Local CLIclaimed/
samePRdraft/new [session](../docs/sessions/2026-12-12_task-0114-review-fixes.md).
Real Store/process controls red DOUBLE_DISPATCH; real Native/valid receipts/
changed live bytes red in4recovery states. Narrow persistent fd exclusion plus
fresh run/current/child checks and bounded live-index observation added. No new
protocol/resource/operation/probe budget. Six mutations sensitive/restored;
365release unit tests pass on3.11/3.12 (22Linux-only skips), Linux pre-app process
controls/full revised native/code/final CI still mandatory. Old validated5efaa31
is historical, not validation of fixes. Old UNKNOWNs retained separately; no
merge/done/deploy/production/next task.

## Prior submitted checkpoint (history, returned by review)

## Executor TASK-0114 — submitted code, final status CI pending (2026-12-12)

PR114 ready, CLI submit validated5efaa31df923760e940b7cca79520a1b08ced6d1;
in_review, validated_head_sha stays code head. CI48916036943 full SUCCESS:
2632backend/23dedicated-native skips,417frontend,23native including actual BOTH
loss/recovery/rollback/047receipt/048/full OCI/roles/Nginx matrix. First native
chart helper outer120s unknown, unchanged fresh retry success; not sole-cause fix.
Cold actual chart31302ms/60s/.25CPU/384MiB/Pids128/normalPNG+expected send;
normal cleanup4pidfd exits, not closure of historical cancellation UNKNOWNs.
[Session](../docs/sessions/2026-12-12_task-0114-consumer-signals.md),
[canonical evidence/final status CI](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641799307).
Status/session commit requires full exact-head CI before final review handoff;
no repeated submit for status SHA/no merge/done/production/deploy/next task.

## Q114-12 — CI60/work55 + live Python capture approved (2026-12-12)

- [Proposal/evidence/prototype](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641568747),
  actual e01/native150415357499:19prebuild PASS, native profile never returned;
  work00:43:58.392993UTC→SIGUSR1signal01:28:58.397034 =2700.004041s. REAL45min
  cutoff, not known chart/Redis/cutover phase. Capture lost unfinished report.
- Approved ONLY release-contract hard50→60/work default45→55 and SAME pytest
  child -u/--capture=tee-sys +mechanical exact argv/comments/tests/docs. Current
  supersedes historical50/45; other jobs/operation/transport/resources unchanged.
  Python live progress observation-only, no journal/receipt/proof replacement.
- Cleanup01:28:58.425175/4pidfd exits01:29:23.794151/controller01:29:24.122837/
  jobcomplete01:29:29 BEFORE old hard01:33:42, actualmargin253s not minimum5min.
  Historical db6a/253d75f UNKNOWNs remain separate, not fixed/certified by this run.
- [Архитекторский отчёт](../docs/sessions/2026-12-12_architect-q114-12-ci-window-progress.md).
  Issue prototype reviewed as proposal, unpublished local files not inspected/
  tested/accepted. Source/components/live-stage-before-completion/expected failure/
  Linux controls then genuine pair/full unchanged native/current finalCI/review
  required. Same claim/draft PR114, no submit before full codeCI/merge/deploy/next.

## Executor Q114-12 — dated pre-approval question history

[Prepared question](../docs/sessions/2026-12-12_task-0114-ci-window-q12.md).
Exacte01c79b/native150415357499 reached actual2700s work timer;19pre-build
controls passed, unfinished profile progress lost with fd capture, no final
receipt/matrix proof. Normal cleanup4pidfd exits/controllerexit01:29:24/job
complete01:29:29UTC beforehard50. Both historicalUNKNOWNs remain separate.
One proposal ONLYhard60/work55 plus same-pytest live/unbuffered capture; at that checkpoint
50/45 NOTchanged. Visibility-only local prototype tested, not published/accepted.
Superseded by canonical Q114-12 approval above; original pending checkpoint: no newheavy retry only
to repeat knowncutoff, no separate docs cancel loop or transport/policy expansion.
Sameclaimed/draftPR114, no submit/validatedhead/ready/done/merge/deploy/nexttask.

## Executor Q114-11 source checkpoint (2026-12-12)

[Current implementation/session](../docs/sessions/2026-12-12_task-0114-consumer-signals.md).
Approved consumer import + CI entry INT/TERM/restore/repeated-cleanup fix prepared.
Fresh actual entry/real tiny child/deadline/shell→uv chain controls green on3.11/12;
5targeted mutants fail and are restored. Full3.12 unit2409/22Linux skips; extra
normal-cleanup guard targeted green, mypy201/hooks/style green. Actual Linux
pidfd full-entry controls mandatory before OCI/app stage; Mac not kernel proof.
Both db6a and253d75f cancellation UNKNOWNs unchanged. No new active-heavy cancel
experiment/docs-only cancel loop. Same claimed/draft PR114; new genuine pair/
full normal code/native/final CI/review pending, not submit/validated SHA/done.

## Cancellation addendum253d75f — отдельный UNKNOWN (2026-12-12)

- [Addendum](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637370828),
  docs CI48890673056/native150356061587 cancelled after Owned start. Work
  22:38:12.740871UTC/4child tests passed/cancel22:39:22.424319/orphan termination
  22:39:24/jobcomplete22:39:27; final controller cleanup/exit/pidfd receipt нет.
  253d75f UNKNOWN отдельно от db6a, не leak/absence/success. Natural9bc cleanup
  не закрывает ни один из этих cancellation outcomes;4tests не4pidfd exits.
- Root independently repeated2fresh Python3.12.13 actual main/work_budget +plugin
  sentinel before external work: inherited SIGINT ignored remains ignored,
  SIGTERM callable, SIGUSR1 restored. Source gap, not actual runner-cause proof.
- Before next heavy source/actual signal/owned-child controls; narrow CI-only
  explicit SIGINT+SIGTERM existing cleanup path/previous handler restore/
  repeat-cancel robustness allowed, no new process/deadline/resource/repair scope.
  Actual entry chain component proof required, GitHub cancellation not certified.
  No more docs-only active-cancel loops/skip gates; UNKNOWN history retained.
  Full native/receipt review pending. Same claim/draft PR114, no merge/deploy.

## Q114-11 — localized intent consumer import approved (2026-12-12)

- [Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637286893),
  actual9bc9ca2/native150329132131:1failed/4passed2554.97s,30s consume exec timed
  out at consume_imports, no consume_ready, NOT45min controller timeout. Remote
  exec-death/sole-cause not proved. First lost-static ack/ROLLED_BACK/strict no-store/
  old roles+SQL snapshot and second lost-schema ack/recover/resume ACTIVE/no repeated
  schema child/all role+SQL snapshot assertions passed before consume. Final
  receipt/post-restart completion/stale-delivery proof/verification not reached.
- Approved product touch ONLY src/tasks/whois_intents.py: SAME check_domain import
  deferred AFTER non-None Receipt guard, before original awaited call. Validation/
  session/SQL/receipt/CAS/parent_busy/registry/publisher unchanged. Meaningful fresh
  import guard+actual positive Receipt/valid stale PG/ARQ controls and mutation;
  preserve native seed7/stale6 real consumer/SQL snapshot, no fake/early-return fix.
- [Архитекторский отчёт](../docs/sessions/2026-12-12_architect-q114-11-consumer-import.md).
  Current50/45/consume30s/nested20s/per-operation/probe/CPU/helper bounds unchanged.
  Source/components/genuine pair/full native/code/final CI/review pending, not
  accepted implementation/submit/done/merge/deploy/next task. db6a UNKNOWN separate.

### Executor Q114-11 question — history, superseded by approval above

[Source/evidence/proposal](../docs/sessions/2026-12-12_task-0114-continuity-import-question.md).
Native150329132131 at9bc9ca2:1failed/4passed2554.97s; existing30s continuity
consume exec expires before consume_ready. First lost-static ack rollback/strict
no-store smoke and second lost-schema ack recovery/resume ACTIVE/roles/continuity
snapshot reached; receipt/actual stale consumer still unverified. NOT45min work
timeout. Backend2594/7 and frontend417 green; no full native acceptance.
Requested product touch outside Q9 exact list: move SAME check_domain import
inside check_domain_intent AFTER successful SQL Receipt claim, preserving all
protocol/policy/limits. At original checkpoint NOT implemented; explicit approval above now governs.
Same claimed/draft PR114, no submit/validated SHA/merge/done/deploy/next task.
Historical db6a UNKNOWN unchanged. Q10 approved50/45 and other guards retained.

## Q114-10 — CI-only window hard50/work45 approved (2026-12-12)

- [Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7635366693),
  actual277806e/native150284344892:1failed/4passed2021.98s, НЕ controller timeout.
  Worker+scheduler renewed readiness85.927s и bot initial72.662s returned; first
  seed/backup/schema/reset/static lost-ack/recover reached. Public rollback smoke
  failed401JSON без no-store, не auth/HMAC defect. Full native/rollback не verified.
- Approved ONLY ci.yml release-contract timeout40→50 и ci_release.py work_budget
  default35*60→45*60, corresponding comments/docs. Q4 values historical; другие
  jobs/per-operation/resource/protocol/runner/daemon/production limits прежние.
- Work33m57.858623s left62.141377s in35min, second mandatory scenario not started.
  Comparison не future lower bound/SLA;50/45 не fix HTTP или guaranteed pass.
  Nominal5min gap не minimum; record actual lifecycle/cleanup outcomes. Historical
  db6a UNKNOWN остаётся отдельно. Owned fixture documented map+always source fix
  ac8ac863 in scope, no strict smoke/product auth weakening; native green pending.
- [Архитекторский отчёт](../docs/sessions/2026-12-12_architect-q114-10-ci-window.md).
  Source/components/genuine pair/BOTH loss/recovery/rollback/047/048/full native/
  code/final CI/review ещё нужны. Same claim/draft PR114, no submit до full codeCI,
  no accepted implementation/done/merge/deploy/next task.

### Executor Q114-10 question checkpoint — superseded by approval above

[Concrete evidence/proposal](../docs/sessions/2026-12-12_task-0114-native-window-question.md):
native150284344892 at277806e failed public_auth/rollback_failed after actual401
JSON without no-store; accepted design/deployment map requires Nginx no-store.
Ordinary OWNED fixture projection corrected, auth and smoke guard unchanged.
Backend2593/frontend417/Handoff/VDS green; native1failed/4passed2021.98s, no full
release proof. All3 bootstrap readiness returned; seed/backup/schema/reset/static
ack recovery reached, second schema-ack/047-consume scenario not reached.

Separate requested decision: Release contract ONLY hard50/work45 instead of40/35.
First rollback smoke took33m57.86s of work, leaving62.14s for the still-required
second scenario. This is observed planning evidence, NOT an actual35min timeout
or proven future lower bound. At this original question checkpoint50/45 was
NOT approved/applied; explicit approval above now governs total CI window only. Same claimed/draft PR114, no submit/validated SHA/done/deploy/next task.
Q9 approval below still governs; ordinary source/components continue, full native
window decision goes to architect in Issue113. Historical db6a UNKNOWN retained.

## Q114-09 — managed resident inspection approved (2026-12-11)

- [Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7629885536),
  actual genuine A0a3c84b/Bc169f15 native150160878581:1failed/4passed1354.78s,
  original120s bootstrap timeout, EACH11starting/4busy/3charged timeouts/0positive.
  No renewal/fourth/direct full diagnostics. Worker/scheduler actual0.40/helper
  baseline+chart0.25; later bot/backup/reset cap paths NOT reached. Cold chart
  repeated29.503s/60s/one actual normal PNG+expected photo. No full release proof.
- Approved same CLI→private role-owned Unix IPC→fresh existing inspection body.
  Same fd server-owned until actual work/cleanup done incl to_thread; no cached
  healthy/extra CPU/proactive work. Typed DI lifecycle, same-UID peer/PID/start/
  nonce/path-inode guards, strict wire v1/requestId/absolute monotonic deadline,
  2admitted handlers/no queued FULL. No stdout/exit/Native argv change; preserve
  Settings/dotenv resolution/schema/reset/dump and all120/10/20+3full guards.
- Borrow same role engine/new session per observation, no per-probe dispose/
  clearing caches. Existing repository/SQL/DSN/fingerprint/Redis/bot predicates
  fresh; actual cancel/cleanup join, owner engine disposal only after inspector.
- [Архитекторский отчёт](../docs/sessions/2026-12-11_architect-q114-09-resident-inspection.md).
  Source/components/fatal+lock+deadline+slot controls/genuine pair/full native/code/
  final CI/review pending. Source not implemented/accepted. Same claimed/draft
  PR114, not submit/done/merge/deploy/next task. db6a UNKNOWN preserved separately.

### Executor Q114-09 question checkpoint — superseded by approval above

Current c169f15/native150160878581: actual Q8 worker/scheduler0.40 and separate
baseline/chart helpers0.25 confirmed. Cold actual ARQ chart29.503s/60s/one normal
PNG+send again passed. Full native1failed/4passed1354.78s: same bootstrap120s,
each11starting/4busy/3charged timeout/0positive, no renewal. ARQ/markers present
but not readiness. No further CPU/timeout expansion or unchanged heavy retry.
[Concrete proposal/evidence](../docs/sessions/2026-12-11_task-0114-resident-inspector-question.md):
same fresh repository/SQL/Redis/identity predicates in existing role via bounded
private Unix IPC; stdlib client/same external CLI wire, authoritative server-owned
same fd-lock and typed managed lifecycle. This is a new protocol/lifecycle question,
not implemented at this question checkpoint; explicit Q9 approval above now governs. Current2517backend/417frontend plus
Handoff/3VDS green; native not green. Sameclaimed/draft PR114, no submit/validated
SHA/done/merge/deploy/production/next task. Historical db6a UNKNOWN retained.

## Q114-08 — fresh-owned runtime CPU allocation approved (2026-12-11)

- [Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7627650601),
  actual cf23709/native150114512474: first cold Q7 chart29.590s/60s at0.25CPU/
  384MiB/Pids128,1completed/0failed/1photo/decoded PNG1428x918/57038bytes.
  Source/log proof inspected; component positive, full native1failed/4passed1433.38s.
- Следом genuine previous-A bootstrap120s timeout:13starting+1charged timeout/
  0positive EACH worker/scheduler, no renewal. Late own markers/ARQ startup не
  positive snapshot; recorded throttling/OOM0 не sole-cause/resource-fix proof.
- Approved ONLY fresh-owned runtime bot/worker/scheduler0.40CPU, прежние384MiB/
  Pids128; отдельно создаваемые helper containers ALL0.25 including inherited
  bot/worker compose-run paths. Exec children share role/data quota, не отдельную.
  Steady1.90CPU не peak/global2CPU hard proof: existing one-helper overlap2.15
  явно учтён. Existing runner-unit2CPU/6G/2048 unchanged; container cgroup parent
  coverage не доказано. No runner/daemon/prod/Target policy changes.
- [Архитекторский отчёт](../docs/sessions/2026-12-11_architect-q114-08-owned-runtime-cpu.md).
  Actual caps/closed helper selection/tests/genuine pair/full native/code/final CI/
  review ещё нужны. Same claim/draft PR114, no submit/done/merge/deploy/next task.
  db6a historical UNKNOWN complete cleanup не подменять другим successful run.

### Executor Q114-08 question checkpoint — superseded by approval above

Current cf23709/native150114512474: Q7 actual cold ARQ job PASSED29590ms/60s,
normalPNG1428x918/1expected send at unchanged0.25CPU/384MiB. Next boundary:
bootstrap worker/scheduler readiness120s,13certified starting+1charged timeout
each,0positive/no renewal. Captured markers/ARQ startup later exist; throttling
observed/OOM0, sole cause not established. Full native1failed/4passed1433.38s;
ordinary2489backend/417frontend/Handoff/3VDS smokes green, not full code CI green.
[Concrete question/evidence](../docs/sessions/2026-12-11_task-0114-runtime-probe-cpu-question.md):
recommend owned long-lived bot/worker/scheduler0.40CPU only, helpers stay0.25,
runner-unit limits and all deadlines/health predicates unchanged; original
aggregate claim corrected by canonical approval above. No resource/source
change at the question checkpoint; explicit approval above now governs. Sameclaimed/draft PR114;
no submit/validated SHA/done/production/next task. Q7 approval below is retained;
Q8 is a new bounded-resource question, not reopening the approved lazy-chart touch.

## Q114-07 — localized lazy chart import approved (2026-12-11)

- [Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7624104642),
  source d362f3e/native150035762607: readiness_timeout1failed/4passed1186.55s,
  no first marker/positive/renewal frame.14certified starting +1charged timeout
  per role в final locals; earlyQ5/build/readback/baseline migrations прошли.
- Actual0.25CPU/384MiB:25.10/24.97% CPU,174.7/169MiB, recorded throttling и
  OOM/OOM-kill0. Cgroup включает probes; Matplotlib cache fallback в logs, но
  нет isolated attribution/stack/доказательства единственной причины.
- Approved product touch charts.py: lazy Matplotlib/Agg/pyplot/DateFormatter
  в existing render worker thread, fallback там же. Сохранить API/PNG/data/
  layout/call model/cron/job60s/caps/dependencies/cache policy. Fresh real cold
  first eligible existing ARQ chart+actual non-placeholder PNG/controlled send
  обязан уложиться60s при0.25CPU/384MiB; swallowed error/None не success.
- [Архитекторский отчёт](../docs/sessions/2026-12-11_architect-q114-07-lazy-charts.md).
  Scope approval, не implementation/native acceptance. Same claimed/draft PR114;
  source/components/genuine revised pair/full native/code/final CI/review ещё
  нужны. No production/next task; Q1–Q6 и остальные protected guards сохраняются.

### Executor question checkpoint — superseded by approval above

Actual d362f3e/native150035762607:1failed/4passed1186.55s, original120s
readiness_timeout. Q6 certified starting14per role now works, no positive marker.
Observed own roles at0.25CPU with throttling, no OOM counters; logs show Matplotlib
cache permission fallback. Actual source registration imports charts/Matplotlib
before admin-channel guards; isolated import sentinel confirms this linkage.
No sole native root cause claimed. [Concrete question/proposal](../docs/sessions/2026-12-11_task-0114-cold-chart-import-question.md)
requests narrow lazy Matplotlib imports inside existing to_thread render/fallback,
with unchanged API/cron/60s job/resources and first-use PNG compatibility gate.
Charts product code was unchanged at this question checkpoint; approval above now governs. Same claimed/
draft PR114,2468backend/417frontend ordinary green, no submit/acceptance/done/
production. Q1–Q6 approved guards remain; previous sections are preserved history.

## Q114-06 — private probe IPC/budget semantics approved (2026-12-11)

- [Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7620508696),
  source proposal4f8db94/docs-only, actual79f02a2/native149949591950:
  readiness_timeout1failed/4passed1407.45s после earlyQ5/builds/baseline migrations.
  Scheduler real ARQ/health/marker, workerRunning/no marker, diagnostic probe10s
  timeouts. CPU/OOM cause не измерена, readiness/complete verification нет.
- Одобрены same CLI/light explicit-managed entry/delegate unchanged async guards,
  private fd flock before imports, closed starting/busy/full managed_probe IPC.
  Binding fatal inspect exit2 mapping нужен для immutable/unsafe/unknown errors,
  не catch-all transient retry. Exact counters:3controller full/role TOTAL across
  call frames incl successes/timeouts, no fourth; cheap certified preconditions
  paced1s, no healthy cache. Existing background health cadence unchanged и не
  источник free positive evidence; shared flock caps concurrency, не lifetime3.
- Original120/smaller caller deadline; один overall20s renewal from complete
  first frame INCLUDING >6s TTLwait/exec/parse. No late acceptance/reset counters/
  process-identity fallback. Counter reserved before dispatch, unknown outcome
  charged; no assumption remote exec died after CLI timeout/lock stealing.
- [Отчёт/primary sources](../docs/sessions/2026-12-11_architect-q114-06-private-probe.md).
  Unpublished prototype не читался/не тестировался reviewer;190component proofs
  только report автора, не verified native. Source publication/fatal/counter/clock/
  process tests и оба real candidate images с новым probe обязательны, затем
  full native/code/final CI/review. Same task/branch/draft PR114, не accepted/
  submitted/merged/done/production. Q1–Q5 и прочие guards сохраняются.

## Q114-05 — CI-only Nginx ingress approved, C1 re-reviewed (2026-12-11)

- [Proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7616561883),
  actual e48/job149880931641/run48755256005:1failed/4passed765.55s, Nginx
  Running=true/Ports8088+8089null, before migration/readiness/no verification receipt.
  Ordinary2391backend/417frontend/7native skips отдельно, не paired proof.
- Одобрены только fresh synthetic CI/rehearsal allocation: existing internal owned
  backend/data/helpers; additional ordinary ingress толькоNginx; existing2random
  127.0.0.1 host bindings. Exact network IDs/name/kind/UUID persist before start,
  pre-create intent/lost-ack UNKNOWN, strict membership/empty-member/no foreign
  deletion; early actual bounded capability before heavy builds. No host/daemon/
  production topology changes. Nginx normal egress capability записана явно.
- [Отчёт/primary sources](../docs/sessions/2026-12-11_architect-q114-05-nginx-ingress.md).
  Internal-only cause на runner не доказана отдельным experiment; docs/report
  supporting, не claim универсального Docker поведения. Реальный small positive
  и полный paired/native matrix ещё нужны, previous pins/40-35/resources прежние.
- C1 specific historical fallback re-reviewed7434660/currente48: no discovery/
  removal, independent pure mock+4targeted unit controls PASS. [Reply](https://github.com/nmetluk/whois-watcher/pull/114#discussion_r4886100968),
  thread resolved. Исправление в working PR, не в main/production. Full TASK-0114
  не принята/не merged/done. Main task approval/STATE canonical, branch checkpoint
  dae63d7 — история вопроса; ordinary merge без rewind состояния/force push.

## Q114-04 — bounded CI window approved, C1 cleanup finding (2026-12-11)

Executor Q114-06: actual79f native149949591950 reaches scheduler ARQ/marker but
both direct probe children timeout10s; worker still lacks marker. No measured
CPU/OOM cause or readiness success. Proposed D5 light negative/single-probe entry
and exact starting/busy vs3full-check/20s-renewal accounting need decision:
[proposal/evidence](../docs/sessions/2026-12-11_task-0114-private-probe-refinement.md).
Source prototype is local/unpushed; no proposed variant native run. Sameclaimed/
draft PR114,2417backend/417frontend green; fullnative still failed.

Executor question [Q114-05](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7616561883):
actuale48d91d/native149880931641 proves own NginxRunning=true with null host bindings
on internal-only network, before migration/readiness. Proposed CI-only Nginx ingress
bridge/exact persisted own network identity requires architect decision; not implemented.
Taskclaimed/PR114draft; ordinary2391backend/417frontend green, fullnative not passed.

- [Request](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7614753411)
  и [report](../docs/sessions/2026-12-11_architect-q114-04-ci-window.md).
  Actual71895e9/job149836284782: app export done, app/profile FAILED12m54s,
  next tiny consumed old15min window. Это не success. Diagnostic1e77539/-x
  остаётся на20/15 до решения; первичный defect исправляется независимо.
- Одобрены ровно timeout values Release contract40min hard/controller35min,
  без других job/resource/operation deadline/guard изменений. Nominal5min gap
  не гарантирует actual5min после setup; observed timestamps/controlled cleanup
  до hard limit обязательны. До полного real native/final CI нет acceptance.
- Независимый spot-check source1e77539 нашёл C1 P2 historical network cleanup
  heuristic. [Review6295570289](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6295570289).
  Pure autospec-mock: missing events+unknown UUID/time/name/version network без
  own identity evidence всё равно вызывает removal helper. Реальных Docker/
  удалений reviewer не выполнял. Exact known-own record обязателен; без него
  automatic repair отключить, UNKNOWN/report, не угадывать. Meaningful positive/
  negative guard regression до acceptance. Это existing-boundary fix в той же
  task/branch/draft PR114, не новая cleanup permission или complete code review.

## Q114-03 — явный OCI runtime identity adapter approved (2026-12-11)

- [Proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609941396),
  actual ccaec10/job149744431515/run48714105253: rootless OCI export/validated
  graph/load rc0 есть, inspect Id+Descriptor.digest=platform-manifest217428…,
  config96a0bd… не runtime lookup ID. Прежний guard красный, Compose success
  не заявлен. Первоначальное D1 config-ID-only предположение слишком общее для
  observed containerd mode, что подтверждает primary Moby inspect source.
- Одобрен required closed docker-containerd-platform-manifest-v1 adapter во
  всех release paths, exact runtime descriptor отдельно от sealed config;
  independent bounded streaming daemon save/readback полного graph и actual
  container.Image match. No retag/archive fallback/engine change. Noncircular
  identity/strict EOF+child exit/caps/missing blob/unknown store/failure/cancel/
  cleanup/receipts controls в task. Полный native CI proof ещё требуется.
- [Отчёт](../docs/sessions/2026-12-11_architect-q114-03-runtime-identity.md),
  branch/task/PR114 прежние claimed/draft, не acceptance/submit/merge/done/
  production. Q1/Q2 CI-only tooling и все остальные phase2 guards сохраняются.

## Q114-02 — job-local rootless CI tooling approved (2026-12-11)

- [Proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609034134),
  [отчёт/primary sources](../docs/sessions/2026-12-11_architect-q114-02-rootless-ci.md).
  Actual readonly job149721304701/run48707164227: existing protected RootlessKit
  3.3.0/hash9a7693, slirp/UID-map helpers present, daemon rootless+containerd,
  Compose version fails125. Builder ещё не запускался; это не green native gate.
- Одобрен CI-only BuildKit0.35.2 +missing Compose5.8.1 с exact SHA/bounds,
  existing protected RootlessKit/slirp/normal process sandbox/private namespaces/
  socket/remote driver. Existing Docker daemon/import/store/host policy прежние.
  Q2 расширяет Q1 только build phase, не production/CLI auto install.
- Child allowlist сохраняет nonsecret RUNNER_TRACKING_ID для orphan cleanup;
  не GH/SSH secrets. PID/start/namespace ownership, explicit bounded cleanup/
  mapped-UID state/cancel evidence обязательны. Не unconfined/privileged/no-process-
  sandbox/host mutation/skip/fallback. Native OCI load/Compose positive control
  должен реально пройти, capabilities field не proof. Все pins/guards в task;
  task/branch/draft PR114 прежние, submit/acceptance пока нет.

## Q114-01 — ограниченная CI tooling адаптация (2026-12-11)

- Actual native job149712145200/run48704508202 на510139e: missing docker buildx,
  exit1 до build resources. Это не green и не release protocol proof. Одобрен
  только job-local checksum-pinned Buildx0.39.1 CLI plugin; exact asset/SHA и
  endpoint/context/private config/cleanup/remaining OCI constraints в TASK-0114.
- [Вопрос](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7608599587),
  [отчёт/primary sources](../docs/sessions/2026-12-11_architect-q114-01-buildx.md).
  Не менять runner provisioning/daemon/store/privileged mode/production. Docker
  driver не обеспечивает OCI exporter по primary docs; plugin не считается
  решением этой границы. Новый builder — отдельный точный proposal до расширения,
  independent stdlib/runtime work продолжается. Task/PR claimed/draft, не submit.

## Release design gate и назначение phase2 — 2026-12-11

- [Review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6292222115)
  exact docs head `15b7bce1369517922928ef511b578fadd398b3d8`, inspected main
  `eb79f07758fae4ad71516455e3d78a1fa51a80a7`.
  [Отчёт](../docs/sessions/2026-12-11_architect-release-design-gate.md).
  Claim8610726/branch/PR114 сохранить; main metadata исходная до merge,
  working claimed/PR/session в branch. Не новый claim/ветка/PR.
- Одобрены D1 sealed platform paired bundle/non-circular identity; D2 stdlib
  portable control/private Linux agent/journal/explicit unknown recovery;
  D3 separate manual dump/3600s identity+hash+TOC gate; D4 maintenance/all-old-writer
  stop/identified migration/writers→bot→static→checks; D5 minimal private role/
  nonce/schema/native health renewal; D6 compatible app rollback/048 taint-reset/
  UNMANAGED HOLD. Никаких automatic DB restore/downgrade/zero downtime/RPO promises.
- Binding refinements: typed exact verification receipts/source-vs-artifact gates
  без CI self-dependency/bypass; no new required dev env, diagnostic roles only;
  private loopback Nginx check без public header/query bypass; durable children/
  taint across runs, backup renewal сохраняет original recovery snapshot;
  bounded low-space fixtures/cleanup только своего, real controlled positive/
  guard/OCI/PG/Redis/Nginx evidence. Narrow release-test CI job допустим только
  с прежними VDS/fork routing/permissions/timeouts/resources, не deploy workflow.
- Exact docs-head CI48700862788/Handoff48700862781 SUCCESS:2241backend(440.38s)/
  417frontend/PG/Redis/baseline migrations/Ruff/Black/mypy193/lint0/types/build/
  icons, actualNode22.23.5/npm10.9.9. Это baseline, не proposed protocol test.
  Reviewer прочитал source deploy/Compose/WorkerSettings/webhook/build/static
  и frozen ARQ health API, diff ровно5 разрешённых docs/handoff файлов;
  validate146/diff чистые. Новых runnable tests/helpers/DDL не запускал.
- [TASK-0114](tasks/TASK-0114-unified-release.md) теперь разрешает phase2 в той же
  ветке: ordinary main merge, branch ADR/design accepted-design с refinements,
  новый implementation session, permitted scripts/agent/narrow lifecycle/probe/
  build/packaging/static/repository/test/docs scope. Draft до implementation/code
  CI; ready/submit/status/final CI/review. Не мержить docs как done0114.
- Schema/models/auth/admission/active Limits/SDK/047/048/runtime locks/engines/
  assets/runner policy и existing2241/417 guards сохранить. Production/live
  network/mobile/restore/bootstrap/adoption/deploy не выполнялись и не поручены.
  0127/0128/независимый0129/conditional143/147/план19 сохранены. Future production
  требует отдельного поручения и fresh verified manual pg_dump.

## Приёмка0113 и назначение0114 — 2026-12-11 (история)

- [Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291825541)
  принял final `57f184e71d81102983161e4f4e0a3c14345af8d5`, code
  `083713e40a716215219051e27c57db398c777592`, merge
  `764889eac8f7f9872a4bf3610b13a7f1a2551085`. CLI done подтвердил merge.
  [Отчёт](../docs/sessions/2026-12-11_architect-accept-task-0113.md).
- Exact-head CI48694859516/Handoff48694859509:2241backend/417frontend/PG/Redis/
  migrations/lint/types/build/icons SUCCESS, actualNode22.23.5/npm10.9.9.
  Независимо reviewer3.12 targeted109 +HTTP/card2+fetch1,3.11 targeted141;
  Node26lint0/417tests/tsc/build/icon; validate146/diff чистые. Локальный полный
  PG/Redis reviewer не повторял, inspected exact-head logs всех11freshness PG cases.
- R113-01 UTC asOf/server coherence без phone clock coupling; R113-02 parsed
  char composition/whole blocks/actions/document fallback/controlled errors;
  R113-03 actual Settings по всем card callers. Все3закрыты. Schema ровно5nullable
  columns/one revision, ADR047/auth/rate/active Limits/SDK/locks/VDS/assets сохранены.
- Новое единственное назначение [TASK-0114](tasks/TASK-0114-unified-release.md) /
  [Issue113](https://github.com/nmetluk/whois-watcher/issues/113): только фаза1,
  concrete release manifest/CLI/backup/cutover/smoke/failure/rollback contract,
  proposed ADR и один draft PR/claimed. Source-only docs, не scripts/product/
  workflows/schema/tests implementation. До письменного gate не submit/in_review/
  done/validated SHA. Phase2 в той же task/branch/PR после отдельного approval.
- Production/migration/deploy/restore/live network/mobile/Windows/EXPLAIN не
  выполнялись и не поручены. Future production требует отдельного поручения и
  fresh verified manual pg_dump. Restore0127/e2e0128/отдельный0129, conditional
  143/147/план19 и history0111 сохраняются. GO146 не production-ready утверждение.

## Первое phase2 review — 2026-12-11 (история)

- [Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291360426)
  exact head `9179aba60d898111dbfa424b38d0c1bdb8bc240c`;
  [отчёт/evidence](../docs/sessions/2026-12-11_architect-task-0113-review.md).
  Не merged/done, PR112 draft. Branch task in_review→claimed CLI исполнителем,
  main task metadata до merge исходная; новый claim/ветка/PR не нужен.
- CI exact head2218backend (437.94s)/406frontend/PG/Redis/migrations/lint/types/
  build/icons/Handoff зелёный, actualNode22.23.5. Независимо reviewer3.12
  99targeted tests, Node26 lint0/406tests/build/icon, validate146/diff чистые.
  Full local PG/Redis reviewer не повторял, inspected migration/writer/test matrix.
- Temporary ordinary regressions: R113-01 тот же actual HTTP producer success
  accepted при client server+60s, invalid_response при server-60s; R113-02
  actual bot sender4105parsed/4295raw vs payload3105; R113-03 RUEN bot/API DNS-off
  mismatch. Временные файлы удалены, product diff отсутствует. Green CI не
  покрывает эти случаи; false positive из unrelated mismatch не засчитан.
- Назначены fixes всех3 в том же PR: required read DTO asOf server reference
  (не DB), coherent guards без Date.now; narrow safe message budget/composition;
  formatter active DNS flag parity. Schema5cols/one revision unchanged, design/
  ADR/fixtures update в разрешённом scope. Preserve migrations/atomic receipt/
  queries/privacy/auth/rate/SDK/locks/workflows/CI и все2218/406existing tests.
- Новый review-fix session, ordinary main merge/CLI board, meaningful red→green,
  full code CI/ready/submit/status/final CI/review. Без self-merge/done/production/
  deploy/следующая задача. Conditional143/147/0114/0127/0128/общий0129/план19
  сохранены. Future production требует отдельного поручения и verified pg_dump.

## Назначение после freshness design gate — 2026-12-11 (история)

- [Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6290498508)
  exact docs head `8ef48e64194e2237353e1157965c57f141bf9b06`, inspected main106344e.
  [Отчёт архитектора](../docs/sessions/2026-12-11_architect-freshness-gate.md).
  Draft PR112/task claimed на рабочей branch; новый claim/ветка/PR не нужен.
  Main task metadata остаётся исходной до merge PR, текущие claim/PR — в ветке.
- Одобрены шесть групп design:5nullable metadata columns/closed CHECK/no backfill;
  retained completed result/last-success/partial/DENIC/no_https distinction;
  narrow writers/types/repositories/first-failure/facade provenance;
  tracked-only typed DTO/own-intent/bounded reads; readonly card/bot/RUEN/TZ/
  privacy; coordinated rollout/rollback+metadata invalidate before re-enable.
  Уточнены clean legacy read-only evidence vs unknown/never, V1 contradictory
  data не healthy, все shaping callers/строго1added batch intent query.
- Source review подтвердил email failure clock gap и first-missing SSL/email
  UPDATE-only gap; snapshots/success columns уже есть. Baseline exact-head
  CI2140backend (378.72s)/392frontend/PG/Redis/migrations/lint/types/build/icons/
  Handoff зелёный, actualNode22.23.5. Это не execution proposed schema/DTO.
- Опубликован конкретный phase2 task scope: обычный merge origin/main в ту же
  ветку/claimed metadata, наbranch ADR048 accepted-design+review refinements,
  новый implementation session. Допущены models/одна migration/narrow workers/
  repos/types/facade/callers/DTO/API/UI/formatters/locales/meaningful tests.
  Draft до полного implementation/code CI; ready/submit/status/final CI/review.
  Самостоятельно done/merge/production/deploy не разрешены.
- Scheduler/notice/ADR047 protocol/auth/rate/active Limits/dependencies/locks/
  VDS/forks/assets/engines/следующие задачи не менять. При новом материальном
  schema/protocol departure — precise Issue question до расширения.
  Conditional143/147/0114/0127/0128/общий0129 и план19 сохранены. Production/
  live network/load не входит; future deploy требует отдельного backup gate.

## Назначение после SDK cleanup — 2026-12-11 (история)

- Принят final head `ec5f552138950ada0b50ecb53afc72c512a188f3`, merge
  `410f2ec9fd2a7e4a63bc8d41ae88f74fa897730f`, CLI done подтвердил merge.
  [Review](https://github.com/nmetluk/whois-watcher/pull/110#pullrequestreview-6290111450),
  [приёмка](../docs/sessions/2026-12-11_architect-accept-task-0149.md).
- A146-02 закрыт: owned idempotent theme/BackButton disposers возвращаются
  App effects, exact instance/callback/receiver capture/active guard до off,
  foreign handlers сохранены. Partial/no-off/throwing methods безопасны,
  физическое удаление без off не обещается.12 новых actual App/fetch/Set/event
  tests +380 прежних, RUEN/native back/card/menu/tab/StrictMode/stale/remount.
- Final exact-head CI2140backend (350.69s)/392frontend/lint0/types/build/icons/
  PG/Redis/migrations/Ruff/Black/mypy и Handoff зелёные; actualNode22.23.5.
  Независимо reviewer Node26 lint0/392tests/tsc/build/icon/validate146/diff прошли;
  full local PG/Redis повторно не запускался. Runtime/locks/CI/backend/schema
  не менялись. Mobile Telegram/production smoke не заявлен.
- Оба low findings audit146 теперь закрыты в main. Возвращаемся к service-core
  очереди плана, назначена только TASK-0113 / Issue111, **ФАЗА1 design gate**.
  Field/writer/caller matrix уже имеющихся success/attempt/next/error полей,
  truthful DTO/state/UX/timezone/privacy/parent routing; concrete schema либо
  доказанный no-migration вариант/backfill/null/rollout/test decisions.
- Только docs/freshness-design.md/proposed ADR/session/свой task+INDEX; никаких
  product/schema/tests/workflows/locks/new DDL до отдельного gate approval.
  Task claimed/PR draft/ADR proposed, без submit/in_review/done/validated SHA.
  Фаза2 после решения в том же task/branch/PR. История0111/notification-clarity
  остаются в плане без назначения;0114/0127/0128/общий0129 сохранены.
- Conditional143/147 open/unassigned. Production/миграции/deploy/live network
  probes не выполнялись и не поручены; future production требует отдельного
  поручения и свежего verified pg_dump. GO146 не снимает release/backup gate.

## Назначение после active settings Limits — 2026-12-11 (история)

- Принят final head `eb8b2926149ad48fae8d339de7111cbf6dac6239`, merge
  `105dcc454fd00c8f8707e88ecaba50e2adaccc27`, CLI done подтвердил merge.
  [Review](https://github.com/nmetluk/whois-watcher/pull/108#pullrequestreview-6289760314),
  [приёмка](../docs/sessions/2026-12-11_architect-accept-task-0148.md).
- A146-01 закрыт: общий settings handler использует active WEBAPP_LIMITS и
  lazy global fallback; сервис/policy/DTO/auth/admission не менялись.17 cases
  обеих public factories/signed HTTP/active-vs-global/границ/DTO/no-write/
  aliases/null/false/toggle/fallback/401-429-503 сохранены. Независимо frozen
  3.12 settings/auth/IDs/bulk205passed (15.30s), fresh3.11 -Werror signed2passed.
- Final exact-head CI2140backend (343.24s)/380frontend/lint0/types/build/icons/
  PG/Redis/migrations/Ruff/Black/mypy и Handoff зелёные; actualNode22.23.5.
  Full local PG/Redis reviewer не повторял, executor/CI limitations сохранены.
- Назначена только TASK-0149 / Issue109: owned theme disposer→App cleanup и
  проверка соседнего BackButton lifecycle, actual App/StrictMode/Set/event
  delivery/idempotency/SDK capture/partial fallback без product UX redesign.
  Dependencies141/146/148 done; clean main/hooks/frozen/claim/одна ветка/PR.
  Runtime graph/locks/assets/engines/backend/auth/rate/outbox/CI policy сохранить.
- A146-02 open до приёмки0149. Conditional143/147/план19рекомендаций/общий0129
  сохранены, следующие задачи не назначены. Production/миграции/deploy/реальный
  mobile Telegram smoke не выполнялись; future deploy требует отдельного
  поручения и свежего verified pg_dump.

## Назначение после независимого аудита — 2026-12-11 (история)

- Принят final head `626bf9e2e7644c9d47be66d1b3c3cbb8be3bf70f`, merge
  `b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`. Audited main
  `3fed1e84256feeb0ea9fe1be40e27f6de0b056e6`; только audit/docs/task/INDEX.
  [Review](https://github.com/nmetluk/whois-watcher/pull/106#pullrequestreview-6289174994),
  [audit](audits/AUDIT-2026-12-11-webapp-remediation.md),
  [приёмка](../docs/sessions/2026-12-11_architect-accept-task-0146.md).
- Матрица F01…F08/ADR047/import/admission/frontend/deps/handoff/CI принята с
  указанными limitations. Новых critical/high/medium не подтверждено, GO только
  для проверенного remediation scope; не production/release permission.
  Exact-head CI2123 backend (329.46s)/380 frontend/lint0/types/build/icons/
  PG/Redis/migrations/Ruff/Black/mypy и Handoff зелёные; actual Node22.23.5.
- Архитектор независимо повторил обычные temporary regressions: A146-01 оба
  PATCH при active3/global100 дают200 вместо400/DTO100; A146-02 после StrictMode
  mount callbacks2 вместо1, после unmount2 вместо0. CSV CR/LF/CRLF3passed.
  Временные файлы удалены, product diff отсутствует. Project/lock hashes и
  scoped inventory counts проверены; full local PG/Redis автора не повторён.
- Созданы CLI TASK-0148 (A146-01) и TASK-0149 (A146-02). Назначена только0148 /
  Issue107 прежней отдельной исполнительской сессии, не автору аудита.
  Active settings config/lazy fallback/public factories/signed HTTP/DTO/guards;
  policy/schema/auth/rate/outbox/locks/workflows/production не меняются.
- TASK-0149 open/unassigned до приёмки0148; conditional143/147 и план19/
  TASK-0111…0131/общий0129 сохранены. A146-01/02 остаются open до merge fixes.
  Реальные Windows/mobile Telegram/production/runner controls/restore/EXPLAIN
  не заявлены выполненными; future deploy требует отдельного поручения и backup.

## Назначение после Node dev refresh — 2026-12-11 (история)

- Принят head `a6b437012c35480aac85281de5bb4c96d3b81ce4`, merge
  `1073f1e8a5037ce6e57376760b02ca271deace23`. Exact-head CI2123 backend/
  380 frontend/lint0/build/icon/PG/Redis/migrations/Ruff/Black/mypy/Handoff success.
  [Review](https://github.com/nmetluk/whois-watcher/pull/104#pullrequestreview-6288690431),
  [отчёт](../docs/sessions/2026-12-11_architect-accept-task-0145.md).
- Независимо сверены25 primary GHSA/ranges/severity и отсутствие withdrawn,
  runtime5lock entries/resolved/integrity/constraints идентичны; browser target
  es2020/config/source/tests/workflows/Python graph сохранены. 3dev bounds и
  supported upstream graph, engines допускают прежний22.22.2/CI22.23.5/local22.24.
  Frozen reviewer Node26 npm ci strict engines/peers/ls/full+omit-dev audit0known,
  lint0/380frontend/tsc/build/icon/validate144/diff проходят. CI actual22.23.5
  отдельно подтверждён логами, full backend локально не повторялся.
- Vite8.4.2/ESLint10.16/typescript-eslint8.75,18 affected nodes/25GHSA→0known
  scoped records, без overrides/ignores/force/удаления tools/tests. Это не
  отсутствие новых рисков или production-ready. Conditional143/147 сохраняются.
- Назначена только TASK-0146 / Issue105, НОВАЯ отдельная audit session после
  авторов реализаций. Clean main/hooks/claim/одна ветка/PR, actual audited SHA,
  independent source/ordinary bounded synthetic regressions/primary metadata.
  Только audit/docs/свой task+INDEX/session; findings без fixes/новых задач.
  Product/schema/workflows/locks не менять. Production/external/load/Telegram
  network/эксплуатационные эксперименты не входят; limits записать явно.
- Исходные F01…F08 и dev144/145 приняты в main; их closure/green CI не вывод
  нового аудита. План19рекомендаций/conditional143/147/общий0129 сохранены.
  Production/deploy/миграции не выполнялись и не поручены; future release и
  verified backup gate остаются.

## Назначение после Python dev refresh — 2026-12-10 (история)

- Принят head `1fc0a151f539df3477d3c5046e6663253375b252`, merge
  `88389d8f3e7adc14bb636242f02c286ace1a00b5`. Exact-head CI2123 backend/
  380 frontend/lint0/build/PG/Redis/migrations/Ruff/Black/mypy/Handoff success.
  Независимо frozen3.12 strict -Werror122 tests+CallSpec2 import, frozen3.11
  strict auth15, validate143/diff прошли. Real PG/Redis execution проверен по CI,
  local full2123 наобоих interpreters документирован исполнителем.
  [Review](https://github.com/nmetluk/whois-watcher/pull/102#pullrequestreview-6287895926),
  [отчёт](../docs/sessions/2026-12-10_architect-accept-task-0144.md).
- Primary advisory/range/ecosystem/reachability проверены, full91packages/
  6raw/4GHSA→92/0known на3.11/3.12, runtime60/0→60/0. Это scoped known-feed
  inventory, не отсутствие рисков; build-system/hooks не приписан project audit0.
  Independent universal runtime export pins+markers равны. Lock diff5dev+1pytokens,
  four Python AST identical включая2old SQL migrations, SVG/TASK0090 EOF-only.
- Black26.12.0/pytest9.1.1/asyncio1.5/cov7.1/docker3.2.6 приняты. Pytest<9.2
  ограничен real AnyIO4.14.2 strict startup incompatibility, не suppressions.
  Новая conditional TASK-0147 сохраняет последующее снятие cap; не назначена.
  Единственный aiogram→aiohttp metadata mismatch143 честно сохранён, graph не
  назван upstream-supported. Node/Python runtime/business policies не менялись.
- Назначена только TASK-0145 / Issue103: clean main/hooks/claim/одна ветка/PR,
  fresh full/omit-dev/primary npm matrix, supported patched dev graph и frozen
  npm ci/lint0/tests/build на CI Node22; local reviewer Node26 не заменяет22.
  Новые engines/runtime/overrides сначала precise scope question в GitHub.
- Исходные F01…F08 закрыты в main, Node residuals145 ещё не закрыты. После145
  — отдельный audit146 новой сессией, сейчас open/unassigned. Conditional143/
  147/план19рекомендаций/общий0129 сохранены. Production/миграции/deploy не
  выполнялись и не поручены; release/verified backup gate остаётся.

## Назначение после ESLint gate — 2026-12-10 (история)

- Принят head `ca1b7ac326e15d4b27cf9229846e75df4eeeeeb5`, merge
  `168ee19b1c5e58034f121fbdf7a967a0cbc7ebbd`. Exact-head CI2123 backend/
  380 frontend/lint0/build/PG/Redis/migrations, Handoff и все3VDS smoke success.
  Независимо локально lint0/все380 frontend/build, validate142/diff прошли.
  [Review](https://github.com/nmetluk/whois-watcher/pull/100#pullrequestreview-6287035090),
  [отчёт](../docs/sessions/2026-12-10_architect-accept-task-0141.md).
- F07 закрыт: текущие rules/severity/full source-test coverage сохранены,
  disables/ignores не расширены; typed stack/props, current fetcher+revision/
  Promise cleanup/latest callbacks, keyed domain forms, event resets и timer
  cleanup сохраняют behavior/StrictMode/late/unmount/pending/query/page/scroll.
  Query strip сохраняет29 Python whitespace/control/BOM/internal-char cases.
- Теперь исходные F01…F08 закрыты в коде main. Это не отсутствие новых findings/
  closure dev inventories/production-ready; runtime metadata exception0143,
  Python dev0144 и Node dev0145 сохраняются. Production не обновлён.
- Назначена только TASK-0144 / Issue101: clean main/hooks/claim/одна ветка/PR,
  fresh primary advisories/release metadata, compatible patched dev tools и
  воспроизводимые Python3.11/3.12/PG/Redis/hooks/lint0 gates. Обоснованные dev
  bounds/plugins/fixtures/formatter-only changes разрешены, runtime graph и
  product policies не менять; точные scope questions в GitHub.
- Новый TASK-0146 создан CLI как будущий комплексный audit remediation/tooling
  по AGENTS.md после0144/0145, в новой отдельной сессии. Сейчас open/unassigned,
  не claim/не audit/не реализация. Затем план19рекомендаций/общий0129 сохранён.
  VDS/forks/timeouts/ports/tmpfs/assets/auth/rate/ADR047 и release/backup gate
  остаются. Миграции/deploy/production/следующие задачи не назначены.

## Назначение после batch import SQL — 2026-12-10 (история)

- Принят head `03eba2e56e5a55be9472b5c1e2c7b6d63b53d7c4`, merge
  `bfb589ec92750b6930388c495200591fbdf7958b`. Exact-head CI2123 backend/
  345 frontend, PostgreSQL/Redis/migration/lint/types/build/Handoff зелёные;
  независимо локально80 unit/HTTP/mock-boundary tests прошли, validate141/diff
  чистые. Real PG/Redis execution проверен по CI, локально не повторялся.
  [Review](https://github.com/nmetluk/whois-watcher/pull/98#pullrequestreview-6286340215),
  [отчёт](../docs/sessions/2026-12-10_architect-accept-task-0140.md).
- F06 закрыт в main: shared validation, typed bounded chunks/один owner lock-
  count/actual IDs/input order/quota, parent expiry policy/per-subscription I,
  whole-batch rollback/unknown commit/cancellation/ARQ receipt сохранены.
  Fresh baseline cold1/10/20 SQL9/90/180→7/7/7 при chunk200; PG cap4 sizes
  подтверждают рост только по chunks. Это не latency/throughput SLA.
- Назначена только TASK-0141 / Issue99: clean main/hooks/claim/одна ветка/PR,
  исправить source/hooks/typed lint и обязательный existing WebApp CI lint
  с нулевым warning budget, сохранив test/build/VDS/forks/guard behavior.
  Fresh local baseline31 errors/15 warnings, npm lint exit1 ожидаем и не
  относится к приёмке140; существующий CI ещё не проверяет frontend ESLint.
- Node dev advisory residuals0135 выделены CLI в TASK-0145 (open/unassigned),
  чтобы lint-only141 не закрывал security inventory. Python dev0144 и
  conditional override0143 сохранены; очередность144/145 уточняется отдельным
  назначением после141. Изменения dependencies/locks в141 по умолчанию не нужны.
- F01/F02/F03/F04/F05/F06/F08 закрыты в main, F07 open; план19рекомендаций/
  общий0129 сохранены. Production/миграции/deploy не выполнялись и не поручены,
  release/verified backup gate остаётся. Остальные auth/rate/locks/VDS/assets
  guards и ADR047 не меняются.

## Назначение после durable intent — 2026-12-10 (история)

- Принят конечный head `74ffd2998f818f0223a0e7f619aaa851b8c9098c`, merge
  `e95601305286d4224b2a1975802094184da7d5fc`. Exact-head CI2095 backend/
  345 frontend, PostgreSQL/Redis/migration/lint/types/build/Handoff зелёные;
  независимо локально74 целевых followup/logging/mutation/core tests прошли.
  [Review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284939237),
  [отчёт](../docs/sessions/2026-12-10_architect-accept-task-0138.md).
- P2 закрыты: versioned transient user/original hints, scoped ownership перед
  send/real RU-EN original banner, legacy compatibility; indexed backlog
  snapshot/confirmed-vs-attempted progress/aggregated shared ops health,
  cooldown/recovery/JSON renderer/private payload guard. Новая схема сверх
  согласованного ADR047 не вводилась. Disposable telemetry не durability source.
- F04 закрыт в коде main: одна S для subscription/cache/intent, publication
  только после commit, SQL receipt atomic с cache, restart/reconcile/fencing,
  download initial eligibility/cursor, honest pending/commit_unknown и source
  cancellation. No historical backfill/coalescing/Telegram guarantee/global
  lookup SLA. Production не обновлён, production migration не выполнялась.
- Назначена только TASK-0140 / Issue97: clean актуальный main/hooks/new claim/
  одна ветка/PR, typed bounded batch SQL import с сохранением ADR047/summary/
  order/quota/ownership/PSL и rollback. Fresh current baseline query counts,
  небольшие deterministic PG/HTTP/ARQ tests, без migrations/load/production.
- F01/F02/F03/F04/F05/F08 закрыты в main, F06/F07 open. Далее141→144 после
  отдельной приёмки140; conditional0143/план19рекомендаций/общий0129 сохранены.
  Все прежние auth/rate/locks/override/VDS/assets guards и release/backup gate
  остаются. CLI done/task INDEX фиксируют подтверждённый merge0138.

## Code review TASK-0138 — 2026-12-10 (история, исправлено до merge)

- Проверен конечный head `4677f83b84110b21b611823e4a2355745be5fc05` PR #96,
  non-draft/open/in_review, code validated_head_sha=d27fffe. Exact-head CI2048
  backend/345 frontend, PostgreSQL/Redis/migration/lint/types/build/Handoff
  зелёные; независимо локально 116 backend и все345 frontend/build прошли.
  [Review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6284049717),
  [отчёт](../docs/sessions/2026-12-10_architect-review-task-0138-implementation.md).
- P2-1 воспроизведён offline actual registration→flush→formatter со spec/
  autospec и synthetic service results: два added_pending sub/other.example.com
  дают parent registry={1}, одну карточку example.com без исходных имён.
  В registry потеряна original identity, flusher не перепроверяет ownership.
  Исправить transient compatibility/identity и real RU/EN IDN/multiple/
  unsubscribe regressions, без durable notification guarantee/новой таблицы.
- P2-2 static design completeness: активный backlog count/oldest age/progress/
  error summary/агрегированный health из design5 отсутствуют; есть per-RPC
  warning и silent retire missing/terminal/invalid. Реализовать минимальную
  indexed repository диагностику/bounded reporting, не приравнивать attempts
  успешной публикации. Существенная новая схема требует вопроса в Issue.
- Исправления в том же PR/branch: обычный merge main, CLI in_review→claimed,
  новый session/code CI/submit/status commit/final SHA CI/review. Design gate
  не переоткрыт, остальные phase2 guards сохранены. F04 open, merge/done/
  production/deploy/следующие задачи не выполнялись и не поручены.
  Локальных реальных PG/Redis/Telegram probes на этом review не было.

## Назначение TASK-0138: фаза 2 — 2026-12-10 (история)

- Повторно проверен docs head `8b13e381ce12b621b8f6a2efc9067ddfa45b80b8`:
  ровно 7 docs/handoff paths против main, claimed/draft/no validated_head_sha.
  Exact-head CI1991 backend/337 frontend, PostgreSQL/Redis/lint/types/build/
  Handoff зелёные; независимые local validate141/links/diff прошли.
  [Gate approval](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282855725),
  [отчёт](../docs/sessions/2026-12-10_architect-approve-task-0138-design.md).
- P2 закрыт на уровне проекта: download header/ordinal/size, persisted future
  reservation до RPC, ARQ _defer_until, serial initial head, atomic cursor/
  count/anchor и batch→intent lock order. Restart сдвигает только unpublished
  tail, confirmed slots неизменны, stale epoch/token CAS не пишет новый state.
  Глобальный lookup SLA/сглаживание всех overdue published jobs не обещаются.
- Cancellation clarification принята: bounded cleanup и re-raise исходного
  CancelledError до/во время/после commit; отдельные ordinary commit_unknown,
  confirmed rollback и known commit+publisher failure, без automatic replay.
- Разрешены реализация ADR047/design, две таблицы одной additive revision от
  свежего Alembic head и её выполнение только на собственных временных dev/CI
  PostgreSQL, product/test changes по caller matrix/touch list и future gates.
  Старые docs-only запреты относятся к фазе 1. ADR можно пометить accepted-design;
  task claimed/PR draft до готовности, затем обычные non-draft/submit/current
  SHA CI/review. Новый claim/ветку/PR не создавать, main интегрировать merge.
- F04 остаётся open до приёмки механизма; новых outbox runtime tests/DDL на
  gate не выполняли, baseline CI не выдаётся за проверку предлагаемой схемы.
  Остальные findings/очередь/guards/locks/VDS/override сохранены. Production,
  production migration, deploy/самостоятельный merge и следующие задачи не назначены.

## Review фазы1 TASK-0138 — 2026-12-10 (история, исправлено в 8b13e38)

- Проверен docs head `ebb4cf607f84639bc422c6ac35f09bb471a58450`: ровно6
  docs/handoff files, draft/claimed/proposed/no validated_head_sha сохранены.
  Exact-head baseline CI1991 backend/337 frontend, PostgreSQL/Redis/lint/
  types/build/Handoff зелёные; локально handoff validate/diff check прошли.
  [Review](https://github.com/nmetluk/whois-watcher/pull/96#pullrequestreview-6282255119),
  [отчёт](../docs/sessions/2026-12-10_architect-review-task-0138-design.md).
- В принципе согласованы per-subscription/no-coalescing, completion=actual
  attempt+cache/receipt atomic commit (success или WhoisError), FK opt-out/
  RESTRICT/retention7d/no historical backfill, epoch/lease fencing/minimal
  hooks, все transactional bot/download paths/Wishlist alignment/failed move,
  честный pending и opt-in503commit_unknown без request-history table.
  TASK-0142 admission остаётся отдельно до DB, Telegram durability вне scope.
- P2: due timestamps с offsets1s при tick5s выпускаются одновременно, outgoing
  Job имеет только _expires. Нужен конкретный persisted batch/eligibility plan
  и schema/transitions/healthy tick/delayed commit/restart/reconcile test matrix.
  Это static counterexample к proposed protocol, не runtime/prod incident.
- Cancellation при commit uncertainty после cleanup пробрасывается исходным
  CancelledError, не превращается в обычный503/CommitUnknownError. Уточнить
  confirmed rollback/unknown commit/known commit+publisher failure/cancellation.
- Продолжить только docs того же draft PR/claim/branch, обычный merge main,
  новый session/current SHA CI и повторный gate. Не submit/in_review/done,
  не code/schema/migration. F04 не закрыт; остальная очередь/гарантии/границы
  сохранены. Основные решения повторно обсуждать не требуется.

## Назначение после API limiter — 2026-12-10 (история)

- Принят head `b5893cebeaf0b48afec860e24f5352052dae096c`, merge
  `b73450457fabb8fa5f86d6c4b2a29c4692f24c4c`. Exact-head CI1991 backend/
  337 frontend, PostgreSQL/Redis/lint/types/build/handoff зелёные. Независимо
  локально81 rate/bulk/auth/producer tests и все337 frontend tests/build прошли.
  Реальный локальный Redis/PostgreSQL run не повторялся: Docker daemon
  недоступен, интеграционные gates подтверждены CI. Отчёт:
  [architect acceptance](../docs/sessions/2026-12-10_architect-accept-task-0142.md).
- F08 закрыт: auth-before-admission-before-body/business, named/generic/HEAD
  budgets, one EVAL/read-validate-before-write/fixed TTL/atomic decline,
  controlled429/503/fail-closed/no side effects, borrowed typed Redis/active
  Limits и UI machine metadata/RU/EN/manual retry/state guards. Остальные
  auth/queue/import/validation contracts и locks/override/VDS/schema сохранены.
- Единственное новое назначение — TASK-0138 / Issue #95, **только фаза1**:
  clean main/hooks/new claim/branch и один draft PR с proposed ADR047/
  schema/protocol/caller/UX/migration/test plan +session. До review решения
  в Issue/PR не менять product/schema/tests/migrations; task claimed,
  submit/in_review/done пока нет. Продолжение реализации после gate в той
  же ветке/PR. Нового outbox в main ещё нет, F04 остаётся open.
- F01/F02/F03/F05/F08 закрыты в main, F04/F06/F07 open. Очередь после полной
  0138:140→141→144. TASK-0143 conditional upstream removal/0144 dev advisories/
  план19рекомендаций/общий0129 сохранены. API limiter failure до transaction
  и publisher failure после будущего durable commit — разные слои, не
  обходить admission. Production не обновлялся, backup/release gates остаются.

## Назначение после portfolio contract — 2026-12-10 (история)

- Принят head `f148a3edc6ff788acdb8d50568a1d5d32d26485b`, merge
  `9c797263b3dd3be283e5b975693388fae6c1bd2e`. P2/P3 закрыты: literal SSL
  issuer string contract + real parser/ORM/HTTP/frontend fixture, независимые
  Wishlist negative controls/mutation evidence. Exact-head CI1926 backend/
  277 frontend, PostgreSQL/Redis/lint/types/build/handoff зелёные. Независимо
  локально2 HTTP producer tests/все277 frontend tests/build прошли.
  [Отчёт](../docs/sessions/2026-12-10_architect-accept-task-0139.md).
- F05 закрыт: strict runtime portfolio boundary/typed tracked-Wishlist DTO,
  page/query echo/legacy exception, RU/EN error/retry вместо fake empty,
  state/page/back/scroll/late guards и shared actual-producer fixtures.
- Единственное новое назначение — TASK-0142 / Issue #93, clean main/hooks/
  new claim/branch/PR. Утверждённые read/write/add/import/export budgets,
  fixed TTL windows/shared Redis/atomic admission/typed DI после auth до
  body/business SQL,429/Retry-After и503fail-closed; HEAD/exempt routes,
  UI errors/input/File/state/manual retry — полный контракт в task.
- F01/F02/F03/F05 закрыты в main, F04/F06/F07/F08 open. Очередь после142:
  138→140→141→144. TASK-0143 conditional upstream removal и TASK-0144 dev
  advisories/план19рекомендаций/общий0129 сохраняются. Locks/override/
  RequestKey/auth/bulk/portfolio/VDS/schema сохранены; production не обновлён.

## Первое ревью TASK-0139 — 2026-12-10 (история, исправлено до merge)

- Проверен head `2254756077cc5e7b629a900b8668c4d0da8993ca` PR #92.
  Exact-head CI/Handoff зелёные:1926 backend и266 frontend. Независимо
  локально2 canonical HTTP producer tests, все266 frontend tests/build прошли.
- P2: offline synthetic DER→настоящий _parse_x509→SSLCache→_shape_domain
  сохраняет issuer_cn=" "/ssl.issuer=" ". Reader отклоняет весь valid DTO
  через trim-nonempty; замена только issuer на Test CA принимает страницу.
  Нужно соответствие строковому wire contract, не новая SSL normalization.
  HTTP fixture/frontend regression этого случая требуется; live/PG с ним
  архитектор не запускал.
- P3: четыре missing Wishlist field tests используют envelope filter=all
  при query wish, поэтому бросают ошибку до item guards. Даже intact item
  с тем же envelope отклоняется. Нужны valid wish control и точные negatives;
  source missing-field guards сейчас присутствуют.
- [Review](https://github.com/nmetluk/whois-watcher/pull/92#pullrequestreview-6279825642)
  и [отчёт](../docs/sessions/2026-12-10_architect-review-task-0139.md).
  Продолжить тот же task/branch/PR, CLI in_review → claimed, обычный merge
  main, новый session/code CI/submit/status commit/final checks. Нового
  claim/PR и TASK-0142 нет. F05 open; остальная очередь и границы сохранены.

## Назначение после bulk — 2026-12-10 (история)

- Принят head `df7fb2b062c71ed3ae10b51ab92a8f26dd444144`, merge
  `604ce32f3fe3cea81da92781c1c510c7bbe61a23`. P2 active app cap закрыт;
  lazy fallback и пять новых regressions приняты. Exact-head CI1924 backend/
  153 frontend, PostgreSQL/Redis/lint/types/build/handoff зелёные. Независимо
  локально37 bulk/ID и7 frontend tests прошли. Отчёт:
  [architect acceptance](../docs/sessions/2026-12-10_architect-accept-task-0136.md).
- F02 закрыт: strict payload/cap/dedup/empty, actual committed counts,
  scoped bounded batch queries/ownership, rollback/controlled503,
  post-commit best-effort audit и typed client без новой UI-фичи.
- Единственное новое назначение — TASK-0139 / Issue #91, clean актуальный
  main/hooks/new claim/branch/PR. Typed runtime portfolio boundary по
  настоящим tracked/Wishlist DTO, page/query validation и RU/EN error/retry
  вместо ложного empty/count0. Legacy wish без group не возвращает query
  echo: явное узкое исключение; wire API не меняется. State/scroll/late и
  canonical producer/HTTP/fetch/App regressions — в task.
- F01/F02/F03 закрыты в main, F04–F08 open. Очередь после139:
  142→138→140→141→144. TASK-0143 conditional upstream removal и TASK-0144
  dev advisories open; план19рекомендаций/общий0129 сохраняются. Locks/
  override/RequestKey/auth/bulk/VDS/schema сохранены; production не обновлён.

## Первое ревью TASK-0136 — 2026-12-10 (история, исправлено до merge)

- Проверен head `9b70eadbd7d73ad4399339fdfa0bded96735eb9b` PR #90.
  Exact-head CI/Handoff зелёные:1919 backend и153 frontend. Независимо
  локально32 bulk/ID unit tests и7 frontend bulk tests прошли.
- Один P2 воспроизведён обычным localhost HTTP через standalone/mounted
  public app factories: injected Limits cap1, global cap200, два ID →200
  и business session вместо413 до SQL. Handler берёт global get_limits(),
  игнорируя WEBAPP_LIMITS. Нужен active app config и regressions обоих
  направлений различия caps. Остальной reviewed bulk scope замечаний
  не вызвал; приёмки/merge нет. F02 остаётся open до приёмки.
- [Review](https://github.com/nmetluk/whois-watcher/pull/90#pullrequestreview-6278470511)
  и [отчёт](../docs/sessions/2026-12-10_architect-review-task-0136.md).
  Продолжить тот же task/branch/PR, CLI in_review → claimed, обычный merge
  main, новый session/code CI/submit/status commit/final checks. Нового
  claim/PR и TASK-0139 нет. Остальная очередь и границы сохраняются.

## Назначение после ID guard — 2026-12-10 (история)

- Принят head `a598d439e63b5bde2a05cb052c26cd2a85985a28`, merge
  `1d7d6f92c239921f8a47bf3d8e972ebcff4ba693`. Exact-head CI1891 backend/
  146 frontend, PostgreSQL boundaries/ownership/deletion и lint/types/build/
  handoff зелёные. Независимо локально296 целевых tests3.12 и36 tests3.11.
  Отчёт: docs/sessions/2026-12-10_architect-accept-task-0137.md.
- F03 закрыт: общий ASCII/positive-bigint parser/guard без business SQL на
  invalid ID, scoped detail/DELETE/subdomain query, commit/False/error
  handling. F02 fallback и bulk transaction redesign не менялись.
- Назначена только TASK-0136 / Issue #89, clean main/new claim/branch/PR:
  strict bulk payload/cap/dedup/empty/no-op, actual processed, scoped batch
  queries/одна transaction/rollback и truthful audit/client response.
- F01/F03 закрыты в main, F02/F04–F08 открыты. Очередь после136:
  139→142→138→140→141→144. TASK-0143 conditional upstream removal,
  TASK-0144 Python dev advisories open; прежний план/общий0129 сохраняются.
- Frozen runtime/Node locks/override/RequestKey/auth/HMAC/TTL/CORS/schema/
  workflows/VDS не менялись. Миграций/production deploy/mobile/external/
  нагрузочных проверок нет. Приёмки ниже — история, code merge не deploy.

## Приёмка runtime refresh — 2026-12-10 (история)

- Принят head620794cf4b7c89ab3de9bf8e862a5dc968b66a25, merge
  f6ea519cbd4538fa77df93556ea10bee298a61a8. CI1865 backend/146 frontend,
  real Redis FSM/ARQ/client/webhook/signed gates зелёные. Runtime frozen audit
  0known records на обоих supported Python по session, независимо повторён
  audit3.12(60packages/0records), по82целевых tests на3.11/3.12 плюс отдельные
  fresh signed2/2 и mounted-first1/1. Локальный реальный Redis не повторялся.
  Отчёт: docs/sessions/2026-12-10_architect-accept-task-0135.md.
- F01 закрыт в коде main, не в production. Aiohttp3.14.5/cryptography51.0.1/
  dnspython2.9.2 и patched transitives; aiogram[redis]3.22/Redis5/ARQ0.28
  сохранены. Единственный согласованный metadata mismatch aiogram→aiohttp
  остаётся честным исключением, graph не upstream-supported. TASK-0143 open
  на снятие override. Full/dev6raw/4GHSA Black/pytest — TASK-0144 open,
  Node18affected nodes — TASK-0141/отдельный review; записи не ignored.
- Единственное новое назначение — TASK-0137 / Issue #87, новый clean main/
  claim/branch/PR: общий domain ID guard, scoped repositories/HTTP boundaries,
  сохраняя новую runtime/RequestKey baseline. F02 bulk count не входит.
- Предварительная очередь после137:136→139→142→138→140→141→144. Каждая
  выдаётся отдельно, TASK-0143 пересматривается по условиям upstream.
  Остальные F02–F08 остаются open; прежний план19рекомендаций и общий0129
  сохраняются. Code merge не означает production deploy/release-ready.

## RequestKey adaptation TASK-0135 — 2026-12-10 (реализовано в PR #86)

Compatibility gate исполнителя выявил NotAppKeyWarning на первых строковых
request user/webapp_auth, в strict warnings=error даёт500/401. Публичный
RequestKey и поведение подтверждены upstream source/docs. Разрешена только
механическая миграция двух внутренних context keys, общие typed экземпляры
в dependencies, все auth/api readers/writers и fixtures, без смены policy,
HMAC/TTL/user load/JSON/middleware order. Подписываемый user payload остаётся
строковым. Warning suppression/private once-state patches не разрешены.
Нужны standalone/mounted signed-first-request regressions в свежих процессах
Python3.11/3.12 с прежними strict warnings, остальные gates сохраняются.
Продукт в архитектурной сессии не менялся; точный контракт — в TASK-0135.

## Resolver decision TASK-0135 — 2026-12-10 (реализовано, follow-up TASK-0143)

Исполнитель воспроизвёл конфликт fixed aiohttp / aiogram[redis] / ARQ.
Первичные metadata проверены архитектором. Выбран вариант1: явный временный
root aiohttp override>=3.14.5,<3.15, сохранить aiogram[redis]3.22/Redis5/ARQ0.28.
Redis/ARQ/pydantic overrides и удаление extra не разрешены. Это выход за
опубликованный aiohttp upper bound aiogram, с честным metadata mismatch и
усиленным реальным localhost aiogram client/webhook/FSM/ARQ gate на3.11/3.12.
Успех resolver не доказывает compatibility; подробности/условия отказа и
обязательный open removal-follow-up — в TASK-0135. Существующая ветка/claim
сохраняются. Продукт/production этим архитектурным решением не менялись.

## Первое назначение после аудита — 2026-12-10 (история)

- Принят audit-only head `83bffb54a0dfae41dade4b259839158453a15341`,
  reviewed product SHA `693bec09`, merge `4de7754767fcf2b60b68be77e601daa3e30b180b`.
  Заключение fix-then-go: 1 high, 5 medium, 2 low. Это приёмка отчёта, а не
  закрытие F01–F08. Подтверждён exact-head CI1857 backend/146 frontend,
  локально182 целевых unit и ESLint31errors/13warnings. Продукт не менялся.
  Отчёт: `docs/sessions/2026-12-10_architect-accept-task-0134.md`.
- Единственное новое назначение — TASK-0135 / Issue #85, новый claim/main/
  branch/PR: совместимые Python runtime updates и полный triage runtime
  inventory, обычные tests, без Node/CI/схемы/API-policy/deploy расширения.
- Предварительная очередь после135: 0137→0136→0139→0142→0138→0140→0141,
  каждое назначение отдельно после review. Low findings сохраняются.
  Принятый план 19 рекомендаций/TASK-0111…0131 и общий аудит0129 остаются.
- F04: согласован durable intent/eventual at-least-once, publish после DB
  commit + recovery/idempotency; конкретный outbox ADR/schema на review
  перед миграцией в TASK-0138. Mock None не доказывает созданную Redis job;
  реальные queue/worker/crash tests требуются будущей реализации.
- F08: budgets/read-write-import и Redis fail-closed policy согласованы
  в TASK-0142; код/policy production сейчас не меняются. Точные значения и
  accounting/failure semantics — в task. Исторические вопросы ниже решены
  этими постановками; детали реализации ещё подлежат review.
- Production/deploy/миграции/external probes/mobile Telegram не выполнялись.
  Done audit не разрешает выпуск до приёмки необходимых исправлений.

## Перезапуск TASK-0134 — 2026-12-10 (история)

Владелец сообщил о завершении аудиторской сессии сообщением безопасности
и поручил новую сессию. Read-thread подтвердил status failed и сообщение
о possible cybersecurity risk без указания конкретного фрагмента.
Branch claim `50399fc` опубликован; PR ещё нет. Черновики в прежней /tmp
копии сохранены, заключение аудита не принято. Постановка/ACTIVE уточнены:
review кода и обычные локальные tests/advisory checks; без эксплуатационных
демонстраций, resource-exhaustion tests и внешних/production проверок.
Новая сессия продолжает ту же ветку без claim, читает drafts как непроверенные
материалы и не запускает старые scripts. Продукт/production не менялись.

## Приёмка TASK-0110 и назначение аудита — 2026-12-10 (история)

- TASK-0110 / PR #82 принят на `36d5e883ba18d621500e40c0a91980f9414a836d`:
  full-portfolio aggregates/health/distribution/top5, StatsScreen, UTC Calendar
  heat/day/pages и scoped journal/category/nullable domainId. Read state
  честно unavailable/501, ложный marked audit убран. CI 1857 backend +146
  frontend, пять новых PostgreSQL tests, lint/types/build/handoff зелёные.
  Локально 219 целевых backend и все 146 frontend проходят.
  Merge `582f824f95bb5a290d76e678baf94961e8cbe259`, CLI done подтвердил факт.
  Отчёт: `docs/sessions/2026-12-10_architect-accept-task-0110.md`.
- TASK-0104–0110 и TASK-0133 — done, их регрессии/VDS CI сохраняются.
  Реального mobile Telegram smoke, миграций и production deploy не было.
- Назначена TASK-0134 / Issue #83: обязательный после крупного раздела
  комплексный WebApp audit в отдельной свежей сессии, отличной от автора.
  Новый claim/main/ветка/PR, audit-only: security/architecture/performance/
  tests/dependencies/cross-platform/docs с synthetic evidence и audited SHA.
  Findings → open tasks, fixes/production/следующие фичи не поручены.
- Все 19 принятых рекомендаций и TASK-0111…0131 сохранены. TASK-0129 остаётся
  более поздним аудитом service-core/release со своими зависимостями.
  Текущая очередь — ACTIVE/INDEX; старые назначения ниже — история.

## Приёмка TASK-0109 и первоначальное назначение TASK-0110 — 2026-12-10 (история)

- TASK-0109 / PR #80 принят на `f6646dbc53ea227ab32e8dde3ae00d71069bbfff`:
  rows/count/order до LIMIT/OFFSET, global health parity, UTC/literal/IDN,
  page/query/group/scroll и guards. CI 1757 backend + 114 frontend,
  пять новых PostgreSQL tests, health504/50k7SELECT/parent routing зелёные.
  Локально 209 целевых backend и все 114 frontend проходят.
  Merge `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`, CLI done подтвердил факт.
  Отчёт: `docs/sessions/2026-12-10_architect-accept-task-0109.md`.
- Назначена TASK-0110 / Issue #81: новый claim из main, новая ветка/PR.
  Контракт уточнён по Dashboard/Stats/More/Calendar/Alerts и реальным моделям:
  общие full-portfolio aggregates с PortfolioQuery parity, bounded SQL,
  Calendar month/day pages, scoped journal/category/domainId и честное
  отсутствие read state. История old/new/ICS/свежесть остаются 0111/0123/0113.
- TASK-0104–0109 и TASK-0133 — done, их регрессии/VDS CI сохраняются.
  Production deploy/новая схема и следующие фичи в назначение не входят;
  merge этих задач не означает обновления production.
- Принятый план всех 19 рекомендаций и аудит 0129 сохранены.
  Текущая очередь — ACTIVE/INDEX; датированные записи ниже — история.

## Приёмка TASK-0108 и первоначальное назначение TASK-0109 — 2026-12-10 (история)

- TASK-0108 / PR #78 принят на `d20b1a983761f2e2e1f6ddd2767e37d378e8647a`:
  CSV framing P2 закрыт, review thread resolved. CI 1695 backend + 107 frontend,
  все пять новых PostgreSQL separator cases, build/lint/types/handoff зелёные.
  Локально 142 parser/HTTP/download/CSV/add и 107 frontend проходят.
  Merge `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`, CLI done подтвердил факт.
  Отчёт: `docs/sessions/2026-12-10_architect-accept-task-0108.md`.
- Назначена TASK-0109 / Issue #79: новый claim из main, новая ветка/PR.
  Контракт уточнён по ListScreen/App/portfolio query: rows/count/order до
  LIMIT/OFFSET, одинаковые UTC фильтры для групп/общего списка, health parity,
  scoped Wishlist, реальные dashboard links, state/page/scroll и guards.
  Сами глобальные агрегаты/StatsScreen остаются следующей TASK-0110.
- TASK-0104–0108 и TASK-0133 — done, их регрессии/VDS CI сохраняются.
  Следующие фичи и production deploy в новое назначение не входят;
  merge этих задач не означает обновления production.
- Принятый план и аудит 0129 сохранены. Текущая очередь — ACTIVE/INDEX;
  прежний запрет перехода к 0109 отменён этой приёмкой и новым назначением.
  Датированные записи ниже — история.

## Первое ревью TASK-0108 до исправлений — 2026-12-10 (история)

- Проверен head `f5a6a05b3f6bea4149d2e146a329cd70c7ef83d7` PR #78 / Issue #77.
  CI 1664 backend + 107 frontend, PostgreSQL transfer/rollback и handoff
  зелёные; локально 116 parser/HTTP/download/CSV/add и 107 frontend проходят.
- P2: str.splitlines в CSV iterator превращает U+2028/U+2029/U+0085/VT/FF
  внутри ячейки note в новые CSV-записи. Воспроизведён root/subapp HTTP
  export→multipart import с ORM/autospec: из одного домена получается два,
  added_pending=1/already_tracked=1/total=2, новая запись и enqueue из note.
- [Review](https://github.com/nmetluk/whois-watcher/pull/78#pullrequestreview-6269546663),
  отчёт `docs/sessions/2026-12-10_architect-review-task-0108.md`.
  Тот же PR/ветка, claimed → исправления/регрессии → submit/CI → повторное
  ревью; нового claim нет, следующие задачи/deploy не поручены.
- TASK-0104–0107 и TASK-0133 остаются done; production не менялся.
  Текущая очередь — ACTIVE/INDEX, записи ниже — история.

## Приёмка TASK-0107 и первоначальное назначение TASK-0108 — 2026-12-09

- TASK-0107 / PR #76 принят на `c04368eade40676959a65c46b105eb63c8f30e0f`:
  оба P2 исправлены, review threads resolved. CI 1601 backend + 94 frontend,
  PostgreSQL DENIC committed-cache→оба GET, build/lint/types/handoff зелёные.
  Локально 96 Wishlist/backend/lifecycle и все 94 frontend проходят.
  Merge `5d0edf3394829ea38702716f8612cfe9ab92918f`, CLI done подтвердил факт.
  Отчёт: `docs/sessions/2026-12-09_architect-accept-task-0107.md`.
- Назначена TASK-0108 / Issue #77: новый claim из main, новая ветка/PR.
  Спецификация уточнена по csv_io/import/экспорту: ограниченный file upload,
  все AddStatus и legacy imported, rollback при сбое, auth CSV attachment,
  формулы/quoted multiline/IDN, только свой портфель и реальные UI-действия.
- TASK-0104–0107 и TASK-0133 — done, их регрессии/VDS CI сохраняются.
  Следующие фичи и production deploy в новое назначение не входят;
  merge этих задач не означает обновления production.
- Принятый план и аудит 0129 сохранены. Текущая очередь — ACTIVE/INDEX;
  датированные записи ниже — история, прежний запрет перехода к 0108 отменён
  этой приёмкой и новым назначением.

## Первое ревью TASK-0107 до исправлений — 2026-12-09 (история)

- Проверен head `2e1f39e7d404582c38fe4ce91b9b8ff974c8febf` PR #76 / Issue #75.
  CI 1579 backend + 92 frontend и handoff зелёные; локально 75 Wishlist/backend
  lifecycle и 92 frontend проходят. Зелёный CI не покрывает оба дефекта ниже.
- P2: parser настоящей DENIC fixture даёт registered=True, но новый DTO
  возвращает False при отсутствии expiry/registrar. Для неоднозначного кэша
  нужен unknown/null, а не утверждение об отсутствии регистрации.
- P2: валидный поддомен из 62 ASCII символов роняет sender до send_message:
  `WishlistAction.pack` превышает 64 байта. Нужна безопасная клавиатура либо
  локализованный текстовый путь для длинного payload; точный sub.domain
  в exists/mark_notified сохраняется.
- [Review](https://github.com/nmetluk/whois-watcher/pull/76#pullrequestreview-6252705722),
  отчёт `docs/sessions/2026-12-09_architect-review-task-0107.md`.
  Исполнитель продолжает ту же ветку/PR с claimed → submit → CI → повторное
  ревью; нового claim нет, следующие задачи/deploy не поручены.
- TASK-0104–0106 и TASK-0133 остаются done; production не менялся.
  Текущая очередь — ACTIVE/INDEX, записи ниже — история.

## Приёмка TASK-0106 и первоначальное назначение TASK-0107 — 2026-12-09

- TASK-0106 / PR #74 принят на `c883979e5957e2e05d1a5a952d5598d07bb8da80`:
  CI 1512 backend + 78 frontend, оба новых PostgreSQL tests, lint/types/build
  и handoff зелёные. Независимо повторены 223 groups/settings/auth backend-теста,
  78 frontend и сборка. Merge `f7a0670d374e537e91a1e09fd3744cf795f4a2cc`, CLI done подтвердил факт.
  Отчёт: `docs/sessions/2026-12-09_architect-accept-task-0106.md`.
- Назначена TASK-0107 / Issue #75: новый claim из main, новая ветка/PR.
  Спецификация уточнена по Wishlist/API/worker: реальные записи и список,
  независимость tracking, лимиты/duplicate, PSL/ARQ родителя, чтение кэша,
  cleanup wishlist-only и идентичность подписки поддомена при доставке.
- TASK-0104, TASK-0105 и TASK-0133 остаются done; их add/settings/handoff,
  принятые группы и VDS CI сохраняются. Следующие фичи и production deploy в новое
  назначение не входят. Merge этих задач не означает обновления production.
- Из отчёта TASK-0104 tooling dependency-debt передан в плановый аудит 0129
  для актуальной перепроверки; runtime/mobile-проверки не выдумываются.
- Очередь — ACTIVE/INDEX, остальные датированные записи ниже — история.

## Текущее состояние — 2026-12-09

- TASK-0133 / PR #69 принят на head `fedee8bfa7387f8e592e3974764bd7929cb2aa31`:
  оба P2 исправлены, 82 CLI-теста и четыре независимые mutation-проверки,
  полный CI — 1278 passed. Merge `99afc37fc8014e8bdbc937d2f75e5d17472ac2b6`.
- Новый CLI done подтвердил merge через GitHub и записал done/merge_commit.
  Отчёт повторной приёмки — `docs/sessions/2026-12-09_architect-accept-task-0133.md`.
- Назначение исполнителю — возобновить TASK-0104 в PR #66, сначала интегрировать
  актуальный main с сохранением VDS CI/handoff, затем пройти новый submit/CI.
  Спецификация в main, обсуждение — [Issue #70](https://github.com/nmetluk/whois-watcher/issues/70).
- Принятый `PLAN_service_development.md`, TASK-0104…0131 и прежний session-отчёт
  перенесены из PR #66 в main как документы. Feature-код PR #66 не слит;
  следующие фичи и аудиты сохраняют свои зависимости и исходный scope.
- Production не менялся. Текущая очередь — ACTIVE/INDEX, записи ниже — история.


## Текущее ревью — 2026-12-09

[PR #69](https://github.com/nmetluk/whois-watcher/pull/69), head
`3e6a72aba236d4d64f892b5df1c71c4c8773bade`: CI зелёный (1274 теста),
локально 78 CLI-тестов проходят. Архитекторское ревью выявило два P2:
tracked-симлинк на ignored локальный-only отчёт проходит submit, а два теста
отчётов маскируют отсутствие guard устаревшим mock SHA.
[Замечания опубликованы в PR](https://github.com/nmetluk/whois-watcher/pull/69#pullrequestreview-6250848521)
и переданы той же исполнительской сессии. Исправить в том же PR, затем
повторный submit / CI нового head / review. Задача ещё не принята.
Отчёт: `docs/sessions/2026-12-09_architect-review-task-0133.md`.
Текущее назначение — `handoff/ACTIVE.md`; прежние записи ниже — история.

## Актуальное управление — 2026-12-08

- Назначение отдельной исполнительской сессии: **TASK-0133**, `handoff/ACTIVE.md`.
  Спецификация в main, вопросы/обратная связь — Issue #68 и будущий PR.
  Пока задача open, исполнитель в этой архитекторской сессии не запускался.
- Роли и старт: `AGENTS.md`, `handoff/prompts/ARCHITECT.md`,
  `handoff/prompts/EXECUTOR.md`. Технические правила — в `CLAUDE.md`.
- PR #67 (TASK-0132) принят: `e1ef68799a44f10cff8826ada92517c02e75a7dc`.
  CI main уже использует VDS; полный CI и handoff зелёные. TASK-0132 — done.
- TASK-0100…0103 сверены с реальными merge PR #62…65 и закрыты в INDEX.
- PR #66 (TASK-0104 и принятый план TASK-0104…0131) остаётся **open**.
  Его ревью — ответственность архитектора; не считать эту ветку базой main.
  Номера TASK-0104…0131 уже зарезервированы, не использовать повторно.
- Production этим обновлением handoff не менялся. Merge CI не означает deploy.

Текущая очередь — ACTIVE/INDEX. Датированные разделы ниже сохраняются как
исторический контекст, их старые планы/production SHA не заменяют текущую очередь.

## Где мы сейчас

Бот в проде, четыре оси наблюдения работают: WHOIS, SSL, DNS (A/AAAA/NS),
RIR/ASN-фундамент. Введён новый рабочий процесс (handoff + PR), заменивший
ручной промпт + Telegram + монолитный SESSION_LOG.

## Активный план

Источник: `PLAN_subdomains_wishlist.md` в корне репо.

| Этап | Релиз | ADR | Состояние |
|------|-------|-----|-----------|
| Багфикс wishlist ↔ tracked | v0.8.1 | 034 ✅ | TASK-0001 done, **релиз v0.8.1 выпущен** |
| Поддомены / PSL / DNS-SSL у поддомена | v0.9.0 | 035 ✅ | код done; аудит выявил 🔴 в миграции → блок тега до TASK-0008 (0008-0011) |
| Email/policy-записи (MX/SPF/DKIM/DMARC) | v0.10 | 036 ✅ | **релиз v0.10.0 выпущен** (тег → b081c9a, TASK-0015…0018) |
| Instance-тег в админ-алертах | v0.9.3 | 019 | **релиз v0.9.3 выпущен** (hotfix от v0.9.2, TASK-0019); также в v0.10.0 |
| Subdomain enumeration (CT-логи/crt.sh, on-demand) | v0.11 | 037 ✅ | дизайн готов; исполнение TASK-0022…0024 |
| Мониторинг новых поддоменов + алерты | v0.12 | 038 ✅ | TASK-0027/0028/0029 done (PR #19/#20/#21); осталось TASK-0030 (аудит) → релиз v0.12.0 |
| Багфикс wishlist — независимые списки + кнопка удаления | v0.11.1 | 039 ✅ | TASK-0031/0032 done, **релиз v0.11.1 выпущен** |
| Deep email + on-demand views (MX инлайн, кнопки) | v0.13 | 040 ✅ | **релиз v0.13.0 выпущен** (TASK-0038…0042/0045–0047 + 0044; все блокеры аудита закрыты) |

ADR 034 и 035 дописаны в `docs/decisions.md`. Цепочка зависимостей
v0.9.0: 0002→0003→0004→0005→0006 (аудит); все depend на TASK-0001.

## Ключевые активные решения

- Wishlist-фикс (ADR 034, v0.8.1): `/add` на wishlist-домен **тихо промоутит**
  в tracked. **Уточнено ADR 039 (v0.11.1):** один флаг `is_wishlist` на общей
  строке делал списки взаимоисключающими (домен пропадал из `/list` при
  добавлении в wishlist). Решение — **отдельная таблица `wishlist`**, списки
  полностью независимы; домен может быть в обоих. Плюс парная кнопка
  «убрать из wishlist» в карточке `/whois`.
- Поддомены: WHOIS берётся у registrable-родителя (eTLD+1 через
  **tldextract**), DNS/SSL — у самого поддомена. PSL в **оффлайн-режиме**
  с bundled snapshot (без сети в горячем пути), `include_psl_private_domains=False`.
- Процесс: GitHub = источник правды; исполнитель пишет только в git;
  один таск = ветка `task/NNNN-slug` = PR; merge — архитектор.

## Следующий шаг

🟢 **ТЕКУЩЕЕ (2026-05-30):** На main готова вся подсистема **email-intel**
(ADR 036, TASK-0015…0018: схема, парсеры MX/SPF/DKIM/DMARC, ARQ-задачи/
scheduler/уведомления, UX `/whois` + toggle'ы + локали) и **instance-тег**
админ-алертов (TASK-0019). main pyproject пока 0.9.2 (версия легитимно
отстаёт от фич).

Выпущен **hotfix v0.9.3** (тег `v0.9.3` → `e055d67`) — ТОЛЬКО instance-тег,
отдельной веткой `release/0.9.3` от `v0.9.2` (без email-intel/миграции, чтобы
ops-фикс можно было катить в прод изолированно).

✅ **Релиз v0.10.0** (`b081c9a`): email-intel (MX/SPF/DKIM/DMARC, ADR 036).
✅ **Релиз v0.10.1** (`772bf58`): hotfix — кнопка «Мои домены» в `/start`
падала (`cmd_list` без `redis`/`state`, дрейф сигнатуры, TASK-0020) +
**anti-drift конвенция** в `CLAUDE.md`/шаблоне аудита (моки со `spec`/`autospec`,
grep вызовов при смене сигнатуры, миграции на Postgres).

✅ **ADR 037 написан** (TASK-0021, design — done): subdomain enumeration через
**crt.sh**, v0.11 = **on-demand** команда `/subdomains` (read-only список +
opt-in через `/add`, авто-добавления нет, лимит 50k); запрос через ARQ + кэш
`subdomain_enum_cache` + graceful degradation. Периодический мониторинг новых
поддоменов + алерты → v0.12 (ADR 038).

✅ **TASK-0022 смержен** (PR #15 → `940eea1`): схема `subdomain_enum_cache`
(PK registrable, JSONB subdomains, scheduling/reachability/failure-поля),
модель, репозиторий, миграция от head `20260529_email_intel` (дефолты
SQL-литералами now()/0, урок TASK-0008). Round-trip покрыт CI-smoke на Postgres.

✅ **TASK-0023 смержен** (PR #16 → merge-commit `8ed53cd`): `src/subdomains/`
(client/parser/scheduler/types) + ARQ-задача `check_subdomains` (redis-guard
`ctx[sync_redis]`, upsert/update_fail, graceful degradation), регистрация в
`arq_config` (functions, on-demand без cron). Парсер: dedup/wildcard/IDN-punycode/
registrable-фильтр, 19 юнит-тестов. Ревью-долги вынесены в **TASK-0025**.

✅ **TASK-0024 смержен** (PR #17 → merge-commit `57e4e41`): команда
`/subdomains` — список поддоменов (имена в тексте + на кнопках) + opt-in через
`DomainService.add_for_user`. Прошёл два круга ревью: callback переведён на
`idx` (фикс переполнения лимита Telegram 64б — на длинных FQDN было до 65+б,
стало ≤45б), статусы `added/added_pending/promoted` = успех (track и track_all),
убран неиспользуемый `redis`-параметр. Тесты: guard `callback≤64`, success-пути
`added_pending`/`promoted`, track_all `promoted`.

✅ **TASK-0025 смержен** (PR #18 → merge-commit `79c1f7f`): fast-follow по
долгам 0023 — юнит-тесты `scheduler` (11, все TTL-ветки + tz-guard),
`update_fail` → UPSERT (первый фейл персистится: `fail_count=1`/инкремент,
`is_reachable=False`), `error_type` унифицирован (`parse_error`/`unavailable`),
`QUERY_TIMEOUT` удалён. Ревью v1: исправлен off-by-one в `check_subdomains`
(`fail_count=current+1` — счётчик ПОСЛЕ фейла) + guard-тесты на первый/второй
фейл (`next_check_at ≈ 1ч`).

**🟢 Вся v0.11 (ADR 037, subdomain enumeration) закрыта на main**: ~~0022~~ ✅
(схема) → ~~0023~~ ✅ (crt.sh-клиент/парсер/ARQ) → ~~0024~~ ✅ (UX /subdomains
+ opt-in) → ~~0025~~ ✅ (fast-follow). Открытых задач — 0. `handoff.py validate`
зелёный.

✅ **Релиз v0.11.0 выпущен** (тег `v0.11.0` → `0d175ec`): bump pyproject
`0.10.1→0.11.0`, секция `[0.11.0]` в `CHANGELOG.md`. Аннотированный тег на
текущем main. Осталось — **деплой** (`bash scripts/deploy.sh`).

✅ **ADR 038 написан** (TASK-0026, design — done): периодический мониторинг
новых/исчезнувших поддоменов поверх `subdomain_enum_cache` (ADR 037), по образцу
SSL/DNS. Решения: per-domain `track_subdomains` (**default false** — явный
opt-in, crt.sh-нагрузка), сигнал new+removed (`notify_subdomain_new/removed`,
оба default true), частота per-user (`User.subdomain_check_interval_days`=7 +
per-domain override), scheduler по образцу `ssl_scheduler_tick`
(`next_check_at = now + min(интервалов подписчиков)`, floor 1д), diff
`compute_subdomain_diff` (baseline `old=None`→пусто), fan-out
`notify_subdomain_changes`.

Заведены таски v0.12: **TASK-0027** (схема toggles+interval) → **0028**
(diff + scheduler + интеграция в check_subdomains) → **0029** (уведомления +
UX toggles/FSM-интервал + локали) → **0030** (комплексный аудит). Цепочка
последовательная. После 0030 — релиз v0.12.0.

✅ **Релиз v0.11.1 выпущен** (тег `v0.11.1` → `9b0c940`): багфикс wishlist по
отзывам (ADR 039). Корень — `is_wishlist` как флаг на общей строке
`user_domains` делал tracking и wishlist взаимоисключающими (домен пропадал из
`/list` при добавлении в wishlist). Решение — отдельная таблица `wishlist`
(полная независимость) + кнопка «убрать из wishlist» в `/whois`. **TASK-0031**
(схема + миграция переноса + drop `is_wishlist`) и **TASK-0032** (развязка всех
вызовов + UX-кнопка + локали) смержены одним PR **#22** (merge `47b038c`).
Миграция `20260530_wishlist` переносит данные и дропает колонку, downgrade
обратим. CI зелёный (в т.ч. migration round-trip на Postgres).

**Следующий шаг**: **деплой v0.11.1** (`bash scripts/deploy.sh`) — выкатить
багфикс в прод. Затем разблокировать стек v0.12 (см. ниже).

✅ **v0.12 код влит на main** (2026-05-31): мониторинг новых/исчезнувших
поддоменов (ADR 038). Стек 0027→0028→0029 ребейзнут на пост-v0.11.1 main и
смержен по очереди: **TASK-0027** (PR #19 → `f59720d`, схема toggles +
`User.subdomain_check_interval_days`, миграция `20260530_subdomain_monitor`),
**TASK-0028** (PR #20 → `dd06625`, `compute_subdomain_diff` baseline-safe +
scheduler floor 1д + интеграция в `check_subdomains`), **TASK-0029** (PR #21 →
`f87632b`, fan-out `notify_subdomain_changes` + toggle'ы/FSM в `/whois` + локали).
Alembic-head единственный (`20260530_subdomain_monitor`). По ходу ревью
поймано и исправлено: multi-head (down_revision миграции не был перецелен на
`20260530_wishlist`) и пустое уведомление (гард по `len(lines)`, а не по toggle'ам).

✅ **TASK-0030 — аудит v0.12 проведён** (2026-05-31, отчёт
`handoff/audits/AUDIT-2026-05-31-v0-12-subdomain-monitor.md`). Рантайм-код
здоров (миграция single-head/обратима, нагрузка на crt.sh ограничена, diff
baseline-safe, нет sensitive-логирования, hot path async). Вердикт —
**fix-then-go**: главный риск в тестах, а не в коде. Заведены: 🟠 **TASK-0033**
(тесты fan-out `notify_subdomain_changes` — дедуп/mute/toggle'ы/blocked/журнал),
🟠 **TASK-0034** (тесты success+diff→enqueue и baseline-no-enqueue в
`check_subdomains`), 🟡 **TASK-0035** (N+1 в fan-out + ordering-зависимый дедуп
toggle'ов — follow-up, не блокер).

✅ **Блокеры аудита закрыты** (2026-05-31): 🟠 **TASK-0033** (PR #23 → тесты
fan-out `notify_subdomain_changes`: дедуп/mute/toggle'ы/blocked/Forbidden/
обрезка/журнал) и 🟠 **TASK-0034** (PR #24 → тесты success+diff→enqueue и
baseline-no-enqueue в `check_subdomains`) смержены в main архитектором. Оба
покрытия — со `spec`/`autospec` (anti-drift), ассерты сверены с локалями.

**Следующий шаг (релизная цепочка v0.12.0):** по решению владельца
(2026-05-31) **все** фиксы аудита влиты в v0.12.0. Смержены архитектором:
🟠 **0033** (PR #23) ✅, 🟠 **0034** (PR #24) ✅, 🟡 **0035** (PR #25 →
устранён N+1 + ordering-independent агрегация toggle'ов, проверено код-ревью:
один батчевый `get_by_ids`, `effective_notify_* = any(...)`, any-muted
исключает юзера; 0033-инварианты сохранены) ✅. ✅ **Все фиксы аудита смержены** (2026-05-31): 🟠 0033 (PR #23), 🟠 0034
(PR #24), 🟡 0035 (PR #25), 🟢 **0037** (PR #26 → html.escape в нотификациях +
FSM-cap интервала через `Limits`; прошёл второй круг ревью — добавлен
FSM-cap тест). **Все блокеры v0.12.0 закрыты.**

✅ **Релиз v0.12.0 выпущен и задеплоен** (2026-05-31): TASK-0036 (PR #27)
смержен архитектором, `pyproject` 0.12.0, секция CHANGELOG `[0.12.0]`,
аннотированный тег `v0.12.0` запушен, **GitHub Release опубликован владельцем**,
**деплой в прод выполнен владельцем**.

✅ **Новый раздел спроектирован — v0.13.0, ADR 040** (2026-05-31, решение
владельца): углублённый почтовый слой + on-demand deep-views в карточке
`/whois`. Объём: deep email (SPF include-резолвинг + лимит 10 lookups,
MTA-STS, TLS-RPT, DANE/TLSA, BIMI), инлайн **MX + краткий статус** SPF/DMARC
в первом сообщении, кнопки «Глубокий e-mail» и «Поддомены» (on-demand, «⏳
ищу…»), фикс «свежести» карточки (пустой кэш → плейсхолдер, а не пусто — это и
была причина «не вижу почту»).

Заведена цепочка: **TASK-0038** (deep-парсеры/коллекторы) → **0039** (on-demand
ARQ + кэш `email_deep_cache`) → **0040** (инлайн MX+статус + фикс свежести) →
**0041** (кнопка «Глубокий e-mail») → **0042** (кнопка «Поддомены»,
переиспользует ADR 037) → **0043** (аудит v0.13) → **0044** (релиз v0.13.0).
Цепочка последовательная (depends_on проставлены).

✅ **v0.13 фич-код влит и протестирован** (2026-06-02): 0038 (deep-парсеры) →
0039 (ARQ+кэш `email_deep_cache`) → 0040 (инлайн MX+freshness) → 0041
(кнопка deep-email + `format_email_deep`) → 0042 (кнопка «Поддомены») → 0045
(anti-drift) → 0046 (тесты + фикс краша KeyError `exceeds`). Все смержены.

✅ **Аудит v0.13 проведён** (TASK-0043, архитектор, отчёт
`handoff/audits/AUDIT-2026-06-02-v0-13-deep-email.md`). Вердикт **fix-then-go**.
Подсистема здорова (on-demand only, single alembic-head, graceful, html.escape,
тесты со spec). Заведены: 🟠 **TASK-0047** (SSRF MTA-STS: отсечение приватных IP
до HTTPS GET + строгий TXT-матч `v=STSv1`) — **блокер тега**; 🟡/🟢 **TASK-0048**
(callback-guard, on-demand-helper, SPF/DMARC ниты) — fast-follow v0.13.1.
В CLAUDE.md добавлено правило: хотя бы один рендер-тест форматтера через
настоящий `t()` (урок 0046).

✅ **TASK-0047 закрыт и смержен** (2026-06-03): MTA-STS anti-SSRF +
DNS-rebinding (кастомный `TCPConnector`/`_SafeMtaStsResolver` + `close()`),
строгий TXT-матч `v=STSv1`, независимые A/AAAA. Happy-path тест исполнитель не
вывез (затык в моке aiohttp); архитектор применил корректный тест и смержил.

✅ **Релиз v0.13.0 выпущен** (TASK-0044): bump 0.12.0→0.13.0, CHANGELOG `[0.13.0]`,
тег `v0.13.0`, подготовка к деплою. Все блокеры аудита (0043/0047) закрыты;
фича-код + тесты + anti-drift в main.

✅ **TASK-0048 закрыт** (PR #33, cleanup: callback→registrable для
subdomains/deep_email, общий `_on_demand_card_view`, SPF lookup-счёт по RFC 7208
+ фильтр `all` из sources, DMARC compact через locale-ключ). Стале-ассерт
`-all in sources` в `test_spf_recursive_include` поправлен архитектором при
мерже (исполнитель не прогнал полный pytest — суит был бы красный).

✅ **Спроектирован v0.14 — стабилизация/тех-долг** (2026-06-04, выбор владельца).
ADR 041 (FSM `MemoryStorage`→`RedisStorage`). Заведены таски: **0049**
(html.escape во всех 8 нотификаторах), **0050** (FSM→Redis, ADR 041), **0051**
(DENIC-значок «expiry скрыт реестром»), **0052** (интеграционные тесты ARQ на
pytest-docker + бенчмарк scheduler), **0053** (доки: MIGRATIONS.md + нормы
алертов), **0054** (аудит v0.14), **0055** (релиз v0.14.0). 0049–0053
независимы; 0054 depends на них; 0055 на 0054.

✅ **v0.14 стабилизация — код готов и проаудирован** (2026-06-08): смержены
**0049** (html.escape во всех нотификациях), **0050** (FSM→Redis, ADR 041),
**0051** (DENIC-значок), **0052** (интеграц-тесты ARQ на Postgres+Redis),
**0053** (доки). **Аудит 0054** —
`handoff/audits/AUDIT-2026-06-08-v0-14-stabilization.md`, вердикт **GO**
(🔴/🟠 нет; 🟢 → TASK-0056, опц. v0.14.1).

✅ **Релиз v0.14.0 выпущен** (2026-06-08, TASK-0055, архитектором напрямую):
bump `pyproject` 0.13.0→0.14.0, секция CHANGELOG `[0.14.0]`, тег `v0.14.0`.
v0.13.0 в проде (задеплоен ранее). Деплой v0.14.0 — `bash scripts/deploy.sh`
после зелёного CI.

✅ **Спроектирован v0.15 — админ/ops-слой** (2026-06-08, выбор владельца, план
изменён). **ADR 042.** Решения: бекапы Postgres ежечасно `pg_dump` локально
(ротация 36, verify); ежечасный ops-отчёт в админ-канал (статистика + статус
бекапа); дневной графический отчёт 21:00 МСК (matplotlib) + старая текстовая
сводка 06:00 остаётся; аудит-лог `audit_log` (retention 90д). Таски:
**0057** (схема audit_log) → **0058** (бекапы) → **0059** (ежечасный отчёт) →
**0060** (дневные графики) → **0061** (вписать audit() + retention) → **0062**
(аудит v0.15) → **0063** (релиз). 0057/0058/0060 независимы.

🔜 **Следующий этап после v0.15 — WebApp-слой (ADR 043, TASK-0064):** дизайн от
дизайнера (ссылка в теле TASK-0064), забрать + спроектировать когда дойдём.

✅ **v0.15 админ/ops-слой — код готов и проаудирован** (2026-06-09): смержены
0057 (audit_log + `audit()`), 0058 (ежечасный pg_dump, ротация 36, verify),
0059 (ops-отчёт + статус бекапа), 0060 (дневные графики 21:00 МСК), 0061
(audit() в инцидент-точки + retention 90д). Конфликты `arq_config`/settings/.env
разрешены union. **Аудит 0062** (`AUDIT-2026-06-09-v0-15-admin-ops.md`) — вердикт
**GO**, 🔴/🟠 нет; 🟢 → TASK-0065 (офсайт/шифрование бекапов). Этот слой закрывает
пробел, вызвавший недавнюю потерю данных (бекапов не было).

✅ **Релиз v0.15.0 выпущен** (2026-06-09, TASK-0063, архитектором): bump
0.14.0→0.15.0, CHANGELOG `[0.15.0]`, тег `v0.15.0`.

✅ **WebApp спроектирован — v0.16, ADR 043** (2026-06-09). Дизайн дизайнера
импортирован в `design/webapp/v1/` (Telegram mini-app, PIN Voice, 6 экранов, RU).
Решения: расширяем aiohttp-webhook под-роутером `/api/webapp`; auth через
Telegram `initData` (HMAC + auth_date TTL, stateless); фронт React+Vite (токены
PIN Voice as-is), nginx (static + proxy); health-score на бэке; PII-скоуп.
Таски: **0066** (backend auth+read API) → **0067** (frontend foundation) →
**0068** (список+карточка) → **0069** (дашборд/календарь/алерты/«Ещё») →
**0070** (write-действия) → **0071** (аудит, security-heavy) → **0072** (релиз).
Можно отгрузить read-only (0066–0069) первой вехой, действия (0070) — следом.

⚠️ **Найдено при подготовке тасков:** модели «групп/тегов» в БД нет, а дизайн её
требует → заведён **TASK-0073** (схема групп) как зависимость грейс-фул-
группировки. initData-валидация в 0066 уточнена точным алгоритмом Telegram.

⚠️ **v0.16: интеграция сорвана — возврат на консолидацию (2026-06-09).**
Исполнитель сдал 0066–0070, но как **5 независимых снимков от main**, которые
переписывают одни и те же фронт-файлы по-разному (не git-стек). Нет цельной
собираемой ветки: 0070 откатывает фронт до фундамента без экранов, 0069 без
части компонентов 0068, backend дублирован в 0066/0070. Слить нельзя, аудит
бессмысленен. **0066–0070 → blocked**, заведён **TASK-0074** (консолидация в
ОДНУ сборочную ветку: backend read+write+auth + полный консистентный фронт,
`vite build` + `pytest` зелёные). 0073 (схема групп) по-прежнему нужен.
Урок процесса: webapp надо было вести стеком (один таск = ветка от свежего
main/предыдущего), а не параллельными снимками.

✅ **TASK-0074 консолидация смержена** (2026-06-09, PR #49 → `fa83c87`).
Одна сборочная ветка от свежего main: backend `src/bot/webapp/` (auth.py —
точный initData HMAC + TTL replay-guard; api.py — read-роуты + write
toggle/add/remove/wishlist/settings с **ownership-скоупом по `user_id`** и
`audit()` на мутациях; `add` через `DomainService` для лимитов; health_score;
mount в webhook), полный фронт `webapp/` (Vite+React, 6 экранов, компоненты,
токены PIN Voice + TG chrome, `lib/{telegram,api,domain}`). `vite build` ✓,
`pytest test_webapp_auth` 5/5 ✓, ruff/mypy(api.py) ✓. **0066–0070 → done**
(superseded by 0074). Ревью-нити вынесены в аудит 0071: dev query-param
`initData` fallback (leak-surface), raw `sa_delete` в хэндлере (мимо репозитория),
`getattr(result,...)` drift, **демо-fallback данные в экранах** (`.catch(()=>{42 доменов…})`
покажет фейк при сбое API — убрать до релиза), bulk/import/alerts-read = stubs.
**0071 depends → [0074, 0073].**

✅ **ХОТФИКС v0.15.1 — код влит, ревью + архитекторский follow-up** (2026-06-09).
Прод-баги #1–#4 (фидбек после деплоя v0.15.0): on-demand кнопки и карточка `/whois`
не доставляли результат фоновой работы; deep-email пустой.

- **0075** (досыл on-demand кнопок «Поддомены»/«Глубокий e-mail») — ✅ принято
  как есть: передаёт `deliver_chat_id`/`lang` в задачу, доставка через `ctx["bot"]`
  (инициализируется в `_on_startup`), reuse `format_email_deep`.
- **0076** (доставка MX/SSL/DNS в карточке досылом отдельным сообщением) —
  механизм рабочий, но исполнитель **захардкодил тексты в обход локалей**
  (нарушение CLAUDE.md) + мусорные само-присваивания + `locals().get()`.
  **Архитектор поправил:** вынес 3 ключа `tasks.deliver.{dns,ssl,email}_update`
  в ru/en, заменил f-строки на `t(...)`, убрал мёртвый код. Проверено реальным
  `t()` (ru+en, без `{}`-остатков).
- **0077** (пустой deep-email) — диагноз исполнителя **не подтверждён**: он
  захардкодил `nameservers=["1.1.1.1","8.8.8.8"]`, но `email_intel/client.py`
  использует тот же дефолтный resolver и в проде резолвит MX/TXT → resolver не
  виноват, а форс публичных DNS **рискован** (ufw-egress на хосте мог бы сломать
  deep-DNS). **Архитектор откатил nameservers-хардкод**, оставил диагностику-логи
  (mx_hosts, старт сбора). Настоящую причину #4 ловим по логам в проде; если deep
  по-прежнему пуст — отдельный таск с прод-данными.

⚠️ **Процесс-нарушение:** исполнитель собрал 0078 и **запушил прямо в `main`** +
тег `v0.15.1` до ревью архитектора (правило: merge/release — только архитектор,
прямой push в main запрещён). Дефекты 0076/0077 уехали в main. Исправлено
forward-фиксами (история main не переписывалась — публичный репо), **тег `v0.15.1`
перенесён на исправленный HEAD** (тег молодой, в прод не выкатывался).

✅ **ХОТФИКС v0.15.1** (TASK-0078): pyproject 0.15.0→0.15.1, CHANGELOG `[0.15.1]`,
тег `v0.15.1` → исправленный main.

✅ **ХОТФИКС v0.15.2 — настоящая причина «MX не видно / deep пуст»** (2026-06-10).
Прод после деплоя v0.15.1: на `pinspb.ru` (MX `10 emx.mail.ru` есть — подтверждено
DoH) карточка не показывала **даже MX**. **Корень (код, не только сеть):**
`fetch_email_intel` любой не-NXDOMAIN сбой резолва MX (timeout/NoNameservers/
резолвер не сконфигурирован) трактовал как «MX нет» → кэш `is_reachable=True,
mx=[]`, карточка показывала ложное «MX: не настроен».

- **TASK-0079** (смержен, ревью архитектора): `classify_dns_exc` (NXDOMAIN/NoAnswer
  = «нет записей»; timeout/NoNameservers = `dns_unreachable` → карточка «не
  отвечает», не ложное пусто). Общий `build_resolver(settings)` с override через
  `DNS_NAMESERVERS` (дефолт — системный resolver, без регрессий) — ops-рычаг, если
  DNS в контейнере воркера ограничен. Диаг-логи. 9 групп тестов + интеграц на
  pinspb.ru; архитектор прогнал локально 14/15 (1 фейл — `datetime.UTC` на py3.10
  в песочнице, в CI/3.11 зелёный), ключевой регресс проходит. Исполнитель на сей
  раз вёл PR-flow корректно (ветка + in_review, без прямого push в main).
- **TASK-0080** (релиз): pyproject 0.15.1→0.15.2, CHANGELOG `[0.15.2]`, тег
  `v0.15.2`, ops-раздел в `docs/deployment.md` (диагностика DNS воркера +
  `DNS_NAMESERVERS`).

⚠️ **Открыто (ops, не код):** нужно подтвердить прод-диагностикой, резолвит ли
воркер DNS (`docker exec ww-worker python -c "import dns.resolver;
print(dns.resolver.resolve('pinspb.ru','MX'))"`). Если падает — выставить
`DNS_NAMESERVERS=1.1.1.1,8.8.8.8` + ufw-allow 53. Код теперь честный; реальный
показ MX зависит от рабочего DNS в воркере.

✅ **TASK-0073 группы/теги смержены** (2026-06-10, PR #54). `domain_group` +
`user_domain_group` (составной PK, cascade-FK, миграция `20260610_domain_group`
от `20260609_audit_log`). `GroupRepository`: ownership-скоуп на attach (и группа,
и домен — нет cross-user), idempotent через `ON CONFLICT DO NOTHING`,
`list_with_counts` одним outerjoin+group_by (без N+1). API `/groups` (GET/POST/
DELETE) + `/domain/{id}/groups` (attach), scoped по `user.id`, `audit()` на
мутациях. **Тесты исполнитель не приложил — архитектор дописал** (unit: валидация
`kind`, прогнал локально 3/3; интеграц на Postgres: idempotent/ownership/cascade/
counts, CI-gated; round-trip миграции — уже в `test_migrations.py`). Разблокирует
аудит 0071.

✅ **TASK-0071 — security-аудит v0.16 проведён** (2026-06-10, архитектор, отчёт
`handoff/audits/AUDIT-2026-06-10-v0-16-webapp-security.md`). Вердикт **FIX-THEN-GO**.
Здорово: initData-HMAC корректен, ownership на всех write-роутах, audit на
мутациях, фронт без XSS, initData идёт заголовком (не URL). Заведены фиксы:
- 🔴 **TASK-0081** — эндпойнты-заглушки (`/bulk`, `/alerts/read`, `/import`)
  возвращают `{"ok":true}`, **врут об успехе** → реализовать или 501+hide.
- 🔴 **TASK-0082** — фейковые demo-данные на фронте (`Dashboard`=«42 домена»,
  `Alerts`=«demo.ru») при сбое API → убрать, error/empty-state.
- 🟠 **TASK-0083** — security: initData TTL 24ч→1ч (F3), dev-initData-в-URL
  гейтить за environment (F4), CORS-preflight ломается при cross-origin
  (auth-mw отдаёт 401 на OPTIONS, F5), raw `sa_delete` в хэндлере → репозиторий
  (F6), нет CSP в nginx (F7).
- 🟢 **TASK-0084** — ниты (длины полей группы, CORS Allow-Headers, доки
  replay-риска), fast-follow v0.16.1.
**0072 (релиз v0.16) depends → [0071, 0081, 0082, 0083].**

✅ **0081/0082/0083 смержены — все блокеры аудита 0071 закрыты** (2026-06-11, PR
#55/#56/#57, ревью архитектора). **0081** (F1): `/bulk` (delete/add_to_group,
scoped), `/import` (реальный через `csv_io`+`DomainService`, счётчики
imported/invalid/truncated), `/alerts/read` — честный ack (read-флага в модели
нет, задокументировано); попутно фикс латентного no-op `remove_wishlist`.
**0082** (F2): убран demo-fallback во всех экранах → error-state с retry + честный
empty; «Прочитать все» теперь зовёт `markAlertsRead`. **0083** (F3–F7): initData
TTL 24ч→1ч, dev-initData-в-URL гейтнут за `environment=development`, `OPTIONS`
пропускается до auth (preflight ок), raw `sa_delete` → `DomainRepository.remove_by_id`,
CSP в nginx + docs. Архитектор прогнал локально webapp_auth + groups + dns-classify
тесты (зелёные); api.py-оверлап 0081↔0083 слит чисто.

✅ **РЕЛИЗ v0.16.0 выпущен** (2026-06-11, TASK-0072, архитектором): bump
0.15.2→0.16.0, CHANGELOG `[0.16.0]`, тег `v0.16.0`. Telegram WebApp (ADR 043):
дашборд/список/карточка/календарь/алерты/«Ещё», backend `/api/webapp` read+write
+initData-auth, группы/теги, CSV-импорт. Аудит 0071 (F1–F10) закрыт; фиксы
0081–0084 влиты. 0084 также ресинкнул uv.lock (matplotlib drift).

✅ **v0.16.0 задеплоен в прод** (2026-06-11, владельцем). Telegram WebApp живой:
backend `/api/webapp` + mini-app (дашборд/список/карточка/календарь/алерты/«Ещё»),
группы/теги, CSV-импорт. v0.15.2 задеплоен ранее.

**Следующий шаг:** **v1.0** — web-дашборд вне Telegram, публичный API,
орг-аккаунты, Prometheus. Перед стартом — спроектировать ADR (новый этап).
Опционально: следить за прод-фидбеком по webapp (как было с email/MX —
реальные UX-баги ловятся только в Telegram).

---

История ниже — для контекста (аудит v0.9.0 и патчи v0.9.1/v0.9.2):

Аудит v0.9.0 (TASK-0006/0007) завершён. Отчёт + дополнение:
`handoff/audits/AUDIT-2026-05-29-v0-9-0-poddomeny-psl.md`.

✅ **Релиз v0.9.1 выпущен** (тег `v0.9.1` → `b1a6cd9`): миграция registrable
в починенном виде, CI smoke-test миграций, mypy зелёный. Тег `v0.9.0` оставлен
как есть (исторически содержит дефектную миграцию). Критичная часть аудита
закрыта. Смержены:
**TASK-0008** (PR #6) — миграция `..._0000` починена in-place (`''`, валидный
default + DROP DEFAULT; SQL валиден для Postgres); **TASK-0013** (PR #8) — mypy
narrowing в whois.py, шаг `mypy` снова зелёный; **TASK-0009** (PR #7) — smoke-test
миграций на Postgres в CI + `env.py disable_existing_loggers=False`, тест
изолирован через subprocess. CI на main зелёный.

История фиксов (для контекста): первичный аудит занизил баг миграции до medium;
повторный эскалировал до 🔴. PR #5 (band-aid `..._0001`) отклонён. В ходе
TASK-0009 всплыли две неочевидные связки через глобальное состояние:
alembic `fileConfig` гасил логгер локалей (→ caplog-тест) и in-process
`asyncio.run`+asyncpg тёк сокетами/event loop (→ `filterwarnings=error` ронял
сторонний тест) — обе закрыты.

⚠️ **Тег `v0.9.0` уже опубликован и указывает на коммит `c3abd78` со СЛОМАННОЙ
миграцией** (фиксы влиты позже). Переписывать опубликованный тег не будем —
выпускаем патч **v0.9.1** на текущий main (**TASK-0014**: bump pyproject 0.9.0→
0.9.1, секция CHANGELOG [0.9.1], исправить ложную фразу в [0.9.0], тег v0.9.1).
Прод (по этому STATE) на v0.8.1 — сломанный v0.9.0, скорее всего, не
деплоился.

✅ **Релиз v0.9.2 выпущен** (тег `v0.9.2` → `1ea7170`): TASK-0010 (tldextract
`cache_dir=None` + реальный no-network тест) и TASK-0011 (доки tldextract/PSL).
Весь раздел v0.9.x закрыт.

✅ **ADR 036 написан** (TASK-0012, design — done). Решения: v0.10 = только
email/policy-записи (**MX/SPF/DKIM/DMARC**, сбор + базовая диагностика),
параллельная подсистема `email_intel_cache` + per-domain toggle'ы (стиль
ADR 029); subdomain enumeration вынесен в **v0.11** (источник — CT-логи/crt.sh,
будущий ADR 037).

Заведены исполнительские таски v0.10: **TASK-0015** (схема/миграция) →
**0016** (парсеры MX/SPF/DKIM/DMARC + diff) → **0017** (ARQ-задачи/scheduler/
уведомления) → **0018** (UX `/whois` + toggle'ы + локали). Цепочка
последовательная (каждый depends на предыдущем). После 0018 — релиз v0.10.0.

## Последняя сессия

**2026-06-07 (исполнитель + архитектор) — TASK-0093: relay/whoisd — короткий TTL негативных ответов**

Закрыт первоисточник инцидента discozavr.ru. Корень: whoisd (proxy на
прод-хосте и edge на VDS) кэшировал ответ TCI по принципу «useful vs error»,
а не «registered vs free» — легитимный «No entries» (len>50, не рейтлимит)
считался полезным и жил 24ч. Плюс лаг самого TCI: «No entries» пришёл за
~13 мин ДО фактической регистрации (22:28 vs 22:41), и stale-версия
застряла на сутки. Фикс (на хостах, в git — только отчёт): `NO_DATA_RE`
в whoisd → негативные ответы кэшируются ≤1ч (`*_TTL_NEG=3600`), позитивные
по-прежнему 24ч; `ok=true` для «No entries» сохранён, чтобы бот видел текст
и 0092 мог отличать free от ошибки. В связке с 0092 (RDAP-verify) симптом
закрыт с обеих сторон. **При мерже отчёта удалены IP/SSH/имя ключа**
(публичный репо). Отчёт: `docs/sessions/2026-06-07_task-0093-relay-stale-no-entries.md`.

✅ Хвост «whoisd вне git» закрыт: whoisd живёт в отдельном репо
**nmetluk/whois-proxy** (был с самого начала). Хостовый патч перенесён
туда — commit `2ae4442` (ADR 011 whois-proxy): `NO_DATA_RE` + `is_no_data`
+ `NO_DATA_TTL=600` для ru_upstream/local веток, systemd-юниты обновлены.
При следующем апдейте whoisd берётся из репо — патч не потеряется.

---

**2026-06-07 (архитектор, №7) — TASK-0092: RDAP-верификация «свободен» (ADR 045)**

По уликам отчёта 0091 (легитимный stale «No entries» от relay/TCI):
в `lookup_domain` добавлен `_verify_unregistered` — «свободен» из
WHOIS-текста перепроверяется независимым RDAP (positive beats negative);
RDAP registered → показываем ЗАНЯТ; RDAP недоступен → честное
«подтвердить не удалось» (`free_unverified`). Плюс guard «сбой ≠ свободен»
(`looks_like_upstream_error`: рейтлимит/HTML/502 → WhoisError) в
proxy_client и direct-пути. Без миграций (флаги в raw_data). 16 новых
тестов (вкл. реальный текст TCI из улик 0091), 267 смежных зелёные.
Открыт TASK-0093 (инфра): relay/VDS — негативные ответы кэшировать коротко.
Отчёт: `docs/sessions/2026-06-07_task-0092-free-verification.md`.

---


**2026-06-07 (executor) — TASK-0091: Прод-диагностика — зарегистрированный домен 2 суток «свободен» (discozavr.ru)**

Симптом: discozavr.ru (зарег. ~2д назад) → бот показывает «свободен» (даже после истечения кэшей).

Улики:
- whois_cache: 0 rows (домен не tracked, не orphan'ится в persistent).
- Proxy (whois_ru_upstream, cached): `No entries found for the selected source(s).\n\nLast updated on 2026-06-04T22:28:01Z` (ok:true, но текст negative).
- Прямой whois -h tcinet с хоста: network unreachable (43/tcp ограничен; прокси имеет доступ).
- Парсер (в worker): `_looks_like_not_found` → True на "no entries found" → is_registered=False (точно воспроизведено).
- Сравнение: yandex.ru → state: REGISTERED + ns.

Вывод: «свободен» родился в **RU-relay (TCI)** (вернул no-entries) + **parser** (широкий substring NOT_FOUND_PATTERNS по всему тексту, без различения "ошибка upstream" vs "реально free"). Совпадает с гипотезой таска. on-demand пути (не только scheduler) затронуты.

Без код-изменений. Рекомендация: TASK-0092 (ужесточить free-детекцию per-zone, "сбой ≠ свободен", positive state: REGISTERED для .ru, тесты).

Отчёт: `docs/sessions/2026-06-07_task-0091-prod-diagnose-stale-free.md`.

---

**2026-06-05 (архитектор, №6) — TASK-0090: DNS-отчёт (ADR 044)**

Новая on-demand фича по запросу владельца: кнопка «🧾 DNS-отчёт» в карточке
/whois выгружает все DNS-записи домена (SOA/NS/A/AAAA/CNAME/MX/TXT/SRV/CAA +
PTR + DNSKEY/DS + AXFR-проба) текстовым файлом, сгруппированными по типам.
Новая подсистема `src/dns_report/` (client/formatter/types) + ARQ-задача
`check_dns_report` (без БД-кэша, redis-guard, доставка .txt, фейл→0086).
TXT через `txt_to_str` (урок 0089). 11+2 теста. Milestone v0.17.0.
Отчёт: `docs/sessions/2026-06-05_task-0090-dns-report.md`.

---

**2026-06-05 (архитектор, №5) — TASK-0089: фикс TXT.to_unicode() по результатам прод-диагностики 0088**

Отчёт исполнителя по TASK-0088 (качественный, DoD выполнен) опроверг
гипотезы «несвежий worker»/«egress» и дал точный `last_error`:
`'TXT' object has no attribute 'to_unicode'`. У TXT-rdata dnspython
такого метода никогда не было (есть у Name) — 7 вызовов в
client.py/deep_client.py роняли email-intel и deep для любого домена
С TXT-записями (домены без TXT проходили — отсюда «то работает, то нет»).
Тесты были зелёными из-за моков несуществующего метода — **четвёртый
anti-drift-инцидент**. Фикс: `txt.py::txt_to_str` (rdata.strings,
RFC 7208 §3.3), тесты на реальных rdata, моки заменены. 171 email-тест
зелёный. Отчёт: `docs/sessions/2026-06-05_task-0089-fix-txt-rdata-to-unicode.md`.
Хвост из 0088: crt.sh 502 transient — кандидат на retry-таск.

---

**2026-06-05 (архитектор, №4) — TASK-0086: on-demand задачи сообщают об ошибке + диагностика прод-инцидента**

Жалоба «поддомены не присылаются, MX пуст, deep email нулевой»: код
доставки/email-слоя идентичен рабочему v0.15.2 (diff пуст) — корень на
проде (несвежий worker-образ или сломанный egress из контейнеров),
чек-лист для админа — `docs/sessions/2026-06-05_diagnosis-ondemand-email-prod.md`.
Системный пробел закрыт TASK-0086: `deliver_ondemand_failure` вшит в
fail-paths всех 5 задач с `deliver_chat_id` — при фейле пользователь
получает «⚠️ Не удалось…», а не тишину. 17 новых тестов (реальный `t()`,
spec-моки). Отчёт: `docs/sessions/2026-06-05_task-0086-ondemand-failure-delivery.md`.

---

**2026-06-05 (архитектор, №3) — TASK-0085: кнопка WebApp в /start + /webapp + vite base '/app/'**

Upstream кода кнопки запуска WebApp, который жил только в локальном stash
на прод-машине (отчёт админа `2026-06-05_prod-webapp-button-missing-after-hotfix.md`).
`Settings.webapp_url`, `start_keyboard(…, webapp_url=…)` с `WebAppInfo`,
`cmd_webapp` (`/webapp` `/app` `/dashboard`), локали ru/en, `vite base '/app/'`,
тесты клавиатуры 3/4 кнопки. Smoke совпал с прод-верификацией админа 1:1.
После контрольного редеплоя из чистого main — дропнуть stash на проде.
Отчёт: `docs/sessions/2026-06-05_task-0085-webapp-launch-button.md`.

---

**2026-06-05 (архитектор, hotfix в main, №2) — webapp: 500 на portfolio/dashboard из-за дрейфа полей EmailIntelCache**

Прод-баг: домены есть в `/list`, но WebApp показывал demo; реальные данные —
только на «Алертах». Корень: `_shape_domain` обращался к несуществующим
полям `EmailIntelCache` (`email.mx`/`spf`/`dkim`/`dmarc` вместо
`mx_records`/`spf_record`/`dkim_selectors`/`dmarc_policy`) → AttributeError
→ 500 на `/portfolio`, `/domain/{id}`, `/dashboard`; `/alerts` email-кэш
не трогает, потому работал. Demo-fallback в ListScreen (хвост TASK-0082)
маскировал 500 под «Демо». **Третий инцидент anti-drift-класса**
(после TASK-0017, TASK-0020). Фикс: шейпер на реальные поля, 4 теста на
реальных ORM-моделях (red→green подтверждён), demo-fallback и demoD
удалены → честные error/empty-state. Нужен редеплой (миграций нет).
Отчёт: `docs/sessions/2026-06-05_hotfix-webapp-500-email-intel-drift.md`.

---

**2026-06-05 (архитектор, hotfix в main) — webapp: восстановлено соответствие дизайну**

Real-world тест v0.16.0 в Telegram провалился: интерфейс «совершенно не
соответствует дизайну». Диагноз: исполнитель не перенёс CSS дизайна
(`design/webapp/v1/app/`, ~53 КБ, 194 класса), а написал свой с нуля
(~6,7 КБ) — 42 из 55 используемых классов не имели правил, 5 переменных
(`--pv-fg-body` и др.) не были определены; `telegram-web-app.js` не был
подключён в `index.html` (нет темы/BackButton/MainButton/initData);
шрифты шли с Google Fonts, который режется нашим же CSP (F7) — иконки
рендерились голым текстом; `npm run build` (tsc) вообще не проходил.
Фикс: дизайн-CSS портирован вербатим (tokens/ds/tg-chrome, минус
.tg-viewport/.tg-phone), шрифты самохостятся (@fontsource/pt-sans +
material-symbols), скрипт Telegram подключён, разметка ListScreen/DomainRow
приведена к канону дизайна, мёртвые Vite-файлы удалены. Верификация:
0 классов/0 переменных без определения, build зелёный.
Отчёт: `docs/sessions/2026-06-05_hotfix-webapp-design-fidelity.md`.

Открытые хвосты: demo-fallback в ListScreen пережил TASK-0082; иконочный
шрифт 5,3 МБ (нужен сабсеттинг); eslint webapp давно красный (43 ошибки,
pre-existing). Урок — реальный smoke в Telegram обязателен перед релизом UI.

**2026-06-05 (прод, после редеплоя hotfix) — WebApp launch button в /start пропала**
После деплоя 77819f8 (frontend design fidelity) на проде исчезла кнопка «📱 Дашборд (WebApp)» в /start + команды /webapp /app /dashboard (была в локальном dev-стэше, но не в main). В ww.txt после v0.16 прямо: «кнопка запуска в боте — в следующих итерациях».

Восстановлено точечно (только backend, frontend уже был переписан hotfix'ом):
- webapp_url computed в Settings (из webhook_base_url + /app/)
- start_keyboard(..., webapp_url=) + условная кнопка с WebAppInfo
- cmd_start принимает settings + передаёт url; новый cmd_webapp хэндлер
- локали (button.webapp + open_prompt + упоминания в greeting/help)
- тесты

Также применён base: '/app/' в vite.config (деплоймент-конфиг для nginx).

Верификация в контейнере + прод: 4 кнопки с web_app (или 3 без), health/monitor/webhook OK, /app/ отдаётся.

Сессия-отчёт: `docs/sessions/2026-06-05_prod-webapp-button-missing-after-hotfix.md`

Рекомендация: завести follow-up таск (или включить в v1 prep), сделать нормальный PR от свежего main. Код сейчас только на прод-машине (в образе), не в git main.

---

**2026-05-29 — повторный аудит v0.9.0 (эскалация)**

После первичного аудита (TASK-0006/0007, вывод «один medium») по запросу
владельца проведён повторный проход. Offline-рендером alembic подтверждено,
что миграция registrable_domain **не применяется на Postgres** — finding
эскалирован medium → 🔴 critical. TASK-0008 переписан и расширен (починка
миграции, не косметика). Заведены TASK-0009/0010/0011 (CI-тест миграций,
tldextract hardening, доки) и forward-таск TASK-0012 (ADR 036).
Дополнение к отчёту — в `handoff/audits/AUDIT-2026-05-29-v0-9-0-poddomeny-psl.md`.

## Открытые вопросы

Закрыты дефолтами в ADR 035: PSL — оффлайн bundled snapshot без сетевого
автофетча; `include_psl_private_domains=False`; поддомены в `/list` со
значком `↳`. Новых открытых вопросов нет.

## Последняя сессия — 2026-12-05 (TASK-0099)

Исправлены повторные ложные DKIM-уведомления: `None` после восстановления
пустого кэша и свежий `DKIMInfo([])` теперь означают одинаковый пустой набор.
1096 unit-тестов проходят, исправление применено в production после
проверенного ручного бекапа. Три live-проверки больше не показывают ложного diff.
Отчёт: `docs/sessions/2026-12-05_task-0099-dkim-false-change.md`.

Открытый follow-up: DNS-клиент должен различать временную ошибку проверки
селектора и подтверждённое отсутствие TXT, чтобы частичный сбой не выглядел
как удаление селектора. Этот контракт в текущем исправлении не меняется.
По дополнительному запросу владельца прежние lint/type/format блокеры CI
устранены в PR #61. Проходят Ruff, Black, mypy и полный GitHub CI: 1125 тестов
на реальных PostgreSQL/Redis, включая round-trip миграций. По поручению
владельца PR #61 слит в main (`4bf7e46`), TASK-0099 закрыт.

## Последняя сессия — 2026-12-05 (TASK-0100)

Обновлена статика WebApp, исправлены cache/fallback/CSP, добавлены error
boundary, frontend CI и безопасный отдельный деплой. Отчёт:
`docs/sessions/2026-12-05_task-0100-webapp-launch.md`. В нём явно записана
ошибка ранней диагностической сборки до свежего бекапа и последующая
корректная активация со свежим проверенным дампом. Проверка на телефоне
остаётся за владельцем. Main Mini App URL в BotFather отдельно от Bot API
menu, в этой сессии не изменён и через Bot API не прочитан.

## Последняя сессия — 2026-12-08 (TASK-0132)

CI подготовлен для пула из трёх личных VDS: отдельные repository runner'ы,
пользователь без sudo и rootless Docker на каждом. `CI_RUNNER_POOL=vds`
включён; внешний fork штатно проверяется на GitHub-hosted runner'е, в настройках
обязательно одобрение всех внешних участников. Ограничения постоянных публичных
runner'ов и откат описаны в `docs/ci-runners.md`.

[PR #67](https://github.com/nmetluk/whois-watcher/pull/67): полный CI на VDS зелёный,
1196 тестов на реальных PostgreSQL/Redis, WebApp build, handoff и smoke всех
трёх серверов. CI fixtures больше не поднимают второй комплект сервисов через
Compose; данные сервисов в tmpfs не оставляют анонимные тома на диске.
PR #67 слит в main 2026-12-08; маршрутизация уже работает. Production бота не менялся.
Отчёт: `docs/sessions/2026-12-08_task-0132-vds-ci-runners.md`.

## Архитекторская сессия — 2026-12-08

По поручению владельца PR #67 слит, handoff актуализирован для двух отдельных
сессий Codex. Опубликованы роли, активное назначение, стартовые инструкции и
TASK-0133 на усиление CLI. Обсуждение — [Issue #68](https://github.com/nmetluk/whois-watcher/issues/68).
Код задачи выполняется отдельной сессией; архитектор принимает будущий PR.
Отчёт: `docs/sessions/2026-12-08_architect-handoff.md`.


## Вопросы аудита TASK-0134 — 2026-12-10 (решения выше и в TASK-0138/0142)

Новая отдельная сессия возобновила существующий claim, интегрировала main
`693bec09` обычным merge и подготовила audit-only результаты:
[аудит](audits/AUDIT-2026-12-10-webapp-0104-0110.md),
[session](../docs/sessions/2026-12-10_task-0134-webapp-audit-resume.md).
Заключение — fix-then-go; F01 high по runtime advisory/code evidence,
F02–F08 по коду и обычным локальным regression tests. Предыдущие
экспериментальные scripts не запускались, их детали не перенесены.
TASK-0135…0142 остаются open, без назначения/claim/реализации.

Архитектору нужно определить DB↔queue/recovery гарантию F04 (TASK-0138):
enqueue-before-commit не атомарен с rollback, а простой перенос после commit
не сохраняет прежний queue-failure rollback контракт. Также согласовать
API rate budgets/failure policy F08 (TASK-0142) и порядок security refresh/
fixes. Схему/outbox и приоритеты аудитор самостоятельно не выбирает.
ACTIVE/план/приёмка этапа не меняются; review/merge и следующие назначения —
за архитектором. Production/внешние системы не проверялись и не менялись.

## Открытый design gate TASK-0138 — 2026-12-10

Исполнитель подготовил **proposed**, не accepted
[ADR047](../docs/decisions.md#047-durable-whois-check-intent-на-dbqueue-boundary-task-0138)
и [конкретное schema/protocol proposal](../docs/outbox-design.md).
Требуется архитектурное решение в Issue #95/draft PR по per-subscription intent
без coalescing; completion=cache success/error+SQL receipt (не Telegram delivery);
FK cancellation/retention7d/no historical backfill; epoch/lease fencing и
минимальным worker hooks; выравниванию bot Wishlist и сохранению W при failed
move, coverage bot download и UX/migration/test boundaries, включая proposed
commit_unknown response при потере подтверждения DB commit. Реализация,
миграция и закрытие F04 ещё не выполнялись. Task остаётся claimed; очередь и
ACTIVE не меняются. [Draft PR #96](https://github.com/nmetluk/whois-watcher/pull/96),
[session](../docs/sessions/2026-12-10_task-0138-outbox-design-phase1.md);
CI точного head публикуется в PR/Issue #95. Submit/in_review/done не выполнялись.

## Proposal revision TASK-0138 после gate review — 2026-12-10

[Design5.1](../docs/outbox-design.md) и
[review-fix session](../docs/sessions/2026-12-10_task-0138-pacing-design-revision.md)
предлагают concrete durable batch header/ordinal/eligibility cursor и serial
initial download publication с ARQ defer отдельно от lease/retry timestamps.
Есть DDL/transitions/healthy5s/long commit/restart/reconcile future matrix;
CancelledError сохраняет cancellation после cleanup, не ordinary503.
Пять основных направлений уже согласованы; повторный gate нужен только по
исправленной concrete schema/protocol/cancellation. PR96 draft/task claimed/
ADR047 proposed/F04 open; product changes/новая migration не разрешены.
