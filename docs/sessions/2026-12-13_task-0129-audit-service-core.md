# TASK-0129 — независимый аудит WebApp, выпуска и восстановления

**Дата:**2026-12-13 (Europe/Moscow). **Исполнитель:**Codex, независим от
реализаций0114/0127/0128. [Issue119](https://github.com/nmetluk/whois-watcher/issues/119).
**Audited origin/main:**`865df343553dc145fdf1f490ead4719ca2d85486` после собственного fetch.
**Clone:**`/tmp/ww-task-0129-auditor`, **ветка:**`task/0129-audit-service-core`.
Hooks/frozen dependencies установлены до штатного CLI claim `--owner codex`;
claim опубликован коммитом`d2bfe02`. Прежние и чужие copies сохранены.

## Результат и решения

[Audit report](../../handoff/audits/AUDIT-2026-12-13-service-core.md):
**FIX-THEN-GO перед выпуском**. Два medium/P2:

1. A129-01:SourceGate.shipping не учитывает новые Restore/browser mandatory
   checks. Functional metadata test с autospec подтверждает принятие source с
   failed новыми checks; expected rejection assertion падает DID NOT RAISE.
2. A129-02:deployment docs одновременно рекомендуют старый automatic/manual
   deploy/rollback/downgrade и новый несовместимый paired-release lifecycle.
   Wrapper уже делегирует release.py; вызов без operation подтверждён как exit2,
   без target/actions. Старые mutating команды не запускались.

Low/P3 A129-03:runtime orjson3.11.9 с актуальными primary disclosures, но callers
в reviewed project/installed graph не найдены, reverse dependency только root.
Не заявлена активная эксплуатационная поверхность. Feed/primary CVE mapping
расходится; различия и unknown GHSA severity сохранены, а не исправлены догадкой.
Направления fixes/impact/источники/полный expected regression — в audit.

Дополнительный low/P3 A129-04:detail передаёт весь CT-кэш в tracked IN-query
до slice100. Ordinary parser/handler/repository compilation на101имени даёт
100response rows/101query inputs/102binds; expected len==100 падает на101.
Autospec, без SQL execution/network/нагрузок. Возможный отказ больших кэшей
остаётся inference, не подтверждённый500. Полный повтор и направление в audit.

Новых tasks/Issue/fixes нет; назначения и архитектурное решение по full source
admission policy — архитектору. Product/schema/workflows/locks сохранены.
STATE/ACTIVE и чужие задачи не переписывались; findings опубликованы в Issue119
для обновления канонического состояния архитектором после review.

## Проверки

- Python3.12.13 frozen2660unit passed/35Linux skips,184.12s;202integration passed/
  4Linux skips,31.73s на собственных localhost PG16.14/Redis7.4.7. Отдельные
  release/restore native modules27skipped наmacOS — не OCI/pidfd execution proof.
- Python3.11.15 fresh -W error105 transport/auth/release/restore controls passed,
  9.88s. Frozen metadata checker обеих версий даёт ровно expected143 mismatch.
- Node22.24.0/npm10.9.9 strict npm ci/417Vitest tests25files/lint0/tsc/Vite/icons
  passed. Browser ownership controls17passed.
- Playwright1.66/Chromium160.0.8195.19:18RU/EN journeys passed28.6s, built dist/
  test SDK/real signed API/PG/Redis, no external Bot network. Screenshots первого
  экрана визуально просмотрены, RU/EN PNG сохранены в audit assets.
- Первые два локальных E2E запуска были неправильно настроены мной:guard
  dedicated_test_database_only и затем отсутствие migration из-за missing
  required synthetic Settings. Исправлен только запуск/создана отдельная
  ww_e2e_audit129, code/guards не менялись; третий полный прогон18passed.
- Ordinary50k SQL regressions2passed3.09s:portfolio8SQL,statistics7+calendar3,
  offset25000/items50/global count50000/top5/identity_map<=10. Call durations
  0.81s/0.89s включают seed/assertions, не endpoint SLA/load result.
- Ruff/Black --check/mypy passed433formatted/217typed;pre-commit --all-files,
  handoff146/diff check прошли. Hooks выполняются на коммитах.
- Fresh inventories Python3.11/3.12 runtime60/full92:по3raw orjson records;
  npm full/omit-dev0records,5runtime lock entries.12primary exact metadata
  responses и hashes — [inventory](2026-12-13_task-0129-inventory.json).
- Official pinned Playwright image registry manifest/config hashes verified;
  history NODE_VERSION26.15.0 отделён от host22 и от execution proof. Primary
  OpenSSH/CERT/research/AnyIO metadata перечитаны. Нет PoC/exploit payloads.
- Reviewed Redis worker/scheduler failure logs и success на той же VDS,
  bootstrap download180s partial bytes и historical UNKNOWNs. Причина сбоев
  не установлена; successful retry не назван repair/old cleanup certificate.
- GitHub read-only approval policy API:all_external_contributors. Это не
  проверка всех VDS controls/secrets. CI native результаты текущего audit head
  и отдельного status SHA подтверждаются отдельно, перед final handoff.

## Границы

Аудит source/contracts/ordinary synthetic local data; actual Linux/OCI/pidfd/
cgroups/server resources локально недоступны (Docker daemon не запущен).
Никаких OS/daemon/runner installs, production data/restore/deploy/migrations,
внешнего Telegram/WHOIS/SSH testing, historical resource deletion или нагрузок.
Source metadata/downloads/official advisory reads не являются production probes.

Физические Android/iPhone, реальный Telegram SDK/safe-area/keyboard/download,
Windows execution, independent production EXPLAIN/latency/RPO/RTO, actual SSH
endpoint package/key/policy и offsite/encryption остаются отдельными проверками.
Restore default-off и G1-R01/02/ARQ970 coupling сохранены;0065/0143/0147 не взяты.

## Сдача

Один audit PR;code/docs full exact-head CI→CLI submit→отдельный status commit→
full final-SHA CI. SHA/links/evidence публикуются в PR/Issue119 после завершения,
без повторного submit ради status SHA. Session path записывается штатным CLI.
Текущий audited SHA не расширяется на subsequent product changes. Review/merge/
done и отдельные fixes остаются архитектору. Следующие задачи не начинаются.
