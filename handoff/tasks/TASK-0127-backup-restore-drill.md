---
id: TASK-0127
title: Автоматическая проверка восстановления бекапов
status: done
milestone: service-core
adr: 050
area: code
depends_on: [TASK-0114]
branch: task/0127-backup-restore-drill
owner: codex
session: docs/sessions/2026-12-12_task-0127-review-fix-r127-04.md
pr: https://github.com/nmetluk/whois-watcher/pull/116
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/115
validated_head_sha: 0d954889f71b3ec1fa97203ec66a0d2431485b9f
merge_commit: d4773d86bb8dba41f42db515a27264d1c0454940
---

# TASK-0127 — Автоматическая проверка восстановления бекапов

## Цель и контекст

Периодически восстанавливать настоящий custom-format dump в отдельный временный
PostgreSQL и проверять схему/инварианты. `pg_restore --list` подтверждает только
читаемость каталога и не считается восстановлением. Рекомендация принята
владельцем 2026-12-08; [план19](../../PLAN_service_development.md) сохраняется.

Предпосылка TASK-0114 принята: [PR114](https://github.com/nmetluk/whois-watcher/pull/114),
merge `d399e983c0df199ce7a243890e676ce70464ddee`,
[acceptance](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6311031413).
Это код в main, не production deployment или разрешение на restore/adoption.

## Текущее назначение — ФАЗА2 после accepted-design gate (2026-12-12)

[Design gate6311607906](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6311607906)
принял docs `c1df9458826b7d024955381a3fd489dd967e8caa` и D1–D6/G1–G3 с
binding уточнениями ниже. [PR116](https://github.com/nmetluk/whois-watcher/pull/116)
остаётся открытым, не merged/done. Все4 actual checks точного c1 SUCCESS:
[CI48940204553](https://github.com/nmetluk/whois-watcher/actions/runs/48940204553),
[Handoff48940204645](https://github.com/nmetluk/whois-watcher/actions/runs/48940204645).
2647backend/417frontend/25native2649.66s — существующий baseline0114,
**не proof нового restore**. Initial Buildx download120s failure/unchanged retry
и historical UNKNOWN сохранены отдельно. Product bytes фазы1 неизменны.

Сохранить existing claim e42d3ae/branch `task/0127-backup-restore-drill`/draftPR116/
phase1 session; **не новый claim/branch/PR**. Интегрировать свежий approving main
обычным merge без потери branch claimed metadata, claim/history/старых sessions.
Main open metadata не отменяет опубликованный branch claim. В branch перенести
все binding решения в ADR050/design→accepted-design, новый phase2 session/STATE,
затем реализовать. Accepted-design не означает accepted implementation.

Канонический proposal/конкретизации:
[design c1](https://github.com/nmetluk/whois-watcher/blob/c1df9458826b7d024955381a3fd489dd967e8caa/docs/restore-drill-design.md),
[Response+G1/G2+triage](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646089263),
[D1/D4/G3 decision](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646635657),
[G1/G2 review](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646790951),
[G1 residual decision](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7646930840).
При расхождении draft c1 с этими bindings действуют это task и gate review.

### D1–D6 — одобренные границы реализации

- Один default-off typed async dispatcher → закрытые drill/status/retire
  операции существующего private Linux agent; portable stdlib control/framing,
  без второго generic release framework, произвольных команд/SQL/DSN/target.
  Private operator-owned profile/hash — identity, не новая signature scheme.
  Default-off не создаёт snapshot/oracle/SSH/restore workload.
- D1: ordinary собственный directory без group/other write (включая0755)
  допускается независимо от enrichment. New partial/archive0600+atomic completion,
  private companions в отдельном0700 store. Unavailable enrichment не отменяет
  readable ordinary backup, даёт eligible=false; максимум ОДИН pg_dump, не второй
  fallback после попытки/UNKNOWN. Не chmod/chown-repair старого store.
- Одна keep36 ordinary collection: safe own no-follow regular nlink1 файлы
  закрытых legacy/new имён, включая legacy/no sidecar и новые eligible/noneligible;
  mtime_ns descending+basename tie. Exact inode/UID/type recheck перед удалением,
  безопасно связанный companion/key отдельно, absent допустим; unsafe entries
  retain/report. Нет отдельной unlimited legacy коллекции. Legacy не становится
  drill-eligible. Export pin archive/manifest/key FDs переживает обычный unlink,
  не rewrite/truncate/reopen-by-name. Same exported snapshot для dump+oracle,
  stable source identity/schema/head/TOC/hash; manual049 backup/3600/original
  recovery snapshot — отдельный контракт, drill receipt их не заменяет.
- D3: durable private fd exclusion/journal, run/resource nonce/intents/actual
  PID+start barrier/CID/config/image до эффектов; один run, UNKNOWN блокирует новый.
  Реальный child/thread join и exact-own cleanup до VERIFIED; ambiguous create/
  work/commit/cleanup не replay/TTL unlock/discovery по имени. Status readonly,
  retire только explicit reviewed с exact evidence, не general repair/prune.
- D4: actual pg_restore single transaction/exit-on-error/no-owner/no-acl в НОВЫЙ
  independent cluster, NEW read-only connection после restore; без --clean/
  --create/upgrade/repair/application/ARQ jobs. Fixed18 relations/columns/PK/type
  catalog profile из reviewed миграций20261211_freshness+047/048; compiled full
  signature получить на approved own synthetic baseline и записать source/head/
  command/hash, не брать arbitrary SOURCE за эталон. FK/ownership/sequences/
  intent/batch/receipt/legacy metadata и source preservation checks обязательны;
  expired leases/retention gaps/NULL/no_https не объявлять corruption/freshness.
- Serializer **pg16-rowjson-copy-v1** из Response обязателен: explicit ordered
  columns/PK (text C), fully qualified fixed query, binary COPY одного row_to_json
  text field, exact header/length/trailer/UTF8 bytes без client JSON/float rewrite.
  SOURCE и TARGET SET/verify UTF8, UTC, DateStyle ISO/YMD, IntervalStyle iso_8601,
  extra_float_digits3, bytea_output hex, lc_numeric/monetary/time C,
  standard_conforming_strings on, row_security off, search_path pg_catalog.
  Exact server_version_num160016/supported types; unsupported честно. HMAC-SHA256
  domain/table/profile separation + exact COPY bytes/counts/caps; не chunk hashes
  или частичная выборка под видом full fidelity. Ограничения/cap fields из design
  сохраняются: archive64MiB, sourceDB128MiB, oracle128MiB/1m rows, row1MiB,
  metadata64KiB, diagnostics256KiB, private spool/free-space bounds.
- D5: daily02:30UTC/default-off/no run_at_startup/no automatic replay/maxtries1
  restore, deterministic day/profile run ID. Last dispatch/agent attempt/verified
  success — разные поля. Redis telemetry не ownership/durability; lost/down/stale/
  UNKNOWN честные RU/EN/admin/dedup, no raw row/WHOIS/notes/SQL/stderr/DSN/key logs.
  Success только после actual oracle И cleanup; retained receipt30d/max128/latest,
  unresolved UNKNOWN не age-prune. No-channel не означает execution success.
- D6: meaningful synthetic positive/negative/rotation/ownership/concurrency/
  timeout/cancel/cleanup/status guard sensitivity; source unchanged в quiescent
  fixture. Существующий0114 full native/backup/auth/rate/active Limits/SDK/047/048
  guards и dependencies/locks/assets/VDS policy сохранить. Не0065/offsite/crypto,
  не models/migrations/new tables/cron-role split/другие dependency refresh.

### G1 — exact client, закрытый путь и принятый residual

Разрешена только строка `openssh-client=1:9.2p1-2+deb12u10` в существующем
Bookworm runner apt install, --no-install-recommends/existing signed repos.
Primary metadata verified: amd64993532bytes/SHA256
`42c250b8b9110382488c53c066a960bc564ddac2cb9e449f47b6cdbb5fc1cb60`;
arm64934580bytes/SHA256
`72f7cb7eb432038a62cd89e0552b352a514e880fe3907e73dc50ca2ef6d088d7`.
Actual apt delta/dpkg/ssh-V/effective ssh-G/runtime compatibility записать, не
считать metadata solved graph. Missing exact version/conflict → вопрос, не
silent repin/new repo/sid/trixie/source build/SSH server/agent/installer.

Полный closed argv/profile delta из Response обязателен: -F/dev/null/publickey
only/dedicatedEd25519/strict pinned known_hosts, compression/GSSAPI/delegation/
hostbased/keysign/X11/tunnel/mux/forward/exec/DNS/key learning выключены, closed
host/user/port/path syntax, private read-only keys/profile, sanitized env.
Только operator-controlled registered049 endpoint, не public/user/third-party SSH.
Unsupported option/config/profile fail unavailable, не omitted unsafe fallback.

**G1-R01 (CVE-2026-60002 rekey memory lifetime) и G1-R02 (negotiation14145)
приняты как явные residual для default-off v1.** Pin/UpdateHostKeys не исправляют
60002, malicious initially authenticated peer не объявлен безопасным. Не делать
security-clean/zero-known OS claim из Python/Node audit. Component-separated
primary advisory matrix/OS dependency delta оставить в ADR/design/session/STATE;
отдельный0129 перепроверяет их и новые distro/upstream fixes. Patched exact
replacement, если понадобится, — только новая metadata/compatibility decision.
Production enable требует отдельного owner-authorized actual endpoint/server
package/backport/effective forced-command/no-forward/no-tunnel/key admission;
неизвестный sshd не считается исправленным client options. Никаких host edits
или real SSH/probes/key provisioning этим task не разрешено.

### G2 — exact fixture и разрешённые capability tests

Approved PG16.16 Bookworm/C/UTF8/libc/server160016, UID/GID999 явные; image
Config.User отсутствует, поэтому actual --user999:999/inspect обязателен.
Index только metadata:
`sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37`.
Native execution v1 **linux/amd64** direct manifest
`sha256:d755a91aff87574a57060f86ecc0d55f83ccb51ceec6ec6f904c1210d018d998`
(3453bytes), config
`sha256:76500a7555b1f245546af93974bb208366013cf537fa3038f0bdd493efe0c612`
(10165bytes). Arm64/v8 metadata verified, НЕ native execution admission:
manifest `sha256:a5891b08b971e6763d167887261f5586089a91ca57443437ba73cfbf72ac7776`
(3455bytes), config
`sha256:7c95c8328f1eee2ceb332c907cdb390e0375ed12fe12d35d64a3a3a124bcec66`
(10179bytes). Не новые QEMU/binfmt/emulators/runners. Portable control не native
runtime proof. Разрешена загрузка только admitted public exact CI fixture через
существующий endpoint/store, no tag/registry fallback агента или prod pull.

TARGET: новая независимая cluster identity; read-only rootfs/cap-drop ALL/no-new-
privileges/normal sandbox/network none/no ports/no extra network/anonymous volume/
source mount или source creds/Docker socket. Actual0.50CPU/1GiB/Pids128,
PGDATA tmpfs512MiB/socket8MiB/tmp16MiB owned999 mode0700. Только exact own sealed
archive FILE0444 bindRO под private host spool0700; оригинал/key0600 не монтировать
и не chmod. Fixed non-root initdb/start/argv, target-only pwfile/stdin0600, не
секретыargv/env/log/root init/chown. Actual tools/locale/libc/image/config/mounts/
network/caps/CID proof BEFORE restore. Unsupported → evidence gate, не privilege/
resource/deadline/daemon workaround. Existing containerd descriptor adapter и
independent graph/ID checks reuse, manifest/config не смешивать.

SOURCE fixture: SAME pinned image/C, .50CPU/512MiB/Pids128/data tmpfs256MiB.
Redis fixture .10CPU/64MiB/Pids128/maxmemory32MiB/no persistence/own tmpfs.
Только ONE OWN ordinary bridge для synthetic SOURCE+Redis, random127.0.0.1
bindings; TARGET не член/none/zero ports. Exact network/CID intent/ID/membership
и cleanup как049, не internal-only+published ports (Q114-05). Configured sum
1.10CPU/1600MiB не host-wide quota guarantee. Existing app Compose/0114 source
image/topology/runner-unit/daemon/provisioner/host policy не менять.

### G3 — одобренные длительности, actual ARQ и новый CI job

Backup direct+same-name cron timeout660; новый restore direct+cron960/maxtries1,
global/остальные execution timeout60, прочие schedules/retries/queues/roles
не менять. Agent900 включает work840/cleanup<=60; phase min(parent remaining,
receive120/create30/start60/restore360/inspect120/emit5). Producer work600 включает
snapshot/dump/hash/TOC/oracle и cleanup<=60 отдельно; oracle aggregate60/query5/
lock5. No second full budget при poll/reconnect, no fit/SLA guarantee.

**ARQ0.28 upstream maximum-derived in_progress TTL970s для ВСЕХ jobs**, включая
при default-off с unconditional registry, принят явно. Не прежний70s recovery;
не override/patch ARQ/private field. Effective Worker.functions после cron
перезаписи и actual direct+cron660/960+unrelated60 controls обязательны. Actual
Redis unrelated markerPTTL/normal finish/worker-loss tests без970sleep, fake
success/чужих force-reset. SQL047 worker lease120/receipt/epoch/reconcile остаются
отдельной authority: marker expiry/absence не completion и не70s recovery SLA.

Новый Restore drill contract CI hard30min/work25min включает setup/source+target/
tests, same VDS/fork routing/trust/permissions/concurrency/tracking/resource policy,
no publish/deploy credentials. Использовать существующие actual signal/ownership/
cleanup primitives, не новый timer framework. Existing Release contract60/55,
весь0114 native matrix и его меньшие HTTP/FULL/TTL/job/cpu/memory bounds прежние.

### Q127-01. Загрузка инструментов в Release contract

На `f22ff3b` закрыты замечания R127-01–04. Пять запусков CI на двух коммитах
достигли 120-секундного таймаута во время загрузки Buildx, BuildKit или Compose.
По имеющимся журналам скорость загрузки определить нельзя.
[Решение архитектора и границы изменения](https://github.com/nmetluk/whois-watcher/issues/115#issuecomment-7659093997).

В текущей ветке в `scripts/ci_release.py::download` задать общий предел **180 секунд
на один файл** для сигнального таймера и проверки по монотонным часам. При отказе
записать название инструмента из фиксированного списка, число байтов, возвращённых
чтением, ожидаемый размер, прошедшее время и фиксированную категорию ошибки.
Применяются прежние версии, URL, проверки размера и SHA-256 перед исполнением,
30 секунд на сетевую операцию и 120 секунд на распаковку. Время работы Release
contract ограничено 55 минутами при лимите задания 60 минут.

Проверить оба таймера, отказ при ошибке размера или хеша, состав диагностической
записи, передачу исходного исключения и восстановление обработчика сигнала.
После локальных проверок пройти полный CI с проверками релиза и восстановления,
выполнить штатный submit и проверить конечный коммит PR.

### Выполнение и сдача фазы2

Разрешён touch list design§8 + bindings выше: producer/repository snapshot+oracle,
async typed dispatcher/service/settings/limits/lifecycle/ARQ registrations,
closed drill/status/retire agent ops/restore control на049 primitives, truthful
ops/locales, exact client Dockerfile line/PG profile/new CI job, focused actual
PG/Redis/process tests/docs. Все I/O async в runtime, CPU/hash через owned
thread с actual join; SQL только repository-owned fixed whitelist.

Сначала перенести accepted-design/уточнения/triage в branch docs и записать новый
session, затем реализация с реальным synthetic dump→NEW cluster restore→NEW
connection и проверяемым oracle/cleanup. Не старые пользовательские dumps,
production/store/SSH/probes/ресурсные эксперименты. Не cancel started/uncertain CI
ради docs. При material departure сначала один exact Issue question/evidence/
proposed diff, не очередное расширение молча. Старые UNKNOWN не угадывать/чинить.

Task CLAIMED/PR DRAFT до реализации+полного code CI (старый c1 только baseline).
Далее ready/CLI submit, отдельный status commit, exact-final full CI включая новый
restore job И прежний0114 native/review; не повторять submit ради status SHA.
Не self-merge/done/deploy/следующие задачи.0065/0128/независимый0129/143/147 и
план19 сохраняются. Production enable/совместимость source/host всё ещё требуют
отдельного поручения и fresh verified manual backup049; volumes не удалять.

## ФАЗА1 — завершённая история постановки, superseded gate выше


Одна задача → одна новая ветка `task/0127-backup-restore-drill` → один draft PR.
Перед claim — свежий clean origin/main, инструкции и hooks. Существующие чужие
checkout/сервисы сохранить. Реализация будет фазой2 в этой же ветке/PR только
после отдельного письменного решения архитектора в Issue/task.

Сейчас разрешены чтение source/docs, первичных документов PostgreSQL/используемых
инструментов, существующие ограниченные offline regressions и подготовка
конкретного design. **Не создавать runnable restore/bootstrap/cleanup helpers,
новые сервисы/контейнеры/БД, новую cron-задачу или миграцию в фазе1.** Не запускать
dump/restore/deploy/probes по production/внешним адресам; не читать production
данные/реальные пользовательские dump-файлы. Обычный существующий CI, включая
неизменный native sandbox0114, сохраняется; запрет касается новых helpers и
ручных экспериментов, а не уже утверждённого CI.

Результат: `docs/restore-drill-design.md`, предложенный ADR со свободным номером
(проверить main и patches открытых PR), session в `docs/sessions/`, собственный
task/INDEX и STATE checkpoint. Diff фазы1 только docs/handoff. Task CLAIMED,
PR DRAFT, ADR PROPOSED; не submit/in_review/done/validated_head_sha до реализации.

## Что изучить и связать

- `src/tasks/backup_postgres.py`, `src/tasks/hourly_ops_report.py`, реальные
  callers/cron/FSM/DI и `src/config/settings.py`: формат/завершение/ротация dump,
  subprocess timeout/cancellation/cleanup, существующий статус Redis/admin.
- ADR042, [TASK-0065](TASK-0065-offsite-backup-hardening.md): офсайт/шифрование
  остаются отдельной open задачей. Не claim/закрывать0065 и не реализовывать
  offsite, crypto, дополнительные ниты или зависимые обновления в0127.
- ADR047/048/049, `docs/release-design.md`, `scripts/release_lib/` и
  `src/db/repositories/release_operational.py`: source DB identity, immutable
  manual backup receipt, schema checks, ownership/journal/unknown/cleanup.
  Переиспользовать подходящий контракт, не создавать второй release framework
  и не расширять private agent произвольными SQL/командами/DSN.
- `docs/deployment.md`, существующие PG integration/round-trip tests и CI
  VDS/fork/namespace/resource policy. Инвентарь source не называть production
  snapshot. Схема только от реального актуального single Alembic head.

## Один конкретный proposal для решения архитектора

Предложить один рекомендуемый вариант; дать точные поля/config/defaults,
process/state timeline, ownership и recovery, limits/слоты/ошибки/receipt,
touch list и воспроизводимую test matrix. Не оставлять реализацию выбирать
между взаимоисключающими вариантами без решения. Gate должен ответить на:

1. **Источник и неизменность dump.** Как выбрать только завершённый custom
   dump, связать hash/size/producer/DB identity/schema/time и исключить гонку
   с записью/ротацией; что делать при отсутствующем/изменившемся/усечённом файле.
   Разделить hourly backup и manual release backup: успешный drill не заменяет
   свежий обязательный ручной pre-deploy `pg_dump`, original recovery snapshot
   и его3600s gate. Не менять существующую ротацию/backup semantics молча.
2. **Изолированное назначение.** Новый собственный PostgreSQL16 cluster с
   отдельными credentials/network/DB identity и проверяемой принадлежностью.
   Приложение/бот/ARQ/scheduler из восстановленной БД не запускать; источник,
   production и сторонние сервисы из restore environment недоступны. Только
   явный свой свежий target; никаких user-supplied production DSN/volume reuse,
   `--clean` в произвольной БД или принятия старого ресурса по имени/возрасту.
3. **Выполнение и cleanup.** Реальный restore и проверка его результата,
   bounded time/bytes/disk/CPU/memory/concurrency/output до запуска, один
   идентифицированный run/child, timeout/cancellation с join фактического
   процесса. UNKNOWN сохраняется, не automatic retry/guess cleanup. Exact
   ownership IDs/credentials/paths фиксируются до эффектов; удаляются только
   доказанные собственные временные ресурсы. Никаких prune/broad scans,
   host/daemon/runner policy, privileged или обхода tracking/isolation.
4. **Что означает success.** Не только rc0/list/наличие таблиц: явный schema
   profile/ожидаемый Alembic head и repository-owned read-only data checks,
   включая047 intents/receipts/epochs/batch relationships и048 metadata checks,
   FK/ownership и сохранность source. Выбрать bounded проверки без вывода PII,
   WHOIS, notes/секретов или запуска network jobs. Старый/неподдержанный dump
   должен иметь честный результат, не неявный upgrade/«repair» схемы.
5. **Периодичность и админ-статус.** Предложить default-off включение,
   расписание/единственный run, config через Settings/Limits, реальные async
   subprocess/DI. Различать last attempt, last verified success, failure и
   UNKNOWN/stale после потери Redis; дедупликация ошибок и hourly admin output
   без raw SQL/stderr/DSN/пользовательских данных. Срок/место хранения receipt,
   перезапуск и недоступность Redis определить явно; БД-таблицу не добавлять
   без отдельного schema decision. Не превращать disposable telemetry в
   выдуманную durability/RPO/RTO гарантию.
6. **Proof и rollout.** CI на собственных synthetic PG/Redis: настоящий dump
   → restore в новый независимый cluster → new connection → схема/данные,
   source неизменён. Положительные и corrupt/truncated/rotation/wrong target/
   foreign ownership/concurrent run/timeout/cancel/cleanup/status negatives,
   чувствительность guards. Как сохранить0114 native matrix, resources,
   fork trust/routing и кроссплатформенный stdlib control; предложить точный
   отдельный gate до любых новых tooling/runtime/resource/deadline требований.

Любая конкретная необходимость изменить source/schema/CI сверх согласованного
design сначала выносится в один точный Issue question с evidence, рекомендуемым
diff и границами. Код/DDL/tooling до ответа не менять; независимую разрешённую
работу продолжать. Не запускать старые экспериментальные scripts/не устраивать
нагрузочные/ресурсные эксперименты. Не отменять уже started/uncertain native
run ради docs checkpoint; historical0114 UNKNOWNs не «исправлять» этой задачей.

## ФАЗА2 — после design gate, общие критерии

Реальный restore из synthetic dump и автоматическая проверка, админ видит
подтверждённый последний успех/ошибку с truthful freshness. Отдельные source и
destination identities; гарантии ограничены доказанными данными/границами.
Офсайт0065, WebApp e2e0128 и независимый аудит0129 остаются отдельными задачами.
Все текущие auth/rate/active Limits/SDK/047/048/release/ownership/backup guards,
dependencies/locks/assets/VDS policy сохранить. Миграция только если отдельно
одобрена; не менять схему/бизнес-данные при rehearsal inspection.

Async I/O/репозитории, spec/autospec и настоящие локали обязательны. Служебный
control переносим Python stdlib; Linux execution/isolation обозначить честно.
Полный CI настоящих PG/Redis/migrations + Ruff/Black/mypy, прежние frontend
lint/tests/build/icons и0114 native, handoff validate. После green code CI:
ready/CLI submit, отдельный status commit, полный exact-final CI/review.

## Историческая остановка фазы1 и сохраняющиеся production-границы

Фаза1 завершена публикацией docs/draft PR/канонического Issue и accepted-design
gate выше; её запрет реализации заменён разрешённой фазой2 в тех же границах.
Не начинать0128/0129/0065/143/147. Исторический план фазы1 ниже current gate не
отменяет его; phase1 baseline не заменяет новые required implementation checks.
Ни TASK-0114 merge, ни это назначение не разрешают production bootstrap/adoption,
deploy/migration/restore/probes/данные, подключение к реальным backup stores или
удаление volumes. Будущий production выпуск/данные — отдельное поручение
владельца и fresh verified manual backup; restore поверх production запрещён.
