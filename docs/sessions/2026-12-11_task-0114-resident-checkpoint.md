# TASK-0114 — Q114-09 resident implementation checkpoint

Исполнитель: codex. Та же claimed task/branch `task/0114-unified-release`, draft
[PR114](https://github.com/nmetluk/whois-watcher/pull/114). Не submit/validated SHA/
done/merge/deploy. [Основной phase2 отчёт](2026-12-11_task-0114-release-implementation.md)
и phase1/question reports сохранены. [Разрешение Q9](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7630239268),
canonical main105be504, ordinary merge f15fdd5. ADR049 accepted-design; код ещё
не принят. Production/пользовательские данные/external/Telegram probes не читались.

## Реализация и component proof

Stdlib client/closed wire v1 с requestId, absolute Linux deadline, EOF; shipping
resident listener в существующей роли, kernel peer/captured instance/path binding,
SAME authoritative flock, два slots до scheduling, actual async/thread join и
новая SQL session на borrowed role engine. Нет cache/нового pool/per-probe dispose/
SQL/schema/CPU/timeout policy changes. Typed aiohttp/оба ARQ owners захватывают
handle до await. Полный aiohttp shutdown regression обнаружил и исправил Bot
session close до join: managed callback теперь раньше ОБОИХ aiogram callbacks;
UNKNOWN останавливает всю последующую disposal chain, unmanaged order прежний.

Checkpoint A653ca4a→B8cec68d:

- [Backend150236395434](https://github.com/nmetluk/whois-watcher/actions/runs/48856601037/job/150236395434)
  SUCCESS2591passed/7dedicated-native skips527.52s. Все три real PG/Redis roles,
  producer→listener→fresh CLI, peer/proc/rename/client death/threads/slots/path/
  cancellation и все9 полных lifecycle cases прошли на Linux. Committed head/
  index/Redis changes видны, borrowed pool/business session после stop доступны.
- [WebApp150243729604](https://github.com/nmetluk/whois-watcher/actions/runs/48856601037/job/150243729604)
  SUCCESS: actual Node22.23.5/npm10.9.9, lint0/417tests/tsc/build/icons.
- Handoff48856601048 и VDS48856600997 SUCCESS того же8cec head. Initial auto CI
  отменён в queue: все3jobs steps=[], native controller не запускался. Сначала
  backend, затем WebApp, только потом native. Cancel не считается green.
- Local PRE-later-inode-fix frozen3.11 full unit2389passed/7Linux-only skips126.61s;
  fresh signed strict-warnings2passed отдельно на3.11 и3.12. Mac kernel doubles
  не объявляются Linux proof.

## Подтверждённый SAME-lock inode gap и narrow fix

Локальный isolated shipping listener + real flock/autospec observer: пока первый
FULL жив, переименовать .probe.lock и создать другой valid owned regular0600 по
тому же имени. До fix второй FULL стартует: await_count2 вместо1. Поздние fd checks
дают UNKNOWN, но не предотвращают второе admission. Это существующий Q9 guard,
не новый feature/security boundary или новый permission gate.

Owner теперь держит UNLOCKED FD исходного SAME файла на весь listener lifetime.
Owner path/metadata/inode checks выполняются до admission и positive send; FULL
самостоятельно открывает/захватывает свой authoritative fd до actual cleanup.
Нет второго файла/lock/flock/FD handoff. Test восстанавливает только своё точное
исходное entry для independent valid positive/cleanup control.

3.12 narrow94passed/7Linux skips11.14s;3.11 same94passed/7skips9.71s. Mutation
удаляет ТОЛЬКО lifetime capture→await_count2 vs1, затем source восстановлен,
удалён только собственный module pyc. Ранее echo/slot/actual-thread-join mutations
также чувствительны и восстановлены. Mypy201/hooks/validate146/diff green.

## Native8cec — фактический следующий отказ

[Native150245934149](https://github.com/nmetluk/whois-watcher/actions/runs/48856601037/job/150245934149),
attempt4: **1failed/4passed1648.66s**. Не full release success. Оба genuine revised
source653ca4a/8cec68d построены; early real Nginx topology/two loopback static HTTP,
OCI/load/readback и baseline PG migration round-trip достигнуты. Все3 runtime
roles фактически400000000/402653184/Pids128; baseline/migration/down/roundtrip/
chart helpers250000000/402653184/Pids128. Exec делит quota своей роли, не отдельную
per-process0.25. Helper phase до roles configured0.95CPU, это metadata, не peak.

Cold first actual ARQ chart:29698ms/60000,1completed/0failed/1expected photo,
normal PNG1428x918/57038bytes, sha256be0f25dc50d8fb1ad8687ca7b845008f62f0fdcbe959da1611ec17e1efcfea26.
Helper life19:56:20.646767411→19:58:12.113304107UTC — не job wall29.698s.
Bootstrap `_readiness(worker,scheduler)` и `_readiness(bot)` вернулись до входа
в rehearsal_plan/continuity; исходные role-specific policies/лимиты сохранены.
Worker/scheduler renewal не является доказательством отдельного bot renewal:
bot initial snapshot рассматривается отдельно, как уточнено архитектором в Q10.
Per-role measured success counts не напечатаны — не выдумываются. Новый bounded
owned-only success log переиспользует ТОЛЬКО уже возвращённые samples (roles,
elapsed,renewed), без extra FULL/key/payload/меняющегося shipping wire.

Следующий фактический отказ: `docker exec <owned-bot> python
/controlled/continuity.py seed` превышает прежние30s в rehearsal_plan, ДО backup/
rollback/recovery/047 consume. stdout/stderr пусты. Host docker-client returncode
-9 вызван subprocess.run timeout cleanup; это НЕ доказательство OOM/смерти remote
exec/sole CPU cause. Прямых новых FULL/runtime/prod diagnostics не запускалось.

Job setup19:33:20UTC; controller work19:33:40.644285; cleanup20:02:32.750060;
4pidfd-bound descendants exited; controller exit20:02:41.312580; job complete
20:02:47. Natural failure до35min work/40min hard. Nominal5min reserve не minimum.
OwnedSandbox reconciliation вернулся без cleanup exception; нового независимого
post-job daemon probe нет. Historical db6a UNKNOWN остаётся отдельно UNKNOWN.

## Routine fixture adaptation и следующие gates

`continuity.py` eager imports publisher/consumer/lookup/bot graph до mode dispatch,
хотя seed/snapshot нужны только ORM/repositories. Fresh-process regression RED на
unused arq import; consumer-only imports перенесены внутрь consume, все SQL/rows/
actual publication/stale-consumer assertions и30s unchanged. GREEN0.37s(3.12)/
0.38s(3.11). Это import control, НЕ proof runtime30s или sole cause timeout.
Fixed stage/timing stderr без SQL/env/row data отделит import/seed/snapshot/consume;
wall начинается после imports, CPU process-total явно подписан, не смешивается.

Текущий later source дополнительно:3.12 release/chart/transport/auth357passed/
7Linux skips28.02s, Ruff/Black green. Он требует нового genuine A(code)/B(docs),
Linux exact-head component/PG/Redis, WebApp и полного unchanged native matrix;
предыдущие результаты не переименовываются как proof нового source.
Только затем ready/CLI submit→status/session commit→full final-SHA CI→review.
Source/caps/policy не расширяются; no self merge/done/production/next task.

## Текущая revised pair

A(code) `91acbc9758fae12105cb1f8d2cf3f2637bdfb814` включает lock/fixture corrections
выше; непосредственный B(docs/evidence) сохраняет тот же source. Оба будут real
OCI candidates из HEAD^/HEAD, не source replacement mounts/old production proof.
Exact-head Linux/backend/WebApp/native/code/final CI этой pair пока PENDING.
Initial auto CI остановить в queue, components проверить до нового heavy run.
Task CLAIMED, PR DRAFT, validated_head_sha отсутствует; прежние checkpoints выше
не объявляются верификацией91acbc9/later source. Full guards/лимиты сохраняются.

## Следующий checkpoint — 2026-12-12

277806e Linux backend150273337686 SUCCESS2593/7 in634.34s, including lifetime
lock replacement/import control/all3 real PG/Redis roles. WebApp150282189339
SUCCESS417/lint0/types/build/icons on actual Node22.23.5/npm10.9.9. Full local
frozen3.11 current-source unit2391/7 in128.99s. Handoff/VDS green.
Native150284344892 failed1/4 in2021.98s at public_auth/rollback_failed: real401
JSON correct, owned Nginx fixture omitted the documented API no-store map.
Seed/backup/schema/reset/static ack recovery now reached; full release still not
green. Ordinary fixture projection correction and strict guard regression are
source-backed; no product auth or smoke weakening. [Exact evidence and separate
Q114-10 CI-window request](2026-12-12_task-0114-native-window-question.md).
Requested50/45 is NOT approved/applied; current40/35/all smaller bounds unchanged.
Same claim/draft, independent checks continue; no submit/validated SHA/deploy.

## Q114-10 approval implementation — 2026-12-12

[Explicit decision](https://github.com/nmetluk/whois-watcher/issues/113#issuecomment-7635486694),
main0477c11 ordinary merge c7feff6. Preserve original question/history above;
only current total CI values now hard50/work45. Source operational diff is exactly
ci.yml release-contract timeout40→50 and ci_release.py work_budget default35→45min;
comments/docs follow. Other jobs, per-operation/download/probe120/10/20+3/HTTP16/
cold-chart60s, CPU/memory/Pids/pins/runner/daemon/credentials/production unchanged.
No new timer/framework/cache/parallelism/trust shortcut. Existing0.03s actual
timeout/cancel/restore/cleanup controls remain. Full BOTH-scenario matrix and
genuine revised A/B/code/final CI still required; no acceptance/guaranteed fit.

Current Q10 source controls:3.12 tool-bootstrap/smoke/topology/resources66 passed
in3.25s;3.11 tool-bootstrap/smoke14 passed2.46s, including unchanged bounded0.03s
timeout/cancel/signal restore/owned cleanup. All-files hooks/validate146/diff green.
Only two operational values changed; source/components will precede next heavy
native. Full NoStore-fix local3.11 unit2392/7 in127.70s at2f6d source, not a new
native proof. Product role/SQL/IPC code and all smaller bounds remain unchanged.

Current genuine A(code) `f9f7ea217368409bd67f7087b5b9411a38833e59` includes the
explicit Q10 timing-only change after ordinary main merge. Immediate B(docs)
retains it. Before heavy:2f6d Linux backend150314476632 SUCCESS2594passed/7native
skips503.44s, including strict no-store positive/negative control. The src/tests/
webapp/scripts-release_lib Git trees are bit-identical between2f6d and f9f7ea2;
only two CI operational scalars plus comments/docs changed, and current0.03s
timer/cleanup components passed66(3.12)/14(3.11). This is component/source evidence,
not an already-green f9f/later full CI. Native uses BOTH genuine revised sources,
unchanged complete matrix/quotas/smoke; normal full current-head CI will verify
the new50/45 window as well. Claim/draft remains until ALL code gates succeed.

## Current exact-head native outcome and Q114-11 — 2026-12-12

[Detailed evidence/question](2026-12-12_task-0114-continuity-import-question.md).
Current9bc backend2594/7 and frontend417/lint0/types/build/icons green. Native
repeat150329132131:1failed/4passed2554.97s, existing30s continuity consume cold
import timeout; first rollback/strict no-store smoke and second ACTIVE/roles/SQL
snapshot reached, post-restart receipt/stale consumer NOT reached. Not45min
controller timeout;4owned pidfd descendant exits/normal cleanup before hard50.
Request narrow consumer lazy import AFTER SQL receipt guard, outside existing
Q9 touch list; source NOT changed pending architect decision. Same claimed/draft,
no submit/validated SHA. Historical db6a UNKNOWN remains separate.
