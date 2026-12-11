# Q114-03 — runtime descriptor/config identity separation approved

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7609941396),
[actual native job149744431515](https://github.com/nmetluk/whois-watcher/actions/runs/48714105253/job/149744431515),
source ccaec10b5977ec5a6cbe6cbdede64b1107428f8d. API/логи подтверждают OCI export/
validated graph/load rc0 и actual image Id+Descriptor.digest=sealed manifest
sha256:217428be0aa4f06d66a3ef8883a9253a037dc55b648c9008a329fc712a196dc2,
отдельный config sha256:96a0bdcf5e889fe93066cfd416ef8a58177b96ed72096793d45899bd59d6880b
не находится как image ID. Старый config-ID-only guard остался красным, Compose
success не заявлен. Это новая фактическая boundary, не reason отключить proof.

[Primary Moby inspect source pinned4f7f31e](https://github.com/moby/moby/blob/4f7f31e7b7c5296a066aae7d78b8aba4527361e0/daemon/containerd/image_inspect.go)
присваивает ID=target.Digest и Descriptor=target. Соответствующий pinned
image_exporter.go использует containerd archive export, single-platform selection
и может skip missing content; значит save rc0 без проверки всех sealed blobs
недостаточен. Source corroborates observed behavior, не заявлен exact source
build commit каждого runner. Provisioner pin29.10.1 — source configuration;
попытка lookup Moby ref v29.10.1 вернула404 и не засчитана как runtime provenance.
[Containerd store docs](https://docs.docker.com/engine/storage/containerd/) и
[image save --platform](https://docs.docker.com/reference/cli/docker/image/save/)
прочитаны; actual supported adapter нужно доказывать на sealed bytes.

Одобрен closed docker-containerd-platform-manifest-v1 adapter во всех release
paths: одна прямая platform manifest; runtime ID равен её digest, config digest
обязателен отдельно. Load exact OCI artifact, inspect descriptor/mediaType/size/
platform/source/payload, independent bounded streaming save/readback полного
manifest/config/layer graph, actual Compose/container.Image равен runtime ID.
Metadata Docker compatibility wrapper не alternative artifact/trust, нет retag/
Docker-archive/registry/engine/store fallback. Unknown/missing/conflicting evidence
fail closed. New IDs только final identity/receipts/plan после build, не payload/
image metadata, создающих circular digest. Failure не даёт verified receipt;
recover переаттестует known load без blind repeat import.

Binding streaming bounds:16GiB/transfer deadline/прежние JSON/member/expanded
limits; hash stream, не in-memory/disk second archive; strict path/type/duplicate/
trailing data/complete EOF +successful process exit, bounded stderr/owned child
cleanup. Manifest compressed layer hashes не смешивать с config diff_ids.
Сверить core prepare/plan/apply/recover/rollback/readiness и producer/profile/
receipt validators, не CI-only bypass или OR config/manifest. Native valid
positive+точные swapped/missing/unknown/malformed/cap/timeout/cancel controls
обязательны, затем полный final-SHA CI/review.

Reviewer новых helper/build/load/save/Compose/daemon/SSH/production actions не
выполнял; только source/API/logs/docs. Task/ACTIVE/STATE обновлены до передачи;
CLI validation/hooks/links/diff проверяются при публикации. Это design amendment,
не implementation acceptance/merge/done. Existing047/048/backup/auth/rate/SDK/
locks/runner policy/production boundaries сохраняются; Q1/Q2 tooling unchanged.
