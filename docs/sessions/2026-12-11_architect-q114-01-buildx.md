# Q114-01 — job-local Buildx approved, OCI gate unresolved

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Вопрос](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7608599587),
actual native [job149712145200](https://github.com/nmetluk/whois-watcher/actions/runs/48704508202/job/149712145200)
on510139ed58232a2653826127be9b0123ba4596bb. GitHub API/job log подтвердили
missing docker buildx/exit1 до build resources. Остальной run на момент решения
не завершён; не назван green. Provisioner действительно ставит Docker static/
rootless-extras без Buildx и сохраняет DOCKER_HOST для runner. Source не доказывает
наличие или отсутствие Compose на фактическом host.

Первичный [release](https://github.com/docker/buildx/releases/tag/v0.39.1)/GitHub
release API: stable/non-draft/non-prerelease v0.39.1 от2026-11-19, linux-amd64
asset68296864bytes, SHA256
903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4.
Одобрен только exact job-local CLI plugin под private DOCKER_CONFIG, hash before
execute, bounded download/own cleanup, тот же daemon/driver. Без HOME/sudo/global
install/provisioner/daemon/store/privileged changes/production. [Docker CLI config
reference](https://docs.docker.com/reference/cli/docker/) подтверждает priority
DOCKER_CONTEXT над DOCKER_HOST; private config не должен менять endpoint или
скрывать existing Compose. [Upstream plugin instructions](https://github.com/docker/buildx#installing)
прочитаны; binary reviewer не скачивал/не исполнял.

[Primary OCI exporter docs](https://docs.docker.com/build/exporters/oci-docker/)
прямо говорят, что обычный docker driver не поддерживает эти exporters. Plugin
missing и OCI builder capability — разные границы; setup не объявлен решением
всего native gate. Не требуется холостой heavy build для подтверждения known
limitation, никакого Docker archive/tag-only/skip fallback. Другой builder требует
точного Q114-02 с pins/primary metadata/isolation/cleanup/host impact до внедрения;
job-local unprivileged rootless remote builder может быть направлением proposal,
не разрешением запуска сейчас. Independent stdlib/runtime phase2 work продолжается.

Approval/bounds внесены в canonical task/ACTIVE/STATE до handoff. Новых runnable
release tests/daemon/SSH/production actions reviewer не выполнял. Docs validation/
hooks/relative links проверяются при публикации. Реализация остаётся claimed/
draft PR114 до полного code/final CI/review, done/merge/production не разрешены.
