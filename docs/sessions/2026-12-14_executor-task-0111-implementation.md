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


Публикация b4b8dcb(A)/672683a(B) вместе: full CI49259785961,
Handoff49259785897. Hooks all-files после исправления formatting passed.
В fresh3.12 strict signed HTTP повторе4passed (2.20s). Чувствительность
accepted-order guard проверена без изменения файлов: in-memory mutant
accepted<ticket→0<ticket в двух методах допустил старую запись; targeted DNS
late/no-diff/reverse regression упал именно на `assert not accept(old)`.
Обычная версия ранее прошла в72PG; mutant не опубликован.

Во время уже запущенного CI отдельно уточнена проекция nullable массивов:
старый SQL NULL сохраняется как unknown/null, а observed [] как пустой список,
вместо `old or []`; current diff/first-fetch/notification policy не меняются.
Постоянные controls на реальных ORM DNS/WHOIS/email: оба случая NULL/[];
7snapshot tests3.12 и21snapshot/read tests3.11 passed. Actual writers/delivery
после проекции24PostgreSQL tests passed (11.47s), mypy233files clean. Эти
последние правки пока только локальные; не приписываются CI672683a и будут
опубликованы после завершения started native вместе с capture/evidence.


## Q111-CI-01 — capture bootstrap требует решения

[Точный вопрос/вариант](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7694810534)
передан архитектору ДО изменения scripts/workflow. Restore151550574606
actual672683a:69passed/1failed16.70s (42s wholejob), profile_version в
reference unit; `-x` завершил общий pytest до tests/restore. Docker/PGcapture
не запускались. Owned cleanup CONFIRMED10:01:08.154593UTC; controller exit
10:01:08.154691UTC/exit1. Initial план unchanged CI capture оказался ошибочным
из-за порядка tests. Новый fixed reference/provenance не выдумывается.
Current Release/остальные jobs оставлены завершаться. Последующие EOF у GH
log-fetch/watcher — локальные сетевые ошибки чтения, не CI rerun/verdict.

## Review R111-03–06

[Решение/temporary capture approval](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7694882525)
разрешило точный reorder, без новых ресурсов/таймеров/гейтов. До завершения
started workflow новый push не выполняется.

Постоянные real PG→worker→actual Bot/journal regressions воспроизвели
R111-03: старый projector395bytes дал1SendMessage вместо0, standard65536
positive прошёл (in-memory HEAD function, файловый mutant не публиковался).
R111-05: width4 превратил quarantine в quar/Pydantic error,1024positive прошёл.
R111-06: issuer-only и combined width4 дали неправильный ssl_not_after_change,
прочие standard/expiry positive прошли. Первый локальный тестовый запуск
дополнительно обнаружил незарегистрированную зависимую fixture и повторный
autospec уже mocked resolver; исправлены сами fixtures до смысловых red/green.
R111-04 actual signed HTTP обоих factories:3events/ID1234567 и bigint max-1,
fullCSV200, первая filtered part400; причины — length512 старой verbose формы.

После исправлений20 review cases прошли (6.25s), затем29cases вместе с прежними
DNS/HTTP/partial/ownership guards (7.36s). SSL теперь проверяется наRU/EN,
issuer-only/expiry-only/combined и width4/1024; current original flags
сохраняются даже при совпадающем display prefix. Без новых columns/миграции:
changed_keys — closed JSON metadata unreleased v1. Cursor compact aliases
сохраняют прежний guard512 и full bigint+microsecond window. Все3части
HTTP экспорта совпадают с full CSV по порядку/составу, без потери последней
доставленной строки. Enum полностью omitted+unavailable, cache/accepted=2/2
и1publication сохраняются. Дополнительные26 snapshot/read unit controls
проходят, включая array-limit1 для двух fixed SSL change flags.


Первый implementation workflow49259785961 завершился штатно без моей отмены:
WebApp build/browser/Handoff success; Restore expected old profile failure;
backend151550574507 cancelled после20min, последняя запись — первый real ARQ
history case FAILED, traceback не успел выйти до остановки job. Это НЕ зелёный
ARQ proof. Точная причина пока не установлена: добавлены bounded single-job
worker controls (max_burst_jobs1/actual join in finally, test-only wait30s),
production job60/970/Redis policy без изменений. Следующий CI должен дать
исходный failure вместо бесконечного burst/незавершённого cleanup; не xfail.

Release151550574546: tools все verified, затем22passed/1failed1275.86s,
managed worker IPC FileNotFoundError/exit2/readiness_fatal; resident capture
read/records[] worker+scheduler. Это не socket timeout и не успешная готовность;
причина FileNotFound ещё не доказана.4pidfd-owned descendants exit proof;
controller exit10:19:57.399058UTC. Ни сроков/ресурсов, ни probe predicates
для этого не менялось. Точный исход сохранён отдельно от historical UNKNOWNs.

R111-05 lower-bound refinement после чтения полного inline: конфигурация
snapshot512..65536, default прежний64KiB; SPF omission/privacy структура сама
требует405bytes, поэтому старые395 не являются общим безопасным минимумом.
1/287/395/511 отвергаются до worker;512 представляет все current writer
структуры/controls. Старый395 red сохранён, новая48-case DNS matrix использует
512/default, A/AAAA, same/changed/unknown NS, muteoff/on,RU/EN.62 review cases
прошли18.96s. При sameNS/muteoff sender явно поясняет неизменность и доступные
имена, при muteon ноль отправок; fixed flags не уступают место display values.
Новые enum/date omission и configuration controls:31unitpassed3.12. Frontend
452tests/lint0/types/build/icons passed. Q111-CI-01 временный diff — только
перестановка2paths вci_restore; перед итоговым code CI будет полностью удалён.

Review-fix code `cef75c103b66e464fafb5b05b56548c9dd65029c`:
полный локальный набор истории138PostgreSQL passed/2realRedis-only deselected
(28.27s);31 snapshot/read unit controls на каждой frozen3.11/3.12;
452frontend/lint0/types/build/icons и all-files hooks clean. Новый511lower-bound
negative не ослабляет старый defensive projector guard: invalid config через
model_copy используется только в отдельном direct-call test, штатный constructor
проверяется отдельно. Исходный projector672683a in-memory при НОВОМ допустимом
минимуме512 снова дал2неправильные отправки (RU/EN AAAA sameNS+mute), тогда как
4changed/unknown positive cases прошли; файлы mutant не менялись/не публикуются.
То есть повышение нижней границы не маскирует R111-03: исправление fixed facts
необходимо и чувствительно проверено при актуальном допустимом минимуме.

Парный docs commit не меняет schema/runtime: обе genuine A/B версии содержат
все исправления и тот же temporary capture controller. Новый CI должен получить
actual PG16.16 capture и честные Redis/ARQ/native исходы; до них claimed/draft,
без validated SHA/submit. Старый672683a целиком завершён, не отменялся и не
перезапускается. Его неуспех не выдаётся за исправленный новым source.
