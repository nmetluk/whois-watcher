# Архитектор: приёмка0114 и назначение0127

Дата:2026-12-12 Europe/Moscow. GitHub — источник правды. Архитектор ревьюит/
мержит/ставит задачи; исполнитель работает отдельно. Production не обновлялся.

## Принятие TASK-0114

- [PR114](https://github.com/nmetluk/whois-watcher/pull/114), final head
  `76eda052dc18a43525c914fbada6bcec09b698e4`, validated code
  `42a55c691287e792a24154f4675943e6ff977364`. Final diff к code — четыре
  session/handoff файла; src/scripts/tests/workflow/dependencies bytes идентичны.
- [Итоговое review6311031413](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6311031413)
  приняло исправленные D1–D6/Q1–Q12 contracts. R114-01/02 inline threads
  resolved после нового code/final CI, не только по старой зелёной репетиции.
  Merge с match-head76eda05 выполнен:
  `d399e983c0df199ce7a243890e676ce70464ddee`. CLI `done TASK-0114` проверил
  настоящий merge, записал done/merge_commit и пересобрал INDEX.
- [Final CI48931919612](https://github.com/nmetluk/whois-watcher/actions/runs/48931919612),
  [Handoff48931919600](https://github.com/nmetluk/whois-watcher/actions/runs/48931919600),
  [3VDS48931919663](https://github.com/nmetluk/whois-watcher/actions/runs/48931919663):
  все7 exact-final check-runs completed SUCCESS. Backend2647/25 dedicated-native
  skips, frontend417/lint0/types/build/icons, реальныеPG/Redis/migrations,
  Ruff/Black/mypy. Empty legacy commit-status list не содержит отдельного
  pending provider; реальные check-runs сверены независимо.
- Прочитан completed native job150496013433:25passed/2846.41s, оба actualLinux
  concurrent takeover controls PASSED до heavy builds. Genuine code42→status76
  OCI/raw graph readback/Compose/Nginx/PG/BOTH lost-ack rollback-recovery,
  readonly recover/explicit resume/no schema replay/047epoch7receipt→stale6/
  048/roles/strict smoke/typed Verification прошли. Cold existingARQ chart29088ms
  при прежних60s/.25CPU/384MiB/Pids128, normal decodedPNG/one controlled photo.
- Независимое root review42:71 tests passed/6.03s, frozenPython3.12.13/macOS,
  takeover/live-index/state/portable. Предыдущий root red control119 двумя
  процессами подтвердил два migrate; current persistent private fd exclusion,
  fresh journal/current/child/plan checks и bounded actual live-index proof
  закрыли причины. No new source findings after revised diff.

Source approval/artifact proof/manual fresh backup остаются разными gates.
Release tools не дают bootstrap/adoption неизвестного prod target, automatic
DB downgrade/restore, arbitrary SQL или bypass trust/resources/probe budgets.
Вся цепочка текущего service-core принята в main, не выкачена на production.
Historical db6a/253d75f cancellation UNKNOWNs и прежние helper UNKNOWN остаются
отдельными; успешный новый normal cleanup не доказывает старый cleanup/причину,
GitHub cancellation или daemon-wide отсутствие ресурсов. Broad scan/guess
cleanup/production probes не выполнялись.

## Следующее назначение — TASK-0127, только source/design gate

[TASK-0127](../../handoff/tasks/TASK-0127-backup-restore-drill.md) /
[Issue115](https://github.com/nmetluk/whois-watcher/issues/115). Существующая
open задача уточнена после чтения backup_postgres/hourly report/source config,
принятого release и отдельной0065. Не создан дубликат task и не закрыт0065.

Одна новая task0127 branch/draft PR, source inventory и конкретный proposed
ADR/design по шести группам: completed immutable dump; независимый ownPG16;
execution/ownership/cancel/cleanup budgets; actual restore+schema/data oracle;
truthful attempt/success/admin/scheduling; synthetic proof/rollout. Фаза1 diff
только docs/handoff, не runnable restore/new services/cron/DDL/tools. Никаких
реальных пользовательских дампов/production/внешних backup stores/данных.
Existing CI/native sandbox сохраняется. Один canonical gate comment в Issue;
зависимая реализация только после письменного решения в том же task/branch/PR.

0065 offsite/encryption остаётся open отдельно. Затем0128, после него0129
независимой сессией;143/147 unassigned, все19 рекомендаций и история0111
сохраняются. Полная спецификация публикуется в main вместе с done0114,
ACTIVE/STATE/INDEX/планом. После push — закрытие Issue113 с merge/acceptance и
передача исполнителю ссылки на актуальный0127/Issue115 и EXECUTOR.md.

## Проверки документации и границы

Handoff validate146/board, hooks всех7 изменённых docs,74relative links и
diff check прошли перед публикацией; продукт/зависимости/workflows в этом
architect commit не меняются. Production bootstrap/adoption/deploy/migration/restore/probes/данные
не выполнялись и не разрешены назначением. Будущая выкатка требует отдельного
поручения владельца и fresh verified manual pg_dump; volumes не удаляются.
