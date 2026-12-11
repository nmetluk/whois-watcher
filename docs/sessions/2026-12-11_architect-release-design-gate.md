# TASK-0114 — design gate принят, назначена phase2

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. Issue113 / draft PR114.
Exact docs head `15b7bce1369517922928ef511b578fadd398b3d8`, inspected main
`eb79f07758fae4ad71516455e3d78a1fa51a80a7`.
[Review](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6292222115),
[канонический gate](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7608208476),
[proposal](https://github.com/nmetluk/whois-watcher/blob/15b7bce1369517922928ef511b578fadd398b3d8/docs/release-design.md).

Одобрены все D1–D6 как accepted-design, не implementation/merge/done/production.
Sealed platform OCI/frontend/schema bundle, two-level non-circular identity,
stdlib portable control/protected Linux agent/persisted lock+journal, manual
fresh3600s DB identity/hash/TOC backup gate, downtime barrier/all old writers stop,
identified migration, writer→reader→static→checks, private role/readiness and
compatible app rollback с048 taint/reset-before-re-enable. Unknown/missing evidence
HOLD/manual, no auto downgrade/restore/exactly-once/zero downtime/update-loss/RPO
promises. Source inventory не выдаётся за production snapshot.

Source read подтвердил separate deploy/static/build-info, mutable latest/pull-main,
отсутствие machine backup gate у deploy.sh и .dockerignore, both actual ARQ cron/
consumer processes/ignored scheduler flag, liveness-only /health и worker exit0.
Frozen ARQ0.28 public health key/interval/TTL/renewal source прочитан, не исполнен.
Native heartbeat не доказывает every cron completion. Existing startup Telegram/
drop_pending_updates effects сохранены, новая readiness не external workload.

Обязательные refinements внесены в review/task: exact typed receipts привязаны
к actual artifact; source-vs-artifact gates без CI self-dependency/shipping bypass;
managed diagnostic defaults не ломают ordinary dev/test; loopback-only Nginx
probe без public header/query bypass; surviving children/run IDs,048 taint across
runs и backup renewal без подмены original snapshot; bounded own low-space fixtures
вместо заполнения shared disk. Проверки имеют valid controls/точные failure guards,
real OCI/Compose/Nginx/PG/Redis/047 restart/048 invalidation; old2241/417 tests
сохраняются. Native Windows не заявлять без реального запуска. Narrow additive
release-contract CI job при необходимости только с существующей VDS/fork policy,
без deploy credentials/publish/privileged mode/ослабления прежних gates.

[Docs baseline CI](https://github.com/nmetluk/whois-watcher/actions/runs/48700862788)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48700862781)
проверены API/финальными логами: все3 exact-SHA checks SUCCESS,2241backend440.38s/
417frontend/PG/Redis/baseline migration/Ruff/Black/mypy193/lint0/types/build/icon,
actualNode22.23.5/npm10.9.9. Cumulative diff ровно5 permitted docs/handoff файлов,
product bytes unchanged, validate146/diff чистые. Reviewer новых runnable tests/
helpers/DDL/production checks не запускал. Это не execution proposed protocol.

Назначена phase2 в той же claim8610726/branch task/0114-unified-release/draft PR114.
Не новый claim/ветка/PR, не merge docs proposal как done. Ordinary merge свежего
main с published task approval, branch ADR049/design accepted-design+refinements,
phase1 report сохранить/новый phase2 report. Implementation только agreed touch
list, вопросы при material tool/platform/runtime/protocol departure — Issue до
расширения. Draft до code CI, затем ready/submit/status/final-SHA CI/review.
Состояние claimed; main metadata до merge исходная, не копировать working claim
вручную. Никаких self-merge/done/следующих tasks/production/bootstrap/adoption/
migrations/deploy.0127/0128/independent0129/conditional143/147/план19 сохранены.
Future production требует отдельного поручения и fresh verified manual pg_dump.
