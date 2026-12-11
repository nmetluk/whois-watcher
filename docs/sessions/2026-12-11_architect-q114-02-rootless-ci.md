# Q114-02 — approved bounded rootless builder/Compose for CI

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609034134),
actual [readonly job149721304701](https://github.com/nmetluk/whois-watcher/actions/runs/48707164227/job/149721304701)
source64dfbac подтверждён API/логами: existing RootlessKit3.3.0/hash9a7693,
slirp/UID-map helpers, rootless daemon with containerd, Compose version failure125.
Новых builder/Compose исполнитель до gate не запускал. Reviewer source-only,
никаких новых daemon/install/SSH/production actions не выполнял.

Independently primary GitHub release API verified stable/non-draft/non-prerelease:
[BuildKit0.35.2](https://github.com/moby/buildkit/releases/tag/v0.35.2),
linux-amd64 tar94665900bytes/SHA256
4c4f173e211d644cc02b04f6af5701d570888edcc28509e2b2835fa1cff49b67;
[Compose5.8.1](https://github.com/docker/compose/releases/tag/v5.8.1),
linux-x86_64 asset33692701bytes/SHA256
cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359.
Existing protected RootlessKit SHA256
9a7693963bf3f3e8b77a6077ede843f7b6d77a5cad2d6cf35da116731d440aeb
из actual readonly job, не утверждение о всех трёх runner hosts.

[Versioned upstream rootless instructions](https://github.com/moby/buildkit/blob/v0.35.2/docs/rootless.md),
[RootlessKit network source](https://github.com/rootless-containers/rootlesskit/blob/v3.3.0/docs/network.md)
и [Docker remote driver](https://docs.docker.com/build/builders/drivers/remote/)
поддерживают выбранное направление. Разрешены только существующий protected
launcher/slirp и job-private BuildKit/native snapshotter/normal process sandbox/
Unix socket/remote driver, missing Compose exact pin. Rootless networking host
семантика относится к private RootlessKit namespace. OCI load в existing daemon
ещё нужно доказать actual test, не выводить из containerd metadata.

Дополнительный binding guard: [GitHub runner cleanup source](https://github.com/actions/runner/blob/main/src/Runner.Worker/JobExtension.cs)
использует process tracking marker; allowlisted child environment должен сохранить
nonsecret RUNNER_TRACKING_ID, не подменять/сбрасывать его. GH/SSH credentials не
передавать. Explicit own PID/start/namespace cleanup остаётся обязательным,
включая mapped-UID cache и controlled cancellation; finally после hardSIGKILL не
обещать. Missing prerequisites→fail, не host settings/privilege/insecure sandbox
fallback. Pins/download/extraction/disk/deadline guards/working Compose preservation/
native OCI+Compose positive control зафиксированы в canonical task.

Q2 supersedes Q1 existing-driver-only только в build CI phase. Это не install
на production и не new permanent daemon/engine/store/provisioner/sysctl/AppArmor/
systemd/runner-routing change, не shipping CLI auto bootstrap. Existing runtime/
locks/auth/047/048/SDK/VDS-fork constraints остаются. Native gate не принят до
полного actual code/final CI и review. Task claimed/draft, не submit/merge/done.
