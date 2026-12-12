---
id: TASK-0127
title: Автоматическая проверка восстановления бекапов
status: claimed
milestone: service-core
adr: 050
area: code
depends_on: [TASK-0114]
branch: task/0127-backup-restore-drill
owner: codex
session: docs/sessions/2026-12-12_task-0127-design-phase1.md
pr: ""
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/115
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

## Текущее назначение — ФАЗА1, source/design gate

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

## Остановка фазы1 и production-границы

Опубликовать docs/draft PR и один gate comment в Issue с шестью группами решений,
ссылками на source/ADR/design/session и checks точного docs SHA. Остановить
зависимую реализацию до письменного решения; не начинать0128/0129/0065/143/147.
Ни TASK-0114 merge, ни это назначение не разрешают production bootstrap/adoption,
deploy/migration/restore/probes/данные, подключение к реальным backup stores или
удаление volumes. Будущий production выпуск/данные — отдельное поручение
владельца и fresh verified manual backup; restore поверх production запрещён.
