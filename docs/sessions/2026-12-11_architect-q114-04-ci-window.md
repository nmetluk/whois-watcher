# Q114-04 — CI window approved; C1 exact-owner cleanup finding

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. TASK-0114/Issue113/PR114.
[Request](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7614753411).
[Actual job149836284782](https://github.com/nmetluk/whois-watcher/actions/runs/48740343920/job/149836284782)
source71895e9: started08:07:20UTC/completed08:22:50failure, app/profile started
08:08:17/FAILED08:21:11, export DONE30.9s и prior uv254.2s/runtimeCOPY107.6s/
finalCOPY61.8s подтверждены logs. Затем timeout ci_work_deadline; trace первого
отказа потерялся за следующим tiny test. Pidfd exit4 и cleanup были, успешная
репетиция app path не заявлена. Diagnostic1e77539 adds -x на прежних20/15,
run48744664774/native149845169606 ещё in_progress на момент проверки.

Одобрены два CI-only значения: release-contract.timeout-minutes40 и work_budget
35*60 вместо20/15. Full two-bundle/rollback/recovery/047/048 gate требует времени,
а не ослабления positive proof. Не считать timeout решением неизвестного defect;
fail-fast/полный traceback и его исправление отдельно обязательны. Existing
controller context включает plugin bootstrap/download/builder/test work.35min
не per-test.40−35 nominal reserve5min, но runner setup до controller его уменьшает;
не обещать actual minimum5min. Final evidence показывает setup/work/signal/
cleanup/exit before hard timeout. Без новой deadline architecture/остальных
job/resource/per-operation deadline/pin/guard/daemon/cache/production изменений.

Spot-check при чтении cleanup, не full acceptance review:
[pinned C1 P2 review6295570289](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6295570289)
head1e77539ddd25584e03bfa7cea74c68975082e2a5, ci_release_cleanup.py:193.
Без events fallback фильтрует network по standard Compose version/name/time и
передаёт найденный UUID в network removal, не связывая его с known own job record.
Синтетический owner ww-release-ffff…/empty bridge/time05:00/Compose5.8.1 без custom
own evidence через pure create_autospec command/network mocks дошёл до removal
helper. Не исполнялся Docker CLI/никакой network не создавался/не удалялся.
Кардинальность1/дата/шаблон не identity proof. Current source labels SOURCE/PAYLOAD
в этом fallback не проверяются; scan также не exact own UUID query.

C1 — обязательное исправление existing cleanup-only-own boundary: при утраченном
exact record оставить/report UNKNOWN, убрать automatic heuristic repair, не
расширять permissions. Positive known own +negative unknown/foreign/same-name-time
с чувствительными guard regressions до acceptance. Текущий exact-owned cleanup
сохранить; никакого prune/force/foreign mutation. Это отдельное замечание от
ограниченной Q4 timeout approval, не причина блокировать независимую phase2 работу.

Task/ACTIVE/STATE обновлены до передачи, same branch/draft PR114/claimed. Root
product/workflows не реализовывал, только docs/review/pure mock evidence. Hooks/
CLI validate146/relative links/diff проверяются при публикации. Native/implementation
acceptance, submit/merge/done/production не объявлены; после code CI остаётся
ready/CLI submit/status/final-SHA CI/architectural review. Все Q1–Q3 и047/048/
auth/rate/SDK/runtime/locks/runner policy/restore0127/e2e0128/audit0129 сохраняются.
