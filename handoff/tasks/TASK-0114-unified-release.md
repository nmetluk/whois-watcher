---
id: TASK-0114
title: Единый выпуск backend, миграций и WebApp
status: claimed
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0113]
branch: task/0114-unified-release
owner: codex
session: docs/sessions/2026-12-11_task-0114-release-design-phase1.md
pr: https://github.com/nmetluk/whois-watcher/pull/114
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/113
---

# TASK-0114 — единый выпуск backend, миграций и WebApp

## Цель и основание

Один проверяемый release identity связывает source Git SHA, backend image,
WebApp assets и миграции. Рекомендация принята владельцем 2026-12-08;
[план19рекомендаций](../../PLAN_service_development.md). TASK-0104–0110,
remediation и TASK-0113 приняты в main; их release/rollout guards сохраняются.
[Issue113](https://github.com/nmetluk/whois-watcher/issues/113).

**Назначена только ФАЗА1 — ADR/deployment contract до реализации.**
Свежий clean origin/main, hooks/frozen environment по контракту. Один новый
claim CLI --owner codex, branch task/0114-unified-release, один draft PR.
Старые/чужие checkout сохраняются. Номер следующего ADR сверить по main/PR;
на момент назначения последний048, proposed номер не резервировать вслепую.

## Source inventory и конкретный proposal

Прочитать scripts/deploy.sh, deploy_webapp.py, generate_build_info.sh,
Dockerfile/.dockerignore, docker-compose*.yml, CI workflows, src/utils/build_info.py,
health/version/readiness handlers, Vite/static manifest paths и tests их
контрактов, docs/deployment.md, MIGRATIONS.md и ADR047/048. Уточнить реальные
пути через rg. Только tracked source/docs; production не исследовать, .env/
секреты/пользовательские данные не читать и не переносить в публичный git.

Source baseline показывает отдельные backend и static flows: deploy.sh pull main,
latest image, migrations/recreate без машинного backup gate; frontend helper
проверяет непустой свежий backup/pg_restore --list, сохраняет старые assets и
атомарно меняет index.html, но не связывает его с backend/schema SHA. Build info
генерируется отдельно. Проверить эти наблюдения, не объявлять source inventory
снимком фактического production и не запускать deploy helpers для проверки.

В docs/release-design.md предложить **один рекомендуемый протокол** с concrete
manifest schema/example, state transitions, exact commands/interfaces, invariants,
failure/recovery table и привязкой к source paths. Отдельно вынести необходимые
решения архитектору, альтернативы только для реальных tradeoffs:

1. Immutable release identity: полный source SHA/clean tracked tree, frozen Python/
   Node locks и toolchain, OCI image revision/digest, expected Alembic revision/
   migration fingerprint, frontend entry/asset hashes. Что строится один раз,
   что переносится/проверяется и как исключается смешение SHA. Не обещать
   byte-for-byte reproducibility без доказательства; timestamp отдельно от identity.
2. Управляющий CLI: stdlib Python/явные subprocess args, Windows/macOS/Linux control,
   Linux deployment target. Read-only plan/preflight отделён от apply. Повторный
   вызов после interruption не должен автоматически повторять migration или
   переключение без проверки persisted state. Предложить lock/concurrency,
   manifest validation/path safety и recovery для каждого шага. Existing wrappers
   можно сохранить как thin compatibility entry; bash не обязательный control path.
3. Перед первой мутацией: явный fresh manual pg_dump, nonempty + проверяемый
   pg_restore --list, fresh-age/identity/source DB/previous release evidence;
   backup не git artifact/не env secret. Проверка --list не full restore proof.
   Предложить политику stale/invalid/mismatched backup, disk space и rollback
   snapshot. Полный independent restore drill остаётся TASK-0127.
4. Coordinated cutover bot/worker/scheduler/static/schema: ADR047 drain/leases/
   durable intents и ADR048 no mixed old-writer/freshness-reader, migration order,
   сохранение DB/Redis volumes. Не выполнять migrations автоматически при обычном
   старте каждого worker. Asset publish сохраняет старые content hashes; ни
   слепой copy поверх live dist, ни удаление старых assets/volumes. Учесть frontend
   старых открытых WebView и backward-compatible API, без смены auth/TTL/origins.
5. Bounded smoke/release verification: все нужные services, image/backend SHA,
   schema head, static entry/assets/MIME/CSP/cache behaviour и paired release.
   Liveness/health не выдавать за readiness worker/scheduler или mobile Telegram
   smoke. Предложить точный источник свидетельств без новых внешних checks/jobs,
   приватных данных или ложного success при частичном результате.
6. Failure/rollback: state до/после migration, service restart и static activation;
   interrupted apply/rollback, concurrent runs, missing/corrupt artifact, health
   failure. Разделить rollback application/static от DB downgrade/restore. Для
   несовместимой/необратимой схемы — явный stop/manual decision, не автоматический
   destructive restore. Сохранить accepted048 metadata invalidation before
   re-enable after old writers, не переписывать047 protocol. Указать evidence
   и ограничения staging rehearsal; production отдельно от локальной проверки.

Не придумывать гарантии exactly-once deployment/нулевого downtime/автоматического
восстановления данных. Существующий service-core/cold import/admission/SDK,
runtime override143/pytest cap147, engines/locks/assets и VDS/fork CI policy
не менять. Материальный runtime/schema/protocol departure — точный Issue question.

## Разрешённый diff и gate

В этой фазе: docs/release-design.md, proposed ADR в docs/decisions.md,
per-session report, свой task/INDEX; только необходимые документальные ссылки.
Без product/scripts/config/Dockerfile/compose/workflows/locks/assets/tests/
models/migrations/DDL реализации и без новых runnable экспериментов. Existing
hooks/validation и автоматический baseline CI допустимы; это не проверка
предложенного протокола. В docs перечислить future meaningful tests для manifest/
CLI/backup/failure/recovery/retained assets, real PG migrations и synthetic staging
на собственной инфраструктуре, не выполнять их как новую реализацию сейчас.

Один точный gate comment в Issue/PR: inspected main, docs head, source evidence,
recommended choices/remaining decisions, limitations, links и baseline exact-head
checks. Task CLAIMED, PR DRAFT, ADR PROPOSED. **Не submit/in_review/done/
validated_head_sha до отдельного письменного решения.** Не мержить docs proposal
отдельно как done0114. После approval — только та же task/branch/PR, новый phase2
session и конкретный утверждённый implementation/test scope.

## Границы выпуска

Ни эта фаза, ни будущий merge не означают разрешение production deploy/migration.
Перед такой выкаткой нужны отдельное поручение и свежий проверенный ручной
pg_dump; DB/Redis volumes не удалять. Не запускать deploy/migration/restore или
SSH на production. Настоящие restore0127/e2e0128/независимый audit0129 и остальные
19рекомендаций сохраняются; conditional143/147 и следующие задачи не брать.
