# Архитектор: TASK-0127 design gate, фаза2

Дата:2026-12-12 Europe/Moscow. По поручению владельца архитектор ведёт
постановку/review/merge; код выполняется отдельно, GitHub — источник правды.

## Что проверено

[DraftPR116](https://github.com/nmetluk/whois-watcher/pull/116), exact docs
`c1df9458826b7d024955381a3fd489dd967e8caa`, inspected main
`0c85e946d690d6bb4eaf64a28d1870cbdfae4ee3`. Прочитаны466строк design,
ADR050/session/source inventory и вся конкретизация в
[каноническом Issue115](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646089263).
Phase1 diff только6docs/handoff, product/scripts/tests/workflow/locks unchanged.

- [Preliminary6311441233](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6311441233)
  потребовал сохранить ordinary backup/legacy rotation и точный byte oracle,
  проверить effective direct+cronARQ. Response принят с binding уточнениями.
- [CI48940204553](https://github.com/nmetluk/whois-watcher/actions/runs/48940204553),
  [Handoff48940204645](https://github.com/nmetluk/whois-watcher/actions/runs/48940204645):
  все4 actual exact-head checks completedSUCCESS. Backend2647/25dedicated-native
  skips, frontend417 и существующая0114 native matrix25passed2649.66s.
  Initial Buildx download120s failure сохранён; только failed native повторён
  sameSHA после workflow completion, без source/pin/cache/timeout edits/cancel.
- Прочитан completed native150527055881: оба concurrent takeover controls PASS,
  прежние OCI/PG/lost-ack/recovery/047receipt/048/roles/smoke; cold actualARQ
  chart31000ms/job60s/.25CPU/384MiB/Pids128/one photo/normalPNG. Normal
  cleanup/controller exit наблюдались. Это baseline, **не новый0127 restore
  proof** и не закрытие historical cancellation/helper UNKNOWN.
- ARQ0.28 installed source/metadata-only Worker подтвердили global max-derived
  in_progress70→970 при registered660/960, ordinary execution fallback60;
  нормальный finish удаляет/переводит marker. Сеть/real Worker run root не
  запускались. Coupling970 явно принято, tests actual Redis/Worker ещё впереди.

## G1/G2 primary metadata и residual

Независимо проверены [Debian package](https://packages.debian.org/bookworm/openssh-client)
и size/SHA обеих arch для1:9.2p1-2+deb12u10. ARM HTML прочитан bounded fallback,
не deb. Solved apt graph/runtime compatibility не выданы за уже проверенные.
Registry anonymous index/direct manifests/config blobs проверены по rawSHA/size
обеих arch, без layers/Docker/pull/install/build/PG/SSH. Full pins/caps в task.
[Immutable Dockerfile](https://github.com/docker-library/postgres/blob/ac9627dcf544a8454f212a12ddeebfcdc0803d3e/16/bookworm/Dockerfile)
и config различены:999 UID declared в source, но Config.User отсутствует;
actual nonroot create/inspect до restore обязателен. Nativev1 толькоamd64.

[Debian tracker](https://security-tracker.debian.org/tracker/source-package/openssh)
показывает открытые client/server/прочие component записи. Root запросил
primary reachability triage, не считал записи incident/exploitability. Прочитаны
[upstream10.4](https://www.openssh.org/txt/release-10.4) и
[lifetime fix](https://github.com/openssh/openssh-portable/commit/e8bdfb151a356d0171fea4194dd205fbb252be23).
G1-R01(60002/rekey) не исправляется host pin/UpdateHostKeys и принят как residual
для default-off v1/operator-controlled registered endpoint, не arbitrarySSH.
G1-R02 negotiation/fingerprinting остаётся ограниченным residual. Остальные
закрывающие argv/типовые preconditions обязательны; ни одного PoC/network test.

Это не patched/security-clean/нулевая OS exposure. Runtime apt delta и current
primary matrix обязательны;0129 пересматривает solved graph/fixes. Actual
production endpoint/sshd/backports/effective forced-command/no-forward/key policy
неизвестны; future enable — отдельный operator gate/поручение. Host compromise
не объявлен невозможным, client options не «исправляют» неизвестный server.
Новые distro/repos/source-built SSH/server/agent/installers не разрешены.

## Единое решение

[Gate6311607906](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6311607906)
принял **D1–D6/G1–G3 accepted-design**, разрешена фаза2 после публикации task/main.
Main metadata задачи open не отменяет branch claim e42d3ae/claimed; сохранить
ветку/draftPR116/phase1 session, ordinary merge approving main без потери истории.
ADR050/design в branch→accepted-design с bindings, новый phase2 session/STATE,
затем source. Не новый claim/branch/PR, не merge/done/in_review/validated сейчас.

Нормативный scope/pins/limits/serializer/risks/tests опубликован в
[TASK-0127](../../handoff/tasks/TASK-0127-backup-restore-drill.md). Главное:

- Ordinary0755/one dump/mixedkeep36 отдельно от strict enrichment; immutable
  companions/pinnedFD/same-snapshot oracle, manual049 backup остаётся отдельно.
- Actual newcluster restore/newconnection/full bounded pg16-rowjson-copy-v1/
  schema/data/FK/ownership/sequence/047+048, не TOC/rc0/repair/fake timestamps.
- Durable exact ownership/actual child-thread joins/UNKNOWN/no replay/retire,
  truthful attempt/success/cleanup/status/admin/default-off.
- G1 exact client/closed options/residual; G2 exact PG16.16/C/nonroot999/target
  none/caps/source+Redis ordinary owned bridge/random loopback, actual capability
  before restore. ARMmetadata не ARMexecution, no emulator/host policy changes.
- G3 specific660/960/agent900/work840+cleanup60/CI30-25 и ALL-jobs970marker;
  ordinary60/SQL047lease120 отдельно. Preserve0114 Release60-55/all lesser bounds/
  full matrix/VDS-fork/trust/tracking, no private ARQ override/new timer framework.

На фазе2 нужны meaningful realPG/Redis/process positive/negative/cancellation/
concurrency/cleanup/status controls/guard sensitivity и все regressions. Потом
full codeCI (новый restore job+весь0114 native), ready/CLI submit, status commit,
exact-final fullCI/review. Phase1 baseline не implementation proof.

## Публикация и границы

Architect commit меняет только task/ACTIVE/STATE/план/session. Handoff validate146,
hooks всех5 изменённых docs/diff check/61relative links прошли перед push. Не меняются статус/owner/claim
чужой ветки/продукт/зависимости/workflows. После push — unified Issue decision и
передача исполнителю ссылки на approving main. PR116 открыт, Issue115 не закрыт.

Production/user dumps/stores/SSH/probes/bootstrap/adoption/deploy/migration/
restore/ключи/host policies/volumes не затрагивались и gate их не разрешает.
0065/offsite/crypto,0128/независимый0129,conditional143/147 и план19 сохранены.
Historical0114 UNKNOWNs отдельно; новых resource experiments/guess cleanup нет.
