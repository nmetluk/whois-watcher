---
id: TASK-0114
title: Единый выпуск backend, миграций и WebApp
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0113]
branch: task/0114-unified-release
owner: codex
session: docs/sessions/2026-12-12_task-0114-review-fixes.md
pr: https://github.com/nmetluk/whois-watcher/pull/114
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/113
validated_head_sha: 42a55c691287e792a24154f4675943e6ff977364
merge_commit: d399e983c0df199ce7a243890e676ce70464ddee
---

# TASK-0114 — единый выпуск backend, миграций и WebApp

## Принято 2026-12-12

[Final review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6311031413)
принял final76eda052dc18a43525c914fbada6bcec09b698e4, merge
`d399e983c0df199ce7a243890e676ce70464ddee`. Все7 exact-head checks SUCCESS,
2647backend/417frontend/25native; R114-01/02 закрыты, CLI done подтвердил merge.
Исторические UNKNOWN и production boundary ниже сохраняются. Следующий0127
назначен отдельно в ACTIVE/Issue115; эта приёмка не является deploy/restore.

## Цель и основание

Один проверяемый release identity связывает source Git SHA, backend image,
WebApp assets и миграции. Рекомендация принята владельцем 2026-12-08;
[план19рекомендаций](../../PLAN_service_development.md). TASK-0104–0110,
remediation и TASK-0113 приняты в main; их release/rollout guards сохраняются.
[Issue113](https://github.com/nmetluk/whois-watcher/issues/113).

## ФАЗА2 — согласованный design и реализация (2026-12-11)

[Gate review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6292222115) принял шесть групп D1–D6
exact docs head `15b7bce1369517922928ef511b578fadd398b3d8` как **accepted-design**, не
accepted implementation. [Proposal](https://github.com/nmetluk/whois-watcher/blob/15b7bce1369517922928ef511b578fadd398b3d8/docs/release-design.md),
[канонический gate](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7608208476),
[отчёт архитектора](../../docs/sessions/2026-12-11_architect-release-design-gate.md).
Разрешена только реализация ниже; production/migration/deploy не разрешены.

Сохранить **claim8610726 / task/0114-unified-release / draft PR114** и phase1
session. Новый claim/ветка/PR не нужны. Обычным merge интегрировать свежий
origin/main, сохранить свои claimed metadata/PR/session, INDEX CLI. На branch
обновить ADR049/design в accepted-design с binding refinements из review,
новый phase2 session. Не мержить docs proposal отдельно как done0114.
Main task metadata до merge PR остаётся исходной; working claim находится в PR.

### Одобренный пакет D1–D6

1. Build-once platform OCI/frontend/schema bundle: source export clean full SHA,
   frozen locks, exact OCI manifest/config/archive digests и frontend bytes,
   non-circular payload/final identity, sealed platform/tool/base evidence.
   Capability fail-closed, без registry/latest/rebuild fallback. Source CI
   и verification именно sealed artifact — отдельные доказательства.
2. Stdlib portable control + fixed private Linux agent: readonly plan/preflight/
   status/recover, persistent lock/journal, named operations, explicit resume
   после unknown outcome. Bootstrap/adoption отдельно, без скрытой установки.
3. Отдельный deliberate manual pg_dump/3600s source-identity/hash/nonempty/TOC
   receipt до target mutation и повторная проверка under lock, conservative
   disk/snapshot checks. List не full restore proof; no zero-RPO guarantee.
4. Persistent maintenance barrier; stop bot + ОБА реальных ARQ cron/consumer
   процесса, identified migration, writers→bot→static→checks→gate open.
   No-deps/no-build/pull-never;047/048/volumes/old assets/API contracts сохранить.
5. Managed-release private PID/start/nonce/source/payload/schema probe,
   repository-owned metadata/DB reads, distinct native ARQ health keys/5s/renewal,
   120s bounded smoke. Это диагностика, не cron-role separation или новые jobs.
   Functions/job names/concurrency/timeouts/retry/receipt не менять. Никакой
   публичной readiness/auth поверхности. Обычный dev/test startup сохраняется.
6. Explicit compatible sealed app/static rollback с expanded schema и048 taint/
   reset-before-re-enable. Unknown/incompatible/initial unmanaged→HOLD/manual
   reviewed adoption/forward decision. Без automatic DB downgrade/restore.

### Binding refinements и разрешённые изменения

- Закрытые typed schemas payload/manifest/plan/backup/verification receipts.
  Verification receipt связан с releaseId/payload/archive/index hashes/platform/
  compiled profile/control source/results. Для будущего apply нужен отдельно
  одобренный merged source; candidate build/verification PR SHA допустим только
  на собственном synthetic target. Source gates и artifact verification разнести
  без CI self-dependency. Не добавлять shipping --skip-ci/--force/test-mode bypass.
- D5 diagnostic settings изолированы от обычного dev/test startup: без новых
  обязательных env для прежних entry. Managed unknown/dev identity не проходит.
  Private Nginx probing — только loopback/unix, без public header/query bypass.
  Проверить внешний ingress и все relevant paths/methods, включая uploads/export.
- SSH/client observation deadline не отменяет молча target mutation и не
  освобождает lock. Known children/migration связаны с run UUID; живой owner/child
  блокирует takeover. Recover проверяет rc/head/postconditions/reset/index tuple
  перед explicit resume.048 taint сохраняется в durable current target state/
  следующих runs; missing/contradictory evidence→HOLD. Backup renewal после
  migration не подменяет исходный pre-migration recovery snapshot.
- Разрешены scripts/release.py/stdlib support+agent, private probe и узкие
  build-info/lifecycle/ARQ diagnostic settings/repository helpers; Dockerfile/
  source export/.dockerignore/artifact packaging/immutable Compose override/
  protected Nginx include; старые wrappers как gated compatibility entries;
  .gitignore/.env.example только для необходимых generated/private artifacts
  и nonsecret diagnostic settings; docs/meaningful tests. Reuse/refactor existing
  static helpers с сохранением asset/atomic-entry contracts, без двух расходящихся
  реализаций. Генерируемые bundle/image/static/receipts не коммитить.
- Runtime probe async/repository-owned, не SQL в handlers. Operational stdlib
  CLI может использовать bounded subprocess argv/shell=False вне hot path.
  Только фиксированные administrative metadata/migration/reset операции из
  reviewed source, никакого SQL/команд из manifest. Схему/models/новые миграции/
  auth/admission/active Limits/SDK/работу scheduler/delivery/зависимости/locks/
  runtime bounds/browser/шрифты/assets/runner policy не менять.
- Если для bounded release-contract tests нужен отдельный CI job, разрешён
  только существующий VDS/fork routing/permissions/timeouts/random-loopback/
  tmpfs policy, без deploy credentials/publish/privileged mode. Прежние gates
  не ослаблять. Новая несовместимость tool/platform/protocol/scope — точный
  Issue question до расширения, не скрытый fallback/skip/override.

### Q114-01 — CI-only Buildx bootstrap (2026-12-11)

[Вопрос/evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7608599587):
PR code510139e, native job149712145200/run48704508202 падает на отсутствующем
`docker buildx version`, до создания build resources. Архитектор разрешает
только job-local CLI plugin bootstrap в Release contract job:

- Exact [upstream Buildx v0.39.1](https://github.com/docker/buildx/releases/tag/v0.39.1),
  asset buildx-v0.39.1.linux-amd64 (68296864 bytes), SHA256
  `903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4`.
  Fixed HTTPS URL/version/checksum в reviewed source, bounded download (80MiB
  cap/120s), verify hash before chmod/execute; mismatch→fail, не latest/fallback.
- Private DOCKER_CONFIG/cli-plugins/docker-buildx только внутри уникального
  job temp directory. Не менять HOME, user/global config, provisioner, systemd,
  daemon/image-store/runner policy и не sudo. Cleanup только своего temp dir,
  including failure/cancellation; без prune/удаления чужих ресурсов.
- До смены DOCKER_CONFIG определить effective existing Docker endpoint/context,
  после — доказать тот же daemon. DOCKER_CONTEXT имеет приоритет над DOCKER_HOST:
  не потерять context при private config и не переключиться на другой default
  socket. На VDS сохранить existing rootless daemon; hosted fork policy прежняя.
  Не копировать auth config/credentials и не логировать full inspect/config.
  Не скрыть уже установленный Compose; если его нет, не ставить новый молча.
- Только existing docker driver/daemon. Ни privileged/docker-container builder,
  ни containerd/engine setting changes, permanent plugin install, Docker Desktop
  startup, registry/publish/deploy credentials. Verify pinned version/endpoint;
  независимые stdlib/runtime работы и другие gates продолжаются без weakening.

Это не подтверждение OCI capability или green native gate. [Docker OCI exporter
contract](https://docs.docker.com/build/exporters/oci-docker/) прямо исключает
обычный docker driver; Buildx plugin сам это ограничение не устраняет. До
тяжёлой сборки проверить actual capabilities/compiled native error; supported
export/import proof не заменять Docker archive/tag-only/skip/xfail. Не нужен
лишний build для повторения известного ограничения. При необходимости другого
builder — точный Q114-02 с primary metadata/pins/isolation/cleanup и operator
impact до изменения scope (например, proposal job-local unprivileged rootless
BuildKit remote, не его запуск). Это направление для проектирования, не approval
нового daemon/driver. Native job остаётся красным до настоящего решения и теста.
[Отчёт архитектора](../../docs/sessions/2026-12-11_architect-q114-01-buildx.md).

### Q114-02 — approved CI-only rootless builder и missing Compose

[Полный proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609034134)
одобрен 2026-12-11 с условиями ниже. Это расширяет Q114-01 только для CI build
phase: Buildx remote→job-private BuildKit. OCI import/runtime по-прежнему в
существующий Docker daemon, его endpoint/config/store неизменны. Не shipping
авто-bootstrap release CLI и не production installation/agent operation.

- Q114-01 Buildx pin сохраняется. [BuildKit v0.35.2](https://github.com/moby/buildkit/releases/tag/v0.35.2):
  buildkit-v0.35.2.linux-amd64.tar.gz,94665900bytes, SHA256
  `4c4f173e211d644cc02b04f6af5701d570888edcc28509e2b2835fa1cff49b67`.
  Download cap128MiB/120s, hash before extraction/execute. Только named regular
  bin/buildkitd,bin/buildctl,bin/buildkit-runc; reject links/devices/duplicate/
  traversal, bounded expanded bytes (512MiB)/members/deadline. Не QEMU/CNI.
- Если существующий Compose отсутствует/непригоден по version/capability probe,
  разрешён только job-local [Compose v5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1),
  docker-compose-linux-x86_64,33692701bytes, SHA256
  `cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359`.
  Cap64MiB/120s/hash-before-execute/private plugin dir. Working existing Compose
  сохранить, не shadow silently. Не трактовать произвольный daemon/transport/
  permission failure как разрешение replacement; exact reason в evidence.
- Существующий root-owned protected RootlessKit3.3.0/hash
  `9a7693963bf3f3e8b77a6077ede843f7b6d77a5cad2d6cf35da116731d440aeb`,
  существующие slirp4netns/newuidmap/newgidmap/subuid/subgid/AppArmor allowance.
  Проверить path/version/hash/ownership+helper capabilities до запуска, evidence
  invariance после. Без новых пакетов/RootlessKit replacement/sudo/host settings.
  Missing/unsupported prerequisites на VDS/hosted fork→fail, не install/reroute.
- Private user/mount/PID/net namespaces, own state/root/socket/runtime directories;
  slirp и disable-host-loopback, copy-up/etc/run. Native snapshotter, explicit
  pinned runc, normal OCI process sandbox, containerd worker disabled. Socket
  Unix-only/parent0700, explicit per-build builder в private DOCKER_CONFIG;
  никакого global builder selection. Worker network.host допустим только внутри
  private RootlessKit net namespace, не host network. Parent HOME/system config
  не переназначать; task-specific path variables, очищенный child environment.
- Без privileged/docker-container/security-opt-unconfined/no-process-sandbox,
  insecure entitlements, Docker.sock/host HOME/auth mounts, registry credentials,
  new public listener, daemon/store/provisioner/AppArmor/sysctl/systemd changes.
  Не объявлять rootless namespace новой общей security boundary self-hosted CI.
- Допустить в child allowlist неизменный **RUNNER_TRACKING_ID**, если выставлен
  runner: это nonsecret orphan-cleanup marker, не GH/SSH credential. Не очищать/
  подменять его; не передавать остальные tokens/SSH agent/auth config. Explicit
  cleanup остаётся обязательным, marker не заменяет lifecycle ownership.
- Бounded build/cache/disk policy и existing2CPU/6GiB/2048tasks наследуются,
  без resource exhaustion tests. Track host PID/start/owned PID namespace,
  SIGTERM→bounded wait→kill только своих подтверждённых потомков. Сначала cleanup
  mapped-UID state внутри own namespace если требуется; затем stop/wait/remove
  только своих socket/state/builder registrations/label-owned resources. Не
  sudo/chown/prune/kill по одному потенциально reused PID. Normal failure и
  controlled cancellation должны подтвердить отсутствие leaked builder/children.
  Hard crash cleanup limitations записать честно, не обещать finally послеSIGKILL.
- Tiny actual positive OCI export→identity validate→existing-daemon load→exact
  config/image ID и actual Compose command, затем native tests. Version metadata/
  containerd field не заменяет proof import. Failure→precise evidence/Issue, не
  Docker archive/tag-only/skip/xfail/insecure sandbox fallback. Test transport,
  checksums, wrong prerequisite, isolation и cleanup guards с valid controls.

Routing/permissions/timeouts/старые gates/deps/production остаются прежними.
Новые host capabilities/privilege/protocol departures — вопрос до расширения.
Native gate ещё не принят: дождаться полного нового code/final CI, затем review.
[Отчёт/primary sources](../../docs/sessions/2026-12-11_architect-q114-02-rootless-ci.md).

### Q114-03 — explicit containerd platform-manifest identity adapter

[Proposal/evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609941396)
одобрен 2026-12-11. D1 уточняется для всех release paths, не только native CI.
Unreleased format1 получает закрытый adapter **docker-containerd-platform-manifest-v1**.
Он заменяет предположение «Docker Id всегда config digest» только в явно
объявленном supported containerd mode; OCI artifact/graph/config proof сохраняется.

1. Одна прямая platform manifest descriptor в OCI index для выбранного sealed
   platform. Без multi-platform/nested-index/automatic classic-store fallback.
   Required final identity runtimeIdentity = {adapter, id}: adapter ровно имя
   выше, id == sealed OCI platform manifest digest. Config digest остаётся
   отдельным required identity. Unknown adapter/store/descriptor→fail closed.
2. Load exact verified OCI bytes в неизменённый existing daemon. Require actual
   ImageInspect.Id == Descriptor.digest == expected runtimeIdentity.id; exact
   OCI mediaType/size/platform, source/payload. Labels не самостоятельное proof.
   Нельзя сравнивать runtime ID с config digest или принимать OR любой из двух.
3. Независимый bounded streaming readback через `docker image save --platform
   <sealed-platform> <verified-runtime-id>`. Не создавать вторую disk archive и
   не применять readback output как импорт/новый release artifact. Hash/size
   исходного OCI artifact неизменны. Проверить raw manifest/config blobs против
   разных sealed digests, все referenced layer blobs/graph/source/payload/platform.
   Compressed blob digests и config rootfs.diff_ids — разные сущности, не
   подменять одни другими. Missing/changed blobs/ref mismatch→fail даже при rc0.
4. Streaming: общий output cap16GiB и sealed transfer deadline; JSON/member/
   graph/expanded-layer limits прежние. Без whole archive/layers in memory,
   unrestricted extraction, symlink/device/duplicate/traversal. Совместимый
   Docker manifest.json — только строго bounded metadata, не источник trust.
   Проверить completeness/EOF/допустимое tar padding, не бросать pipe после первых
   нужных blobs. Bounded concurrent stderr drain, successful child exit обязателен;
   timeout/validation/cancel→stop/wait только своего readback child, не daemon.
5. Compose image — только verified immutable runtimeIdentity.id, pull never/
   no-build/no-deps. Require actual container `.Image` == same runtime ID,
   не requested Config.Image/YAML/label. Tiny create control не выдавать за
   running readiness; в native/full tests реальные running roles/schema/static
   tuple обязателен. Config/graph proof остаётся отдельно проверенным.
6. Concrete image/runtime ID появляется только в final manifest/plan/receipts/
   observations ПОСЛЕ build; payload/build-info/OCI labels/front, влияющие на
   собственный digest, могут содержать adapter NAME, не этот ID. Не возвращать
   circular identity. Verification receipts хранят expected и observed proof,
   не просто копируют input. Failure/readback unknown не создаёт verified receipt/
   STAGED/ACTIVE success. rc0 load отдельно от verified image; resume/recover
   переаттестует known loaded image, не повторяет blindly import.
7. Обновить unreleased design/ADR049/contracts/producers/receipts/profile validators
   вместе, один canonical wire location для runtimeIdentity в final identity.
   Сверить ВСЕ config-ID/.Id/container.Image checkpoints: prepare/verify/plan/
   preflight/import/apply/resume/recover/rollback/private readiness/cleanup.
   Никакого CI-only обхода core guard. Записать actual engine version/API/build
   commit/store и validated adapter evidence, не выводить их из provisioner pin.
   Новый engine/API/mode без proof не получает автоматическое compatibility.
8. Native positive export→load→bounded readback→Compose exact ID, затем все
   controls: changed config/manifest/source/payload/platform/layer, missing blob,
   unknown/mismatched descriptor/store, container image mismatch, malformed graph,
   output cap/deadline/nonzero exit/trailing invalid content/cancellation/cleanup.
   Positive fixtures действительно проходят; wrong guard не маскируется unrelated
   mismatch. Existing source/backup/047/048/all guards сохраняются. Cleanup только
   exact proven-owned resources, не произвольный ID/tag/широкий label prefix.

Это не Docker-archive/tag-only locator/rebuild/retag/registry fallback и не
изменение daemon/store/privilege/runner policy/production. Конкретный adapter
нужен для observed actual mode; full native/functional CI ещё должен доказать
его работоспособность. Draft/claimed до code CI; затем ready/CLI submit→status
commit→final-SHA CI→review. Merge/done только архитектором. [Отчёт/primary sources](../../docs/sessions/2026-12-11_architect-q114-03-runtime-identity.md).

### Q114-04 — approved CI-only timing window; cleanup finding C1

**Timing history:** 40/35 ниже — прежнее разрешение2026-12-11. Текущие total
CI limits позже менялись Q114-10, current window Q114-12 ниже60/55; остальные
Q4 guards/C1 сохраняются.

[Request/evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7614753411)
одобрен 2026-12-11: **только Release contract job hard40min и controller
work_budget default35min** вместо20/15. Два изменения значений:
.github/workflows/ci.yml release-contract.timeout-minutes20→40;
scripts/ci_release.py work_budget default15*60→35*60. Соответствующие docs/
comments обновить, другие jobs/timeouts/runner/resources/pins неизменны.

Actual71895e9/job149836284782: app export завершён, первый app/profile FAILED
после12m54s; затем diagnostic window поглотил tiny test/internal deadline.
Это не success; неизвестный первый defect требуется отдельно диагностировать/
исправить. Fail-fast1e77539 с прежними20/15 не отменять ради новой window и
сохранить -x/полный traceback при последующих запусках. Положительные two sealed
app bundles/rollback/recovery/047/048 controls не заменять mocks/skip/xfail.

35min controller budget включает plugin bootstrap/downloads/builder/test work,
не только pytest. Разность40−35=5min — **номинальный** reserve, setup job до
controller тоже занимает время: не обещать фактический минимум5мин без учёта
setup. В финальном native evidence показать timestamps setup/work/signal/cleanup/
exit и завершение controlled cleanup до hard limit. Не менять signal/restore/
namespace/pidfd/RUNNER_TRACKING_ID/outer guardian и не создавать новую deadline
архитектуру или скрыто увеличивать значения в рамках этого разрешения. Если
фактический reserve недостаточен — precise evidence до дальнейшего расширения.
Hard-crash/finally limitation остаётся честной, не zero-leak guarantee приSIGKILL.

Не увеличивать per-operation build/transfer/backup/migration/smoke/readback/
stdout/stderr/member caps, download120s/byte caps, resource2CPU/6GiB/tasks policy.
Не persist cache/volumes между jobs, не другая routing/fork/permissions/concurrency/
snapshotter/driver/daemon/provisioner/credentials/production. Existing bounded
0.03s timeout/cancellation/cleanup tests сохранить; не YAML mirror вместоbehavior.
Native/full code/final CI должны реально пройти до acceptance.

**Отдельный existing-boundary finding C1 (P2)**:
[pinned review6295570289](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6295570289)
head1e77539, scripts/ci_release_cleanup.py:193. Historical fallback без Docker
events выбирает network по timestamp/name pattern/Compose version и cardinality1,
не имея exact known own UUID/resource record. Pure autospec-mock case с unknown
ww-release-ffff… network и одними стандартными Compose labels вызывает removal
helper. Reviewer реальных Docker действий/удалений не выполнял.

Это не ownership proof. Убрать automatic heuristic discovery/removal; без exact
persisted own identity evidence оставить/report UNKNOWN, не угадывать владельца.
Current exact-owned cleanup сохранить. Перед следующим таким automatic repair
требуется исправление и meaningful negative unknown/foreign/time-name-matching
cases без rm + positive exact known-own record, sensitive guard regression.
Не расширять one-off cleanup permission, не global scan/prune/force/прочие ресурсы.
Это обязательный существующий Q1–Q3 cleanup-only-own guard, а не новое разрешение
Q4 на удаление старых сетей. Остальные phase2 defect fixes продолжаются отдельно.
[Отчёт](../../docs/sessions/2026-12-11_architect-q114-04-ci-window.md).

### Q114-05 — approved CI-only Nginx ingress topology

[Proposal/evidence](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7616561883)
одобрен 2026-12-11. Только freshly allocated synthetic artifact-rehearsal/CI
sandbox; production Target/host Nginx topology/normal app Compose не менять.

1. Сохранить owned internal:true для PG/Redis/bot/worker/scheduler/helpers.
   Добавить ровно одну обычную project-local bridge ingress, подключён ТОЛЬКО
   Nginx, который остаётся также на owned. Две сети на allocation, никаких
   implicit default/дополнительных/host/macvlan/shared persistent networks.
   Только существующие два Nginx host bindings127.0.0.1/random ports; без fixed
   host ports/0.0.0.0/IPv6-wildcard/extra published listeners. Backend/data ports
   не публикуются, lookup/Telegram offline settings/doubles прежние.
2. Обычная bridge даёт Nginx normal egress capability; это явная CI-only граница,
   не обещание полной сетевой изоляции. Fixed reviewed Nginx config только
   internal bot:8080/static, без arbitrary proxy/resolver/URL input/host routing.
   Никаких внешних probes, host networking, privilege/capability/sysctl/firewall/
   daemon/store/provisioner/credentials/runner-policy изменений. Existing
   fixture image selection не менять; early/full stage используют один фактически
   resolved Nginx image ID в job, не заново floating tag между stages.
3. Persist allocation intent before create, exact confirmed network ID/name/kind/
   driver/internal/own UUID evidence до запуска attached containers. Closed
   unreleased record/readers/guardian/cleanup согласованно обновить. Active
   allocation требует ровно known owned+ingress IDs; missing/legacy/unknown
   record не превращать в success/догадку. Lost creation ack/record failure→не
   start/attach дальше, UNKNOWN/retain/report без широкого scan/adoption.
4. Cleanup только по exact persisted full IDs и matching allocation UUID/project/
   name/kind/bridge/internal flags; before rm сеть пуста после удаления ТОЛЬКО
   own recorded containers. Foreign/unknown members→retain/report, не disconnect/
   evict/force. Swapped ID/role, reused name с другим ID, wrong project/type,
   missing evidence→no rm. Known recorded ID уже отсутствует — idempotent absence,
   не искать замену по имени/prefix/time/cardinality. Никакого remove-orphans/prune.
   C1 historical fallback остаётся disabled. Network IDs actual paired target
   стабильны через cutover/recover/rollback, data service IDs/volumes сохранены.
5. Маленький реальный Nginx capability stage ДО двух heavy app builds: same
   synthetic dual-network mechanism, fresh exact allocation, actual Running+
   observed bindings обоих портов, host-loopback bounded HTTP static/private404
   positives. Requested HostConfig/один Running не proof. Проверить реальные
   NetworkSettings/network inspect: ingress members ровно captured Nginx ID,
   backend/data/helpers internal-only, no extra actual host bindings. Null/
   wildcard/missing/wrong-binding/network-membership controls fail closed.
   Early config может быть fixed static-only capability fixture; это topology
   proof, не полноценный app/auth/gate/schema/role verification receipt.
6. Early allocation убрать с exact-ID ownership/empty-member proof до heavy
   builds. Затем unchanged full paired/schema/recovery/047/048/rollback/native
   matrix с настоящим profile Nginx/public-private/gate/401/static contracts.
   Никакого skip/xfail/mock вместо native. Existing smoke HTTP/request/byte/
   operation deadlines,40min hard/35min work,2CPU/6GiB/tasks/pins/guards прежние.
   Если маленький positive stage не проходит — precise evidence до heavy work,
   не менять additional network/port/daemon policy молча.
7. Unit controls с valid positives: exact two-network record; missing/foreign/
   swapped IDs/names/kinds/flags/members/partial allocation/cancel→no unsafe rm;
   positive cleanup только своих capturedIDs. Existing current-own и historical
   negative tests сохранить. Отчёт фиксирует topology/remaining egress capability,
   actual bindings/cleanup/early vs full proof и limitations, без production claim.

Actual e48 job показал Running=true и null Ports, но причинность internal-only
на конкретном runner отдельно не доказана. Official Compose docs и upstream
Moby report — supporting evidence, не универсальная гарантия/успешная native
репетиция. [Отчёт/primary sources](../../docs/sessions/2026-12-11_architect-q114-05-nginx-ingress.md).

**C1 specific historical cleanup fix** адресован в PR commit7434660 и currente48:
unsafe discovery/candidate/removal удалены; root повторил pure mock и4 targeted
unit controls (negative unknown/foreign history, positive current record) — PASS.
[Re-review reply](https://github.com/nmetluk/whois-watcher/pull/114#discussion_r4886100968),
C1 thread resolved. Это не merge кода в main/acceptance всей TASK-0114; Q5 exact
network-ID contract/new tests и полный code/final CI/review ещё обязательны.

### Q114-06 — approved D5 private IPC/singleflight and exact accounting

[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7620508696),
[published proposal](https://github.com/nmetluk/whois-watcher/blob/4f8db9432d4c2a23c29924d0f689cb0b546bed54/docs/sessions/2026-12-11_task-0114-private-probe-refinement.md)
approved 2026-12-11 с точными bindings ниже. Это private managed-release
inspection во всех relevant callers, не resource/timeout expansion или
подтверждение CPU/OOM причины. Async positive predicates/DB ownership/schema/
PID/start/nonce/native-key/liveTTL/bot-health проверки сохраняются целиком.

1. Same `python -m src.release_probe` inspect/schema/invalidate-freshness/dump
   CLI. Разрешена stdlib-light entry +relocation async implementation в
   src/services/release_probe.py и mechanical callers/tests update. Cheap path
   только при явно полном managed env. Missing explicit env сохраняет Settings/
   dotenv semantics; dev не получает новых required settings. Schema/reset/dump
   делегируют прежний async path, без readiness marker/flock dependency и смены
   transaction/cancellation/output semantics. Не менять общий get_session.
2. Closed transient negative IPC: exit1, ровно ready:false и stage из
   starting|busy|managed_probe. starting — только подтверждённое отсутствие marker;
   busy — valid owned fd-lock conflict. Первые два не импортируют/не запускают
   HTTP/Redis/ORM/bot/full runtime и не готовы. managed_probe означает failed
   FULL observation, не cheap stage. Positive wire unchanged, exit0 обязателен.
   Unknown/malformed/extra fields/positive-vs-exit mismatch→fatal.
3. **Обязательная fatal classification:** identity/schema/process/nonce/key/config
   contradictions, unsafe lock metadata и unknown/programming/protocol errors
   НЕ прятать под retryable transient. Допускается narrow inspect-entry adapter:
   те же closed negative fields с stage managed_probe, **exit2=fatal**. Exit1
   managed_probe повторим только для явно known transient dependency failure.
   Не использовать прежний catch-all async.main для потери причины/безусловного
   retry. Positive predicates и schema/reset/dump behavior не менять; узкое
   exception→private exit classification разрешено, raw exception/SQL/env не IPC.
4. Один nonblocking exclusive fd flock на private per-container tmpfs lock,
   acquired ДО heavy runtime import и held через всю full inspect. Local Linux
   only, O_NOFOLLOW/no truncation, regular/nlink1/currentUID/mode0600; private
   parent/entry inode стабильны. После acquire и до positive output проверить
   pathname↔fd device/inode/metadata; replaced/foreign/symlink/hardlink/public→
   fatal, не chmod/unlink/adopt. FD non-inheritable/no leaked dup; close on
   success/failure/cancel. Не PID/mtime lock stealing/kill holder. Это advisory
   inspection serialization, не release-run lock/047 fencing/новая security boundary.
   Никакого healthy-result cache; busy/missing marker не positive fallback.
5. Exact controller accounting per `_readiness` call: общий original deadline
   t0+min(existing caller budget,120s), smaller10/30s callers не увеличивать.
   После complete FIRST frame всех required roles начинается ОДИН общий renewal
   window: min(original_deadline, renewal_start+20s), не20s на роль/attempt.
   Existing >6s TTL wait входит в эти20s. Sleep/exec/parse/poll находятся внутри
   оставшегося absolute budget; existing10s exec cap clamp remaining. Late result
   после deadline не принимается. Existing HTTP16-slot/byte/smoke budgets прежние.
6. Максимум3 controller-initiated FULL executions НА РОЛЬ за весь call, startup+
   renewal вместе: successes/failures/timeouts/неопределённый transport outcome
   charged, без сброса counters между frames/roles. Budget reserve ДО dispatch
   потенциально full command. Только strict certified exit1 starting/busy,
   guaranteed no full execution, не full slot; это не refund уже failed/full
   попытки. При3 и недостающем proof больше НЕ вызывать normal inspect даже
   «для cheap poll»; третья valid success может завершить call, четвёртой нет.
   Nested helper retries не умножают executions. Cheap polls paced1s только
   в тех же absolute budgets; no unbounded spin/new timers.
7. Начальные snapshots можно хранить внутри call как baseline для comparison,
   не как новую/renewed readiness или cross-call/cache proof. Не переисполнять
   бесконечно уже sampled роль из-за starting другой, тратя её budget. Renewed
   success — новые uncached full observations с SAME role/container/runtime/
   PID/start/nonce/key и positive live renewed TTL. Confirmed immutable change
   fatal, не начинает новую startup window. starting/busy сами ничего не доказывают.
8. Counter относится к вызовам controller, не lifetime всех Docker healthchecks.
   Existing periodic healthchecks не получают новый cadence/retry policy и не
   используются как бесплатные positive observations/counter refund. Shared
   per-container flock сериализует их и controller; не заявлять общий cap3 для
   всех background checks. CLI timeout не доказывает смерть remote exec/освобождение
   flock: неизвестный in-flight probe charged, no lock stealing/role kill/cache.
   Все managed runtime inspect entry, включая Docker health и synthetic failure
   diagnostics, соблюдают тот же flock. Нельзя после failure прямым python -c/
   import core запустить extra unbudgeted full check; bounded logs/marker/container
   diagnostics без dependency inspection допустимы. Direct core вызовы в isolated
   unit tests допустимы, не runtime bypass. Не выдавать automatic diagnostic за
   «новый call» для сброса attempts/deadline.

9. Tests: starting/busy no forbidden imports/dependency work; actual two-process
   singleflight/release/cancel/unsafe inode/type/metadata controls; known transient
   vs fatal classification; per-role3 TOTAL across frames incl successes/timeouts,
   no fourth delegate despite cheap poll loop; shared20renew budget включаяTTLwait,
   smaller caller budgets/late output; nonce/schema/key/runtime change fatal;
   valid positive/schema/dump/reset/cancellation/Settings/caller autospec unchanged.
   Mutations должны падать именно на целевом guard, не unrelated fixture error.

После published source/components — новые реальные source snapshots A(code) и
B(docs/evidence) в той же branch, обе содержат revised probe. Same HEAD^/HEAD
candidate two-bundle rehearsal, не mount новой product code встарый image.
Это unreleased synthetic candidates, не approved production rollback releases.
Full native OCI/Compose/Nginx/schema/047/048/recovery/rollback/code/final CI и review
остаются. Никаких ресурсов/tools/health-key TTL/interval/cron/queue/auth/rate/schema/
publicAPI/runner/daemon/production изменений. [Отчёт](../../docs/sessions/2026-12-11_architect-q114-06-private-probe.md).

### Q114-07 — approved localized lazy chart import (2026-12-11)

[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7624104642),
[published proposal](https://github.com/nmetluk/whois-watcher/blob/db6a20c8084257a73374e6e5f692def523cac9ae/docs/sessions/2026-12-11_task-0114-cold-chart-import-question.md).
Одобрено узкое расширение product touch list на src/services/charts.py и
релевантные chart/ARQ/native controls. Actual d362f3e/native150035762607 остаётся
failed readiness_timeout; источник eager import подтверждён, его sole causality
или успех lazy variant пока НЕ доказаны.

1. Перенести Matplotlib/Agg/pyplot/DateFormatter imports/initialization внутрь
   существующей `_render` closure, выполняемой одним прежним asyncio.to_thread.
   Agg до pyplot/создания figure; normal render и existing fallback в ТОМ ЖЕ
   worker thread, без fallback/import/PNG work на async event loop. Никакого
   нового executor/pool/параллелизма/background warmup/healthy cache.
2. Сохранить публичные render_daily_charts signature/async return bytes, keys/
   padding/dates/days/2x2 layout/text/fonts/DPI/PNG, normal/fallback/no-op/error
   и daily_graph_report send/caption semantics. Не менять chart SQL/collector,
   cron/function/job names/registration/60s job timeout/retries/delivery/admin
   eligibility. Допустимы только механические import/test/caller adjustments;
   general chart redesign/другие cold imports/legacy Any-SQL cleanup вне scope.
   Narrow cleanup только собственных уже созданных figures при перестановке
   try/finally допустим; не plt.close(all)/смена global rendering policy.
3. No new cache env/MPLCONFIGDIR/font assets/prebuilt cache/dependencies/locks/
   settings/schema/resources/runner/daemon/readiness/health interval изменения.
   Permission warning/temporary cache на первом настоящем render может остаться;
   нельзя считать это cache fix. Matplotlib не объявлять thread-safe: сохраняется
   прежняя модель calls, не добавлять parallel render или новый shared pyplot use.
   Cancellation to_thread не доказывает остановку thread; не добавлять shield/
   swallow CancelledError/late send/retry для прохождения gate.
4. Meaningful fresh-process controls через НАСТОЯЩИЕ WorkerSettings/functions/
   cron и no-channel/no-bot paths: никакого Matplotlib import до eligible render,
   не вырезать daily_graph_report из регистрации и не заменять charts stub.
   Смена старого eager import должна давать targeted red, unrelated settings/
   fixture mismatch не доказательство. Отдельно fresh first-use import + Agg и
   normal/fallback выполняются в worker thread; API/все4series/empty/partial/
   padding/days/error/fallback/cancel/task send/no-op проверяются с spec/autospec.
   Реальный PNG декодируется; обычный success не подменять placeholder fallback.
5. **Первый eligible synthetic daily_graph_report** через реальный существующий
   ARQ callable/worker под ПРЕЖНИМ60s job timeout,0.25CPU/384MiB и прочими caps.
   Включить cold import/backend/font initialization/collection/render/controlled
   send в этот actual job budget. Fresh process без Matplotlib preload/warmup;
   не использовать cache, подготовленный другим тестом, как cold proof. Сохранять
   тот же profile/env/filesystem policy, не production data/Telegram network.
   Допускается только bounded own synthetic existing-job execution с controlled
   Bot transport и synthetic admin eligibility; это не новый shipping job/cron.
   Проверять actual non-placeholder PNG + ожидаемую controlled send_photo, а не
   только ARQ success/return None: daily_graph_report ловит Exception и может
   вернуть None без отправки. Отдельные no-op/fallback/error cases сохраняются.
   Зафиксировать measured wall time/outcome/caps; не расширять job timeout/CPU/
   memory/cache env при failure, сначала точный вопрос с evidence.
6. После source/components — genuine revised-source A/B bundle pair и полный
   native OCI/Compose/Nginx/schema/047/048/recovery/rollback/code/final CI/review.
   Обе версии содержат revised probe И lazy charts, без product source mount в
   старый image/opt-out/mocks charts ради readiness. Existing synthetic transport
   doubles допустимы только на boundary, не замена renderer/ARQ/lifecycle.
   Startup green/локальный PNG/import-only не закрывают полный release gate.

Все Q1–Q6/40-35min/per-operation bounds/120s+20s+3full/health predicates и прежние
protected guards сохраняются. Same claim/branch/draft PR114; не новый claim/PR,
не submit до полного code CI, не accepted implementation/merge/done/deploy или
следующая задача. Рутинные механические fixes внутри этих границ не требуют
повторного scope gate. [Архитекторский отчёт](../../docs/sessions/2026-12-11_architect-q114-07-lazy-charts.md).

### Q114-08 — approved fresh-owned runtime CPU allocation (2026-12-11)

[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7627650601),
[published proposal](https://github.com/nmetluk/whois-watcher/blob/04fc2ca3c8cd2844e934e63b05b3bdb75c3fac0f/docs/sessions/2026-12-11_task-0114-runtime-probe-cpu-question.md).
Одобрено только указанное распределение CPU в fresh OwnedSandbox CI/artifact
rehearsal, с явной поправкой к aggregate claim ниже. Это compatibility hypothesis,
не подтверждённое исправление readiness и не production/runner provisioning.

1. Только freshly allocated long-lived bot/worker/scheduler: cpus0.40,
   actual NanoCpus400000000 EACH вместо250000000. Memory402653184/Pids128 и
   остальные runtime settings/caps прежние. No docker update/adoption/изменения
   существующего external Target/operator Compose/shipping resource policy.
   Diff ограничен own generated configuration/необходимым closed owned-only
   helper selection, relevant tests/docs; не public resource override/test flag
   в manifest/profile/agent и не новый доверенный bypass по label/env/name.
2. ВСЕ отдельно создаваемые one-off/helper containers остаются0.25 CPU,
   включая cold-chart, backup/dump, migration/reset/baseline helpers. Нельзя
   молча унаследовать0.40 из services bot/worker при compose run. Explicit closed
   override привязан к уже подтверждённой own allocation; unknown context fail
   closed. Shared compose helper refactor допустим только механически, regular
   shipping Target output/validation semantics неизменны. Config/argv controls
   +actual inspect подтверждают250000000/прежние memory/Pids и ALL helper paths.
3. docker exec inspectors/continuity/metadata — процессы внутри EXISTING role/
   data container, разделяют его quota; отдельного гарантированного0.25 budget
   для каждого такого процесса нет. Не создавать им новые cgroups/containers/
   pools или free probe budget. Role probe/health imports/CPU charged в ту же0.40
   quota, Q6 counts/lock/deadlines не меняются.
4. **Resource accounting clarification:** configured steady container sum =
   3x0.40+PG0.50+Redis0.10+Nginx0.10=1.90 CPU. Это НЕ общий peak2CPU proof:
   существующий concurrent backup one-off0.25 даёт configured2.15. Такое уже
   существующее bounded single-helper overlap учитывается в этом exact allocation
   approval; новые helper counts/параллелизм/общий resource budget не разрешены.
   Runner-unit CPUQuota200%/MemoryMax6G/TasksMax2048/controller limits не менять;
   source этой unit не доказывает покрытие Docker daemon/container cgroups.
   Не заявлять, что все контейнеры вложены в её2CPU hard ceiling, без evidence.
   Это container limits/unchanged runner configuration, не host-wide CPU SLA.
   На native записать phase/actual caps/helper overlap, не выводить peak из
   одной steady-state суммы. No runner/daemon/systemd/cgroup policy changes.
5. Q7 cold first existing chart повторить при явном0.25/384MiB/Pids128/60s,
   no prewarm/cache env, actual registered callable/collector/render/decoded
   normal PNG/controlled send; его helper удаляется до normal roles. Current
   cf23709 actual29.590s/1completed/0failed/1photo/1428x918/57038bytes — positive
   component evidence, не whole PR/Q6/release acceptance.
6. Source-level positive/negative controls: ТОЛЬКО3 runtime roles0.40; ALL
   separately-created helpers0.25 including inheritance paths; data/proxy caps
   unchanged, external Target/operator config unaffected, no registry/ownership
   guard removal. Meaningful mutation reverting runtime values/inheriting0.40
   helper должна падать на соответствующем guard. Actual Docker inspect runtime/
   helper caps при full native; no mock metadata как replacement.
7. Genuine revised A/B snapshots/compiled fresh-owned profile, source export/
   artifact identity/real OCI load+readback/actual containers, full native
   schema/Nginx/047/048/recovery/rollback/code/final CI/review остаются.120s first
   frame,10s exec clamp/smaller callers, один20s renewal incl TTLwait,3FULL total
   perrole, exact identity/fatal/lock/health TTL/cadence неизменны. Late markers
   после failure не positive fallback. Никаких timeout/retry/cache/import/probe
   redesign/dependency/job/cron/auth/rate/schema/resource expansion сверх этого.

Same claim/branch/draft PR114. Обычный merge main; routine mechanics внутри bounds
не требуют нового gate. Если allocation не даёт нужного proof, точное evidence
до следующего departure, не ещё CPU/timeout. Не submit до полного code CI;
ready/CLI submit→status→final-SHA CI→architect review, не self-merge/done/deploy/
production/следующая задача. Historical UNKNOWN complete-cleanup db6a docs-run
не стирать и не подменять нормальным cleanup другого run. [Отчёт](../../docs/sessions/2026-12-11_architect-q114-08-owned-runtime-cpu.md).

### Q114-09 — approved private resident inspection (2026-12-11)

[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7629885536),
[published proposal](https://github.com/nmetluk/whois-watcher/blob/07fde4607d399abc80a5b4cf25f83e76fcb64740/docs/sessions/2026-12-11_task-0114-resident-inspector-question.md).
Одобрено явное изменение Q6 lock-location/lifecycle: FULL observation выполняет
существующий managed role process через private Unix IPC. Это не healthy cache/
принятие реализации/доказанный fix; current c169f15/native150160878581 failed.

1. Same `python -m src.release_probe`, external stdout body/exit0/1/2/Native argv
   неизменны. Explicit complete managed env → stdlib-only client даже для FULL,
   без HTTP/Redis/ORM/bot imports. Legacy Settings/dotenv resolution при неполном
   explicit env сохраняется как configuration-only path, без собственного .env
   parser/смены DSN; FULL всё равно через IPC. Не fallback к cold standalone FULL
   при missing/bad socket. Schema/invalidate-freshness/dump остаются standalone,
   не IPC methods, с прежними output/transaction/cancel/dispose semantics.
2. Только существующие managed bot/worker/scheduler processes. Private fixed
   inspect.sock в validated WW_RELEASE_DIR (existing per-role private tmpfs),
   owned parent/socket0600/no symlink/hardlink/foreign/adopt/unlink-on-bind.
   Linux pathname-length bound до bind, no abstract/network/alternate path.
   Captured parent/path socket inode отдельно от socket-FD inode. Client проверяет
   SO_PEERCRED UID+server PID и его /proc start против marker PID/start/nonce,
   bindings до connect и до positive output. Server проверяет same-UID kernel peer
   и exact instance tuple, не credentials из JSON. Это private diagnostic boundary,
   не новая same-UID/runner security boundary/public readiness surface.
3. **Closed wire v1**, one request/connection,4-byte network-order length prefix,
   JSON payload1..4096bytes EACH direction; capped read/buffering/depth/types/
   keys/duplicate keys/EOF/trailing bytes. Fixed method inspect; identity tuple
   role/PID/start/nonce/source/payload/release. **Binding refinements к proposal:**
   fresh32hex requestId per call, echo в reply envelope; absolute positive int
   deadline_ns on SAME Linux time.monotonic_ns clock (not UTC), plus proposed
   remaining budget_ms1..10000. Bool-as-int/unknown fields/version/method/status
   rejected. Closed reply contains version/requestId/status0|1|2/body, original
   strict ProbeSnapshot/ProbeNegative body; CLI unwraps without external changes.
   No method/command/URL/SQL/schema/reset/dump dispatch, no replay/reconnect retry
   or result/request cache. RequestId is binding, not exactly-once/security proof.
4. Один absolute client deadline <=10s включает context/lock/connect/framing/
   read/parse/EOF/output check. Client sends one frame then write-half-close;
   server requires request EOF before FULL, writes one reply and closes; client
   requires reply EOF. Server accept/read bound <=10s, then work/send deadline =
   min(accept_time+10s,client deadline_ns), clipped remaining budget, never
   now+fresh10s/phase reset. Expired/future-out-of-bound/malformed request fails
   before FULL, no cheap busy refund. Recheck deadline before positive send AND
   CLI emit; deadline/cancel/disconnect cannot yield late positive. Native original
   120/smaller callers/10s clamp/one20s renewal incl TTLwait/3FULL unchanged; its
   earlier outer cutoff still authoritative and unknown attempt charged.
5. Same `.probe.lock` fd/flock metadata/parent/inode/noninherit guards. Client
   cheap precheck may acquire/validate then RELEASE before IPC. Server independently
   acquires SAME nonblocking exclusive fd before FULL, owns through actual full
   work/strict result check/send/resource cleanup. No FULL in handoff gap. starting
   only certified missing marker; busy only valid fd conflict with NO new FULL.
   No free capacity/queue/transport busy or refund of an already started attempt.
   No SCM_RIGHTS/dup FD handoff, PID killing/lock stealing or second lock.
6. **Actual completion, not cancelled-await completion:** client timeout/death/
   disconnect and server cancellation do not release FD while owned observation/
   SQL/session/Redis/HTTP cleanup OR already-running to_thread work remains live.
   Retain strong typed task/future/FD ownership until actual completion. Narrow
   probe-local cancellation/join orchestration of existing to_thread operations
   allowed, no new pool/framework or changes to shared get_session/Manifest parser.
   At deadline: no new work/late positive, cancel/clean owned work; if cleanup is
   still live/uncertain, handle retains lock/UNKNOWN and forbids next FULL. Never
   force-unlock/dispose role engine/detach work as success. Existing shutdown/
   controller deadlines remain; cannot report clean shutdown on incomplete join.
7. At most2 admitted live handler slots/backlog2/one FULL. Backlog and an async
   semaphore AFTER Task creation are NOT sufficient: synchronous connection
   admission before scheduling owned handler work, close overflow immediately,
   no pending waiter tasks/unbounded writer drains/FULL queue. Slots cover frame/
   EOF/peer parsing, work and cleanup. Excess/malformed/expired IPC cannot create
   FULL or obtain certified starting/busy; closed protocol failure maps fatal2
   managed_probe (or no response/transport failure, charged by controller), no
   new retry outcome. Existing health requests share same fd, not free evidence.
8. Each accepted FULL performs existing fresh strict Manifest/Marker/process
   reads, repository/get_session/schema-head/profile verification, RedisPING/
   PTTL/key predicates and bot loopback HTTP. Same Settings/.env/DSN/SQL/fingerprint/
   JSON/commit+rollback semantics; no cached healthy/heartbeat/manifest/schema
   result/proactive validation/prewarm. Reuse role's existing AsyncEngine with NEW
   session per observation; no per-probe dispose_engine/clearing sessionmaker/
   replacing global engine. Probe-owned existing ephemeral Redis/HTTP resources
   close as before; no extra persistent pools/disconnecting borrowed role clients.
   Owner closes shared engine only after resident handle's work is settled.
9. Typed lifecycle handle captured in exact aiohttp/ARQ DI owners (typed app keys,
   original SDK/settings/role ownership), never global Bot/Dispatcher. Start valid
   listener before publishing marker; before marker publication no FULL accepted.
   Partial startup/cancellation rolls back ONLY newly owned listener/marker/work.
   Shutdown remove own marker→stop accepts→cancel/join active work→unlink only
   captured matching socket inode→owner resource disposal. Retain/report UNKNOWN
   on uncertainty; no replacement/stale socket/marker deletion or guessed adoption.
   Restart/new nonce/PID/source invalidates old requests/connections/snapshots.
   No listener/new required config for unmanaged/dev; admin-channel eligibility
   does not control this lifecycle. Same bot AND both actual ARQ entry paths.
10. Exact touch list: src/release_probe.py, private service/lock/IPC/stdlib codecs,
    services/release_probe.py and release_diagnostics, src/bot/webhook.py and
    src/tasks/arq_config.py exact managed lifecycle callers, fixtures/tests/docs.
    Mechanical caller signature/typed handle adjustments allowed, grep/autospec
    all paths. Regular unmanaged outcomes preserved. No public API/config/manifest
    flag/endpoint, repository exports/SQL/schema/get_session implementation/worker
    topology/jobs/cron/auth/rate/dependencies/cache-env/CPU/deadline expansion.
    Python3.11 APIs only, explicit owned Unix socket cleanup, not3.13 cleanup_socket.

Before heavy native: real Linux local socket + actual shipping listener/CLI,
strict framing/peer/instance/requestId/deadline/path swaps, two-process fd locking,
client death/disconnect, delayed async AND to_thread cleanup, admission slot bound/
no queued FULL, no late positive; independent meaningful guard mutations. Fresh
SQL/Redis changes visible on every observation, real PG new-session fingerprint/
head parity, shared engine/business session remains usable and owner shutdown
order. Actual producer Marker/body→shared codecs→real CLI/HTTP wire chain rather
than loose mocks; same scalar/type/old private stdout outcomes. Fresh-process
first signed auth/strict warnings/API/add/settings and all existing2517/417 guards.

Then BOTH genuine revised-source A/B implement resident protocol and real managed
lifecycle, no test-only listener/snapshot/replacement product source mount. Full
native OCI/load/readback/Compose/Nginx/schema/047/048/recovery/rollback/actualcaps,
Q7 cold existing chart0.25/384MiB/Pids128/60s and expected actual PNG/photo, runtime
0.40/helper0.25/Q8 phase accounting, code/final CI/review required. Component IPC
or borrowed-pool success is not paired release/old production rollback proof.
No further unchanged heavy run before source/components; routine in-scope mechanics
need no new gate. Same claim/branch/draft PR114, codeCI→ready/CLI submit→status→
final-SHA CI→architect review; not self-merge/done/deploy/production/next task.
Historical db6a UNKNOWN remains separate. [Отчёт/primary sources](../../docs/sessions/2026-12-11_architect-q114-09-resident-inspection.md).

### Q114-10 — approved CI-only hard50/work45 window (2026-12-12)

**Timing history:** 50/45 ниже — предыдущее разрешение. Current total window
заменено Q114-12 на60/55; остальные Q10 guards остаются.

[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7635366693),
[published proposal](https://github.com/nmetluk/whois-watcher/blob/2f6d08c3451665b90062b0670dfc81b3be0a7c77/docs/sessions/2026-12-12_task-0114-native-window-question.md).
Одобрены ТОЛЬКО два total CI timing значения в existing Release contract job:

- .github/workflows/ci.yml release-contract timeout-minutes40→50;
- scripts/ci_release.py work_budget default35*60→45*60.

Это supersedes Q114-04 и последующие historical40/35 mentions ТОЛЬКО для этих
двух operational values. Corresponding comments/docs и механические references
обновить; другие workflow jobs/defaults/route/permissions/resources неизменны.
Архитектор не реализует source change: исполнитель в той же task/branch/PR114.

Actual277806e/native150284344892:1failed/4passed2021.98s, НЕ controller timeout.
Worker+scheduler bootstrap вернули renewed readiness85.927s, bot initial readiness
72.662s (renewed[]); seed/backup/schema/reset/static lost-ack/recover достигнуты.
Public rollback smoke failed public_auth→rollback_failed при401JSON без no-store.
Код ac8ac863 исправляет freshly-owned Nginx projection SAME documented map+always,
product auth/strict Smoke неизменны. Это обычный in-scope fixture fix, не новое
разрешение на auth/CORS/cache policy/host Nginx/Target и не уже verified native fix.

Planning evidence: work20:34:48.774004UTC→failure21:08:46.632627 =2037.858623s,
remaining35min62.141377s. Первый rollback ещё не verified; второй mandatory
lost-schema-ack cutover/recovery/048 reset/roles/full smoke/047 consume не начинался.
Observed85.927+72.662s — comparison, не lower bound/SLA будущих cycles. Увеличение
общего окна не исправляет HTTP defect и не гарантирует, что весь matrix уложится.

Bindings остаются:

1. Work45 включает прежние bootstrap/download/build/test sections, не только
   pytest. No new timeout architecture/timer/framework, unchanged signal/restore/
   namespace/pidfd/RUNNER_TRACKING_ID/guardian/owned cleanup и bounded0.03s behavior
   tests. Не YAML/default mirror вместо actual cancellation/cleanup verification.
2. 50−45=5min NOMINAL reserve, job setup/controller startup съедают часть. Native
   evidence: setup/work/signal-or-no-signal/cleanup/exit/job completion timestamps,
   actual controlled cleanup до hard limit. No minimum5min/zero-leak/SIGKILL proof.
   Unknown outcome остаётся UNKNOWN; historical db6a не подменять другим run.
3. Full existing matrix после fixture fix выполнить: обе genuine revised A/B,
   actual image/source/OCI/readback/Compose/Nginx/private IPC/freshness/budgets,
   BOTH lost-ack/rollback/recovery paths/047/048 and all final smoke/continuity.
   Не skip/xfail/drop/mock scenarios/smoke predicates, не parallelism/cache/prewarm/
   artifact trust/registry fallback ради window. Full trace/-x сохраняются.
4. НЕ увеличивать per-operation build/transfer/backup/migration/recover/smoke/
   readback/helper/download120s/HTTP16-slot/byte caps,120s startup/10s exec/smaller
   callers/одно20s renewal incl TTLwait/3FULL total/health TTL/cadence/cold-chart60s.
   CPU0.40 runtime/0.25 separate helpers/Q8 accounting/memory/Pids прежние. Другие
   CI jobs/runner2CPU6G2048/fork routing/permissions/pins/daemon/provisioner/credentials/
   production unchanged. No hidden environment override or later larger default.
5. Source/components до heavy run; routine fixture/comment/reference fixes в этих
   границах без нового gate. Если последующая material failure/cleanup/window
   несовместимость — precise evidence до дальнейшего departure, не ещё timeout.
   Same claim/branch/draft PR114, codeCI→ready/CLI submit→status→final-SHA CI→review.
   Не accepted implementation/merge/done/deploy/production/следующая задача.

[Архитекторский отчёт](../../docs/sessions/2026-12-12_architect-q114-10-ci-window.md).

### Q114-11 — approved localized intent consumer import (2026-12-12)

[Question](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637286893),
[published proposal](https://github.com/nmetluk/whois-watcher/blob/253d75f56a0a49942ab7f0d8945950205db1f2c8/docs/sessions/2026-12-12_task-0114-continuity-import-question.md).
Одобрен ONE localized product touch сверх Q9: в src/tasks/whois_intents.py убрать
module-scope `from src.tasks.check_domain import check_domain` и импортировать
ТУ ЖЕ функцию внутри check_domain_intent ПОСЛЕ существующего receipt-is-None
return, непосредственно перед прежним `await check_domain(ctx, receipt.domain,
receipt=receipt)`. Это не general cold-import cleanup/protocol/resource change.

1. Existing UUID/epoch validation, real get_session/claim_processing/commit boundary,
   exact ctx/domain/Receipt object, awaited check_domain и последующий parent_busy
   остаются прежними. None receipt не lookup; valid receipt вызывает original
   function. Никаких новых catch/skip/fallback/rollback/retry/return-on-import-error;
   exception/cancellation propagate, parent_busy только после normal return.
   No schema/receipt/CAS/lease/publisher/reconcile/queue/job/cron/delivery changes.
2. WorkerSettings по-прежнему независимо импортирует/регистрирует check_domain
   и check_domain_intent. Не lazy registry/stub/новый entrypoint/prewarm/cache или
   диагностический RPC. No repository/session/export/Any cleanup/другие imports/
   settings/dependencies/auth/rate/product API changes. Только нужные mechanical
   caller/patch-target adjustments и meaningful tests/docs в той же task/branch.
3. Fresh-process import guard: actual consumer import + invalid/no-SQL path и
   valid-nonnegative stale receipt→None path без unused lookup graph. Никакого
   предварительного consumer/check_domain/WorkerSettings import в этом process,
   иначе sentinel не доказывает deferred import. Targeted restoration ONLY eager
   import должна дать red именно на запрещённом check_domain/lookup import, не
   unrelated Settings/SQL/fixture failure; исходник восстановить перед publish.
4. Positive controls с реальным typed Receipt и spec/autospec original callable:
   exact ctx/receipt.domain/receipt identity/await, None no lookup/parent_busy,
   parent-busy normal path и exception/cancellation behavior. Grep все imports/
   callers/patch targets, не голый Mock/новый fake module вместо actual import.
   Сохранить реальные PostgreSQL new-session + ARQ/claim/receipt/parent nonce/CAS/
   first-failure/stale epoch regressions и actual check_domain integration paths.
5. Native continuity сохраняет настоящий publish_one/registered worker completion/
   SQL receipt+WHOIS/freshness cache checks и настоящий check_domain_intent для
   stale delivery. Current seeded epoch7→stale6 nonnegative; не менять на negative
   invalid early-return/несуществующий ID, не удалить SQL guard/snapshot assertions
   ради быстрого success. Same existing30s whole consume exec и nested20s completion
   wait; последний consume_imports не доказывает причинность/будущий успех.
6. Source/components до heavy; BOTH genuine revised A/B contain consumer change,
   full unchanged native OCI/Compose/Nginx/schema/047/048/BOTH lost-ack/recover/
   rollback/role/strict smoke/continuity/actualcaps/cold-chart/receipt verification.
   Final receipt/stale consumer proof ещё должны реально пройти. Q10 hard50/work45,
   all operation/probe/HTTP/TTL/job budgets, CPU0.40 runtime/0.25 helpers и прочие
   guards прежние. No new timeout/resources/direct extra FULL diagnostics/cache/
   prewarm/test-only consumer/product source replacement mount.

#### Отдельный cancellation addendum253d75f — before-native gate

[Actual addendum](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7637370828):
CI48890673056/native150356061587 cancelled AFTER Owned step start. Work
22:38:12.740871UTC,4child-ownership tests PASS, cancel22:39:22.424319,
post-job/orphan termination22:39:24/jobcomplete22:39:27. НЕТ final cleanup/exit/
pidfd receipt. **253d75f cancellation cleanup UNKNOWN отдельно от db6a UNKNOWN**;
не confirmed leak/absence/success. Четыре passed tests не четыре exited descendants.

Разрешены bounded ordinary source/signal-ownership analysis и narrow CI-only entry
fix в scripts/ci_release.py/необходимых existing owned-control helpers/tests:

- Явно обработать SIGINT и SIGTERM через прежний cancellation/owned cleanup path,
  не полагаться на inherited SIGINT/default KeyboardInterrupt. Restore previous
  handlers on all exits, сохранить work-budget SIGUSR1 restore/0.03s behavior.
  Narrow reentrancy-safe cleanup при staged/repeated cancellation допустим;
  не suppress cancellation as success/replay/detach surviving work/clear tracking.
- Fresh isolated process controls default AND inherited SIG_IGN/custom disposition,
  actual SIGINT/SIGTERM delivery while owned child live, deadline/cancel/finally/
  repeat signal during cleanup, restoration/exit evidence. Actual entry/cleanup
  logic, not test of a replacement handler only. Boundary doubles допустимы для
  bootstrap/external Docker/build/pytest payload, не для omission real entry flow.
  Проверить relevant shell/uv/Python entry chain в tiny bounded local fixture,
  no actual native build/new remote cancel experiment/resource exhaustion.
- Exact child PID/start/pidfd/namespace/registered resource identity; existing
  wait/escalation/guardian/50-45 deadlines/resources/RUNNER_TRACKING_ID неизменны.
  Никаких broad scan/name-time guesses/adoption/prune/new repair permissions,
  runner/systemd/daemon changes/if:always cancellation bypass/orphan hiding/
  removal of tracking marker. No process group/foreign kill по unbound identity.
- До следующего heavy native: source/components с actual signal/ownership positive
  +targeted red→green/mutations должны пройти; конкретный вывод/limitations в
  session+Issue. Прототип/code fix внутри этих bounds не требует нового scope
  gate, но и не объявляется доказательством actual GitHub cleanup. За пределами
  этих изменений/при необходимости нового runtime/process/platform/deadline —
  exact question до реализации. No deliberate active heavy cancellation rerun.
- Не продолжать docs-only push/active-cancel loops. Где existing gates допускают,
  подготовить local genuine A(code)/B(docs) и push together; не skip-ci/filter/
  weaken mandatory checks. Уже started/uncertain native не отменять только ради
  redundant docs: дать bounded run завершиться. Queued intent не гарантирует,
  что Owned step не стартовал в race; outcome по actual steps/logs, не intent.

Source exposes SIGTERM-only main handler, pytest start_new_session=True. Architect
independent2fresh Python3.12.13 controls с real main/work_budget и plugin sentinel
BEFORE external work подтвердили default/IGN inheritance и SIGUSR1 restore. Это
source-entry gap, НЕ actual inherited disposition/runner causal proof/full fix.
GitHub documented step cancellation starts with SIGINT then SIGTERM then tree
kill; actual delivery chain here не измерена. SIGKILL/finally limitation и unknown
outcomes сохраняются; не обещать minimum cleanup grace/zero leaks.

Actual9bc9ca2/native150329132131:1failed/4passed2554.97s, existing30s cold exec
consume timed out before consume_ready, NOT45min work timeout. Earlier static
lost-ack rollback/strict no-store/old role+SQL snapshot and schema lost-ack recover/
resume ACTIVE/no repeated child/all role+SQL snapshot passed before failed consume;
whole release/native/receipt not accepted. No sole CPU/OOM/network cause or remote
exec-death claim. Historical db6a UNKNOWN remains separate. Routine in-scope
mechanics без нового gate; следующий material departure требует exact evidence.
Same claim/draft PR114; full codeCI→ready/CLI submit→status→final-SHA CI→review,
не self-merge/done/deploy/production/следующая задача. [Отчёт](../../docs/sessions/2026-12-12_architect-q114-11-consumer-import.md).

### Q114-12 — approved CI60/work55 and live Python capture (2026-12-12)

[Canonical proposal/evidence/prototype](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7641568747),
inspected published head e01c79b5b3e375eb92afc392adc90e6aa0d51c27. Одобрен ONLY
этот concrete CI variant, в той же task/branch/draft PR114:

- .github/workflows/ci.yml ONLY release-contract timeout-minutes50→60;
- scripts/ci_release.py work_budget default45*60→55*60;
- SAME pytest child argv: sys.executable, -u, -m, pytest, tests/release,
  --capture=tee-sys, прежние -v/-x/-rP и --basetemp/остальные args. Сохранить
  full trace/strict warnings/fixtures/scenarios/error exits. Only mechanical
  exact argv caller/test/comment/docs adjustments, не command dispatch change.

Current supersedes historical Q4/Q10/50-45 references ONLY total CI window и
разрешает указанные два reporting flags. Никаких новых timer/deadline framework/
hidden overrides/other jobs/provisioner/runner/resource/transport policy changes.

Actual e01/native150415357499/run48906372186:19prebuild controls PASS, native
profile did NOT return. Existing work timer реально сработал:00:43:58.392993UTC→
SIGUSR1 01:28:58.397034=2700.004041s. Cleanup01:28:58.425175,4pidfd exits
01:29:23.794151/controller exit01:29:24.122837/jobcomplete01:29:29, before old hard
01:33:42 (actual margin253s). Нельзя определить chart/cutover/receipt/048 phase
из lost fd capture/BuildKit tail, утверждать nearly done/55fits/Redisfixed.
Historical db6a/253d75f cancellation UNKNOWNs и прежние отдельные failures остаются.

Bindings:

1. Work55 включает all existing bootstrap/download/build/test.60−55 NOMINAL5min,
   setup/controller startup/cleanup расходуют этот reserve; no minimum5min/
   zero-leak/SIGKILL promise. Exact timestamps setup/work/signal-or-no-signal/
   cleanup/exit/job completion/unknown outcomes до hard limit. Signal ownership/
   previous handler restore/reentrancy/pidfd/namespaces/guardian/tracking/waits/
   cleanup и bounded0.03s behavior tests сохраняются.
2. tee-sys forwards AND captures Python sys.stdout/sys.stderr; это не fd-level/
   arbitrary grandchild live-capture гарантия. -u на ТОМ ЖЕ Python pytest child,
   без -s/capture disable/replacing pytest/piping around exit status/extra parallel
   processes. Explicit capsys/capfd fixtures остаются, все source-owned output/
   error/byte/file caps/privacy/typed proof predicates прежние. Не добавлять raw
   env/user payload/WHOIS/contact/secret prints; existing safe stages only.
3. Console progress observation-only: не подменять им durable journal/schema/
   receipt/ownership/backup/Verification/source+OCI evidence. Marker alone не
   success/phase completion/recovery authority, особенно при interruption/flush
   loss. No stdout parsing shortcut для OPEN/done/unknown-as-success.
4. Before heavy: publish source + functional actual main/budget argv→real tiny
   pytest control под current project strict-warning config/owned cache/temp.
   Stage должен быть observable ДО открытия parent gate/child completion, затем
   SAME expected RuntimeError/full report/exit1. Baseline/ONLY capture removal
   должны падать именно no-live-stage, не unrelated config/warning fixture.
   Mechanical exact argv assertions не ослаблять; uninstrumented signal/restore/
   no-false-success controls и ALL Linux15entry/pidfd cases сохранить. Cheap
   Linux live-argv check должен подтвердиться в pre-app control group либо
   эквивалентном явно подтверждённом before-heavy component gate current SHA.
5. Issue содержит reviewable prototype text, но local unpublished working copy
   не inspected/tested/accepted архитектором. Author53/15component report не
   current published code/native proof. После approval ordinary merge main,
   preserve claim/history, genuine local A(code)/B(docs) batch without docs-only
   active-cancel loops/skip-ci/path-filter/mandatory-gate weakening.
6. Full unchanged BOTH lost-ack/recovery/rollback/047/048/roles/strict smoke/actual
   receipt/continuity/OCI/load/readback/Compose/Nginx/IPC/cold-chart/actualcaps
   matrix обязательны. No skip/xfail/drop/fake/parallel/cache/prewarm/registry/
   tag/trust/source replacement/extra FULL workaround. Не увеличивать ANY
   per-operation build/transfer/backup/migration/recover/smoke/readback/helper/
   download120s/HTTP16-slot/bytes; probe120/10/smaller callers/one20s renewal
   incl TTLwait/3FULLtotal/healthTTL/cadence/coldchart60s/helper120s и CPU0.40/
   helpers0.25/memory/Pids/Q8 accounting прежние. ARQ conn_timeout/pool/retry/
   cron/Settings/runtime graph/auth/rate/schema/dependencies/locks/fork routing/
   permissions/daemon/credentials/production НЕ менять.

Window/reporting variant не исправляет прежний Redis/chart failure и не обещает
fit/SLA. If next material failure, precise stage/error/cleanup evidence before
further departure, no silent bigger window. Routine in-scope mechanics без нового
gate. Same claimed/draft PR114, full codeCI→ready/CLI submit→status→final-SHA CI→
architect review; not self-merge/done/deploy/production/next task.
[Архитекторский отчёт/primary sources](../../docs/sessions/2026-12-12_architect-q114-12-ci-window-progress.md).

### Проверки и передача

Выполнить design§8 с positive controls/точными причинами отказа: source export/
manifest/receipt/OCI corruption/path/caps, locks/live children/interrupted SSH,
manual PG dump/identity/TOC/freshness/renewal, real PG migrations/schema/commit
unknown без повторного upgrade,047 restart/cancel/fencing/cursor,048 reset/new
sessions, actual OCI load/Compose identity/start order/no data-service recreation,
retained static/atomic index/loopback Nginx/all-ingress gate/readiness/failure/
rollback/recovery. Guard failures не маскируются unrelated mismatch; полезная
mutation sensitivity для критических границ. Только свои bounded synthetic
PG/Redis/ARQ/Nginx/Docker resources, случайные127.0.0.1 ports/отдельные labels/temp
paths; cleanup только своего, без prune. Low-space через controlled provider
или маленький изолированный volume, не заполнение shared disk/ресурсов Mac/VDS.

Local controlled Telegram/lookup doubles допускаются как test boundaries, не
live network. Не ослаблять release identity/backup/gates для staging. Если безопасный
transport требует нового runtime flag/endpoint вне scope — вопрос в Issue до
изменения. Реальный mobile/Telegram/Windows/production не заявлять без проверки;
portable argv/path/transport tests обязательны, native Windows limitation явная.
Full existing2241backend/417frontend/strict auth/active Limits/SDK/CSV/bulk/
portfolio и остальные guards сохранить. Ruff/Black/mypy/full PG+Redis CI,
frontend lint/test/build/icons при затрагивании, handoff validation/hooks/diff.

PR остаётся draft до полной реализации/code CI. Затем ready/CLI submit с новым
session→отдельный status commit→полный final-SHA CI→архитектурный review. Не
self-merge/done/deploy/production migration/следующие задачи.0127/0128/независимый
0129/conditional143/147/план19 сохраняются. Future production требует отдельного
поручения и fresh verified manual pg_dump; bootstrap/adoption в production тоже
не входят в это назначение.

## ФАЗА1 — исходное назначение и gate (история)

**Исходное назначение фазы1 (история).**
Свежий clean origin/main, hooks/frozen environment по контракту. Один новый
claim CLI --owner codex, branch task/0114-unified-release, один draft PR.
Старые/чужие checkout сохраняются. Номер следующего ADR сверить по main/PR;
на момент назначения последний048, proposed номер не резервировать вслепую.

## Source inventory и конкретный proposal

Прочитать scripts/deploy.sh, deploy_webapp.py, generate_build_info.sh,
Dockerfile/.dockerignore, docker-compose*.yml, CI workflows, src/utils/build_info.py,
health/version/readiness handlers, Vite/static manifest paths и tests их
контрактов, docs/deployment.md, MIGRATIONS.md и ADR047/048. Уточнить реальные
пути через rg. Только tracked source/docs; production не исследовать, .env/
секреты/пользовательские данные не читать и не переносить в публичный git.

Source baseline показывает отдельные backend и static flows: deploy.sh pull main,
latest image, migrations/recreate без машинного backup gate; frontend helper
проверяет непустой свежий backup/pg_restore --list, сохраняет старые assets и
атомарно меняет index.html, но не связывает его с backend/schema SHA. Build info
генерируется отдельно. Проверить эти наблюдения, не объявлять source inventory
снимком фактического production и не запускать deploy helpers для проверки.

В docs/release-design.md предложить **один рекомендуемый протокол** с concrete
manifest schema/example, state transitions, exact commands/interfaces, invariants,
failure/recovery table и привязкой к source paths. Отдельно вынести необходимые
решения архитектору, альтернативы только для реальных tradeoffs:

1. Immutable release identity: полный source SHA/clean tracked tree, frozen Python/
   Node locks и toolchain, OCI image revision/digest, expected Alembic revision/
   migration fingerprint, frontend entry/asset hashes. Что строится один раз,
   что переносится/проверяется и как исключается смешение SHA. Не обещать
   byte-for-byte reproducibility без доказательства; timestamp отдельно от identity.
2. Управляющий CLI: stdlib Python/явные subprocess args, Windows/macOS/Linux control,
   Linux deployment target. Read-only plan/preflight отделён от apply. Повторный
   вызов после interruption не должен автоматически повторять migration или
   переключение без проверки persisted state. Предложить lock/concurrency,
   manifest validation/path safety и recovery для каждого шага. Existing wrappers
   можно сохранить как thin compatibility entry; bash не обязательный control path.
3. Перед первой мутацией: явный fresh manual pg_dump, nonempty + проверяемый
   pg_restore --list, fresh-age/identity/source DB/previous release evidence;
   backup не git artifact/не env secret. Проверка --list не full restore proof.
   Предложить политику stale/invalid/mismatched backup, disk space и rollback
   snapshot. Полный independent restore drill остаётся TASK-0127.
4. Coordinated cutover bot/worker/scheduler/static/schema: ADR047 drain/leases/
   durable intents и ADR048 no mixed old-writer/freshness-reader, migration order,
   сохранение DB/Redis volumes. Не выполнять migrations автоматически при обычном
   старте каждого worker. Asset publish сохраняет старые content hashes; ни
   слепой copy поверх live dist, ни удаление старых assets/volumes. Учесть frontend
   старых открытых WebView и backward-compatible API, без смены auth/TTL/origins.
5. Bounded smoke/release verification: все нужные services, image/backend SHA,
   schema head, static entry/assets/MIME/CSP/cache behaviour и paired release.
   Liveness/health не выдавать за readiness worker/scheduler или mobile Telegram
   smoke. Предложить точный источник свидетельств без новых внешних checks/jobs,
   приватных данных или ложного success при частичном результате.
6. Failure/rollback: state до/после migration, service restart и static activation;
   interrupted apply/rollback, concurrent runs, missing/corrupt artifact, health
   failure. Разделить rollback application/static от DB downgrade/restore. Для
   несовместимой/необратимой схемы — явный stop/manual decision, не автоматический
   destructive restore. Сохранить accepted048 metadata invalidation before
   re-enable after old writers, не переписывать047 protocol. Указать evidence
   и ограничения staging rehearsal; production отдельно от локальной проверки.

Не придумывать гарантии exactly-once deployment/нулевого downtime/автоматического
восстановления данных. Существующий service-core/cold import/admission/SDK,
runtime override143/pytest cap147, engines/locks/assets и VDS/fork CI policy
не менять. Материальный runtime/schema/protocol departure — точный Issue question.

## Разрешённый diff и gate

В этой фазе: docs/release-design.md, proposed ADR в docs/decisions.md,
per-session report, свой task/INDEX; только необходимые документальные ссылки.
Без product/scripts/config/Dockerfile/compose/workflows/locks/assets/tests/
models/migrations/DDL реализации и без новых runnable экспериментов. Existing
hooks/validation и автоматический baseline CI допустимы; это не проверка
предложенного протокола. В docs перечислить future meaningful tests для manifest/
CLI/backup/failure/recovery/retained assets, real PG migrations и synthetic staging
на собственной инфраструктуре, не выполнять их как новую реализацию сейчас.

Один точный gate comment в Issue/PR: inspected main, docs head, source evidence,
recommended choices/remaining decisions, limitations, links и baseline exact-head
checks. Task CLAIMED, PR DRAFT, ADR PROPOSED. **Не submit/in_review/done/
validated_head_sha до отдельного письменного решения.** Не мержить docs proposal
отдельно как done0114. После approval — только та же task/branch/PR, новый phase2
session и конкретный утверждённый implementation/test scope.

## Границы выпуска

Ни эта фаза, ни будущий merge не означают разрешение production deploy/migration.
Перед такой выкаткой нужны отдельное поручение и свежий проверенный ручной
pg_dump; DB/Redis volumes не удалять. Не запускать deploy/migration/restore или
SSH на production. Настоящие restore0127/e2e0128/независимый audit0129 и остальные
19рекомендаций сохраняются; conditional143/147 и следующие задачи не брать.
