# Q114-05 — CI-only Nginx ingress approved; C1 re-review

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Proposal](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7616561883),
actual [job149880931641](https://github.com/nmetluk/whois-watcher/actions/runs/48755256005/job/149880931641)
e48d91d0be1a2431e9771908f49df9bf93dc92f3: API/логи подтверждают1failed/4passed/
765.55s, exact own Nginx Running=true с null8088/tcp+8089/tcp, sandbox_loopback
before migration/readiness. Не остановленный Nginx/не verification receipt.
Ordinary CI2391backend/417frontend и7dedicated-native skips не paired proof.

[Official Compose networking](https://docs.docker.com/compose/how-tos/networking/)
и [network declarations](https://docs.docker.com/reference/compose-file/networks/)
поддерживают явные per-service networks. [Upstream first-hand Moby report53256](https://github.com/moby/moby/discussions/53256)
описывает сходный internal-only/port-publication failure. Это supporting report,
не controlled causal proof на данном runner/универсальная Docker гарантия.
Source owned.py действительно включает все services в owned internal:true.
Fixture helper nginx:stable-alpine сначала resolved до immutable image ID;
не называем сам floating tag pin и не предлагаем image/tool upgrade.

Approved вариант: fresh own ordinary bridge ingress толькоNginx +existing
internal owned backend/data/helpers;2random127.0.0.1 published bindings. Normal
Nginx egress capability признаётся, fixed config не arbitrary proxy/resolver;
не production topology/host network/privilege/sysctl/firewall/daemon/provisioner
change. Closed allocation exact IDs/name/kind/driver/internal/UUID перед attached
start, pre-effect intent/lost-ack UNKNOWN, exact-ID cleanup+membership/empty proof.
Missing/foreign/swapped/name-reuse/unknown member не rm/disconnect/force/adopt.
No extra default networks, pair IDs stable through recovery/rollback, volumes/
data service identities прежние. Only synthetic CI/rehearsal path, no shipping
production Target rewrite или runtime network setting.

Early tiny actual Nginx topology/ports/HTTP capability stage до heavy builds,
then exact cleanup и full pair/schema/047/048/rollback/native matrix. Static-only
capability config допустим, не verification всего runtime/gate/API. Actual host
bindings+HTTP+network membership обязательны, Running/requested ports не proof.
Same resolved Nginx image ID early/full within job; tools/caps/40-35/resources/
operation deadlines unchanged. Unit positives/unknown/foreign/partial/cancel/
record membership guard negatives не маскируются unrelated fixture errors.

C1 [7434660](https://github.com/nmetluk/whois-watcher/commit/74346602a068e76077803bc85580a337e4768db4)
и currente48 source fix проверен: historical candidate/discovery/removal удалены.
Повтор старой pure autospec-mock entry вызвал0Docker commands/removal. Независимо
на detachede48 Python3.12 targeted test_release_tool_bootstrap -k 'histor or persisted':
4passed/6deselected0.08s. Negative unknown/foreign history+positive persisted-current
record просмотрены; source mutation evidence автора read inline. Реальных Docker/
сетей/удалений reviewer не выполнял. [C1 re-review reply](https://github.com/nmetluk/whois-watcher/pull/114#discussion_r4886100968)
и resolved thread подтверждены GitHub. Только specific C1 addressed в PR, не
full code acceptance/main merge; Q5 exact network-ID tests ещё обязательны.

Source/metadata-only review и4mock-backed tests, no network-mode launch/production/
SSH/native resource actions. Task/ACTIVE/STATE approval публикуется до handoff,
working branch/claim/draft PR114 сохраняются. Новые scoped tests/полный code/final
CI и архитектурное ревью остаются до merge/done. Остальные Q1–Q4/047/048/auth/
rate/SDK/deps/runner policy/restore0127/e2e0128/audit0129/production границы прежние.
