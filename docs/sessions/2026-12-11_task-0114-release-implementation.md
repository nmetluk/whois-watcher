# TASK-0114 phase2 implementation — working evidence

Same claim8610726/branch/PR114; phase1 report preserved. Ordinary merge of
approval main0646fa8 completed, claimed/PR/session metadata preserved and board
regenerated. ADR049/design accepted-design with binding refinements from
[review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6292222115).
Implementation is not accepted. No production/bootstrap/adoption/deploy performed.

Local Docker context was checked before daemon access: Desktop unix socket,
not a remote host. Daemon unavailable; it was not started (could restart unrelated
containers). Native OCI/Compose/Nginx contracts use the explicitly allowed bounded
CI job with existing runner routing/read-only permissions/timeout policy. Its
resources have unique owner labels/temp paths, no privileged mode/prune/publish/
deploy credentials. New native tests opt in only in this dedicated job, never
skip a missing capability there. Ordinary existing backend tests stay unchanged.

Independent stdlib typed contract/control/state and repository-owned managed
runtime work continues. Any actual tool/platform incompatibility is reported in
Issue113 before changing tools or protocol; no hidden fallback. Low-space testing
uses controlled capacity providers, not shared disk exhaustion.

## Q114-01: actual tool capability

## Q114-01 — missing native OCI builder capability (phase2)

Actual owned native gate at code510139ed58232a2653826127be9b0123ba4596bb:
[Release contract job149712145200](https://github.com/nmetluk/whois-watcher/actions/runs/48704508202/job/149712145200) failed before build/resource creation:
`docker buildx version` → exit1, `docker: unknown command: docker buildx`.
This matches tracked provision_ci_runner.py installing Docker binaries without a Buildx plugin. No capability fallback/skip/privileged builder or runner mutation performed.

Recommend a narrowly scoped **job-local Buildx CLI plugin bootstrap**, using the existing daemon/`docker` driver only. Current primary upstream metadata: [Buildx v0.39.1](https://github.com/docker/buildx/releases/tag/v0.39.1), stable/non-prerelease, linux-amd64 asset digest `sha256:903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4` from GitHub release API. Download exact asset, verify checksum, stage in job-private DOCKER_CONFIG/cli-plugins; inherit existing Docker endpoint, no HOME/sudo/permanent runner/provisioner/daemon changes or credentials. Existing VDS/fork routing/permissions/timeouts unchanged. No docker-container driver/privileged mode, no containerd/engine setting changes. If OCI exporter/import then rejects the existing driver, stop and return precise new evidence; no Docker-archive/tag-only downgrade.

**Approve this specific CI-only tool bootstrap?** No new tool installed before written decision. Stdlib typed records/bundle/state and narrow managed runtime work continue independently. Local Desktop daemon is unavailable and was not started to avoid unrelated container lifecycle. Current native failure is not called green or protocol verification. Production/deploy/other tasks remain untouched.
