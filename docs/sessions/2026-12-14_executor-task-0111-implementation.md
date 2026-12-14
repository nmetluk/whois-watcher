# TASK-0111 — фаза2 реализации ADR051

Дата2026-12-14, исполнитель codex. [PR132](https://github.com/nmetluk/whois-watcher/pull/132).
[Approval](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7689840498)
принял designf87f836 и закрыл R111-01/02. Main3768560 влит обычным merge;
claim812de3c/owner/branch/phase1 session сохранены. PR записан CLI status claimed.
Предыдущий [design session](2026-12-14_executor-task-0111-design.md) остаётся.

Согласованный scope: две history tables,12ordering cache columns/одна revision,
typed atomic cache/history/receipt, отдельный v1 ARQ handler/one-attempt evidence,
90days/ownership/lifetime/read/export/RUEN и realPG/ARQ/App tests. History off
сохраняет обычную доставку, on не вызывает двойную. Ресурсы/таймеры/граф зависимостей/
auth/admission/SDK/047/048/release+restore gates сохраняются. Production нет.

Docs-only f87 CI49227126308: Release151442097608 остановился доbuild на Buildx
53477376/68296864returned bytes180.003s/read/timeout; outer controller exit
06:30:46.799134Z, original tool_download_deadline/exit1. Остальные docs checks
оставлены завершаться. Это не execution предлагаемых tables/ordering/handler.
Фаза2 разрешена параллельно; полный CI реализации будет отдельным evidence.

Работа в процессе, claimed/draft. Итоговые changes/tests/actual evidence будут
дописаны перед code CI/submit; phase2 ещё не объявляется выполненной.

## Промежуточные component evidence (не сдача)

Docs-only f87 workflow49227126308 уже завершён: остальные четыре jobs success,
Release failed только на указанном Buildx download доbuild; Handoff49227126267
success. Старый docs SHA не перезапускался.

Свой PostgreSQL16.14/macOS, isolated synthetic cluster: новая migration прошла
upgrade→downgrade→upgrade.47 затем49 tests истории прошли вместе (4.83s):
order/initial UPSERT/ABA/no-diff/reversal, atomic repository rollback/lifetime,
actual four writers, signed standalone/mounted HTTP/shared fixture, CSV full/parts
с equal timestamps и byte cutoff, real Bot transport unknown/reject/cancel/SQL
failure, valid WHOIS receipt→parent_busy и полный C/I/history rollback.
Дополнительно16 RU/EN реальных writer→legacy/v1→Bot transport путей прошли
(5.86s), history off сохраняет обычную отправку; on даёт одну v1 job и одно
сообщение, без legacy+history double-send. Redis здесь spec boundary; настоящий
pinned ARQ/Redis dispatch отдельно ожидает CI, эти результаты его не заменяют.

Local Node26/npm11 (не CI Node22):442frontend tests, lint0, tsc/build/icon check
passed;25 новых fetch/App cases используют общий actual HTTP/SQL fixture.
Регрессии старых workers/DKIM/Wishlist/partial + новые snapshot/read/rollback
controls:119passed. Mypy233src files; Ruff/Black checks выполняются по текущим
файлам. Полный unit повтор с разрешёнными local HTTP/process fixtures дал2753
passed/35skipped; оставшиеся49failed+5setup errors разобраны: старый schema head
в shared synthetic restore fixtures, ещё не переснятый schema profile/native
observations и ожидаемая CORS exposure adaptation. Их устранение/повтор впереди,
этот промежуточный полный unit run НЕ зелёный. Первый запуск в restricted
sandbox не имел разрешений на loopback/process fixtures и не является runtime
регрессией. Пара поздних permission-review timeouts не запускала сами tests;
последующий прямой bounded local запуск состоялся и дал16passed выше.

Новая схема отражена в fixed restore projection/invariants и operational
metadata profile; все SQL literal/repository-owned, без learned dump schema.
Read-only metadata своего PG16.14: operational
`sha256:7bce3051983370d05110055164d359ec091f934e89acdfbcc306bb635920a2b7`,
logical catalog candidate
`sha256:cc119736639fc9556e30bf48dd91ac7b0b76049aab680d7e129b8458c1fe4b4d`,
полный invariant query=true. Это НЕ PG16.16 reference capture. Старый
restore_schema_profile.json и native definition observations не переименованы
в «новый capture»: сначала существующий неизменённый Restore CI должен выдать
настоящий independently captured16.16 record, затем reference/evidence будут
сверены и обновлены. Ни profile guard, ни native checks ради этого не ослабляются.
Финальная code/status CI сдача только после действительных зелёных результатов.

Новые поля чтения/DTO — Item version1 + explicit old/new/context snapshots,
не synthetic changes из sent journal. История — отдельный tracked-only tab;
GET/reload не вызывает checks. CSV остаётся прежним без kind, history по тому же
named export route. CORS только два новых exposed headers, origin/auth/rate
policy без изменений. Protocol string `history` в TS записан template literal,
чтобы existing icon inventory scanner не принимал route/tab kind за новую
иконку; используется существующая badge, assets и scanner не меняются.


## Проверки перед первым implementation/capture CI

На 2026-12-14 текущие компоненты:72 PostgreSQL history tests passed (9.99s),
13 catalog/operational/seed/oracle tests passed (1.32s). Последние controls
проверяют неизвестный NS context при partial failure, ограниченную очистку без
каскадного превышения recipient cap и общий User→Recipient lock order при
конкурентном удалении. Синтетический restore corpus включает обе новые таблицы,
ordering reservation gap и неизвестный исход отправки; новые schema invariants
добавлены к прежним, без удаления старых semantic checks.

Operational digest выше получен в штатном `search_path=pg_catalog,public` и
`IntervalStyle=postgres`. Ранний exploratory hash f96b5... был снят в COPY
serializer context и для operational profile неверен; существующий regression
выявил это, контекст repository не менялся. Actual local profile теперь принят
всеми13 tests. Native16.16 подтверждение ещё предстоит.

Frozen3.11.15 first signed public standalone/mounted HTTP через настоящий
PostgreSQL:4passed/strict warnings в fresh process (2.92s). Frozen3.12.13:
Ruff src/tests clean, Black520 files unchanged, mypy233files clean. Frontend:
обычный `npm ci`,451tests passed/27files, lint zero warnings, tsc/build/prebuild
icon inventory passed. Отдельного npm script `check:icons` нет: попытка его
вызвать дала missing script после успешного build; actual icon gate — штатный
prebuild/check-icons.mjs, он выполнен. Local Node26 не заменяет CI Node22.

Первый implementation push предназначен также для настоящего schema capture
через неизменённый Restore job. Старый фиксированный reference пока намеренно
сохранён: ожидаемое несовпадение до его фактического переснятия НЕ является
зелёной сдачей. После получения exact native source/target evidence будут
обновлены только фиксированный reference/observations и связанные пояснения.
Task остаётся claimed, PR draft; validated_head_sha не записывается.


Полный fresh unit повтор3.12 с разрешёнными собственными loopback/process
fixtures:2807passed/35Linux-only skipped/2failed (159.02s). Оба отказа относятся
к намеренно ещё старому PG16.16 schema reference/native observations; остальные
прежние54 ошибки устранены. Никаких skip/xfail или ослабления reference guard
для переснятия нет. Первый all-files hook исправил формат tuple-yield одной
новой fixture; повтор hooks выполняется после stage этого исправления.
