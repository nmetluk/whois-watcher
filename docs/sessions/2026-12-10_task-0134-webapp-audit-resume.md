# SESSION — TASK-0134, возобновлённый отдельный аудит WebApp

**Дата:** 2026-12-10. **Роль:** независимый аудитор, новая сессия.
**Ветка:** task/0134-audit-webapp-0104-0110. **Issue:** [#83](https://github.com/nmetluk/whois-watcher/issues/83).

## Результат

Подготовлен [аудит](../../handoff/audits/AUDIT-2026-12-10-webapp-0104-0110.md)
WebApp 0104–0110: fix-then-go, восемь findings (1 high, 5 medium, 2 low),
open TASK-0135…0142 и generated INDEX. F01 — version/advisory/call-path evidence;
F02–F06 дополнены обычными regression tests; F07 — отдельный lint run,
F08 — отсутствие ADR-required throttling по reviewed call paths.
Product/workflows/lockfiles/схема/production не изменены. Fixes не выполнялись.

## База и изоляция

Свой clean GitHub clone `/tmp/ww-audit-0134-resume-K5UhiQmy`, существующий
claim `50399fc` сохранён. origin/main `693bec09da3520aa3fd680e6e163fd884965ff0e`
интегрирован merge `6238302ab6b2107ab5898be2b07dade6d3c734e8`, без rebase/force.
Исходная папка владельца, `/tmp/ww-architect-0108-20261210` и
`/tmp/ww-audit-0134-fn3e2ZUo` не изменялись. Черновики прочитаны как observations,
перепроверены; старые scripts не запускались, прежние экспериментальные
сценарии/результаты в итог не включены.

Прочитаны актуальные AGENTS/CLAUDE, README/ACTIVE/STATE/task/Issue, workflow,
PLAN и спецификации/reviews/приёмки 0104–0110. Product SHA зафиксирован в audit;
более поздний main автоматически не считается проверенным. Новые номера
задач перед CLI new сверены через GitHub contents API (main заканчивался 0134).

## Проверки

- Hooks: `uv run --python 3.11 --frozen pre-commit install`.
- `uv run --python 3.11 --frozen pytest tests/unit -q`: **1811 passed**.
- Те же frozen pytest для шести `tests/integration/test_webapp_*_integration.py`
  (portfolio/reads/groups/settings/transfer/wishlist): **22 passed**.
  CI=1, отдельный localhost PostgreSQL 16/собственная временная БД;
  fixtures применяют миграции только в ней. Production DSN/.env не читался.
- Дополнительные temporary ordinary integration regressions: **2 passed**
  (standalone и mounted). Bulk count 2 при 0 удалений; GET/DELETE bigint overflow
  500; import DB rollback с ранее успешным enqueue; 10 records → 60 SQL/40 SELECT.
  Первый SQL count увидел дополнительный pool `SELECT 1`; instrumentation
  уточнён, повтор зелёный. Полный код/условия сохранены внутри audit; временные
  test files удалены, никаких продуктовых мутаций не публикуется.
- Ruff clean; Black --check: 298 unchanged; mypy strict: 178 files clean.
- `npm ci --ignore-scripts`, `npm test`: **146 passed / 15 files**.
- `npm run build`: TypeScript/Vite/icons passed.
- Отдельный temporary App/fetch/реальные locale malformed200 test: **1 passed**;
  HTTP200 {} становится empty без alert (F05), полный код в audit.
- Отдельно `npm run lint`: **31 errors/13 warnings, exit 1** (F07).
  Не объявляется зелёным и не смешивается с build/test results.
- Frozen runtime/full uv exports и `uvx pip-audit --no-deps --disable-pip`:
  runtime 60 packages/10 affected/208 raw/157 GHSA-dedup; full 91/13/237/180.
  `npm audit --json`: 18 affected nodes, `--omit=dev`: 0. Advisory counts не
  равны доказанной exploitability; primary links и exposure/limitations в audit.
- Board/validate, local Markdown links, git diff --check и hooks — при публикации.
  Exact-head полный PostgreSQL/Redis CI и новый status-commit CI проверяются
  до обратной передачи; точные URLs/head публикуются в PR и Issue #83.

Первое создание окружения выбрало Python 3.14 и упало на pydantic-core/PyO3;
использован заявленный Python 3.11. При нефрозенном начальном вызове uv поменял
только project version в uv.lock; изменение восстановлено до последующих
frozen checks. Локально Node 26/macOS ARM; CI Python 3.12/Node22/Linux отдельно.
Это не подтверждение совместимости Python 3.14 или Windows runtime.

## Файлы и процесс сдачи

Изменены только audit, восемь task-файлов, generated INDEX, этот session и
секция открытых вопросов STATE. Существующий TASK-0134 меняется только CLI
submit после зелёного CI; отдельный status commit затем получает собственный CI.
Один audit-only non-draft PR, без самостоятельного merge/deploy. Claim и merge
main остаются в истории. Финальный PR/head/check links — в Issue #83 и PR,
а не в единственной локальной копии отчёта.

## Архитектурные вопросы и ограничения

Согласовать DB↔queue/recovery гарантию F04, не вставлять outbox молча;
согласовать API rate budgets/Redis failure policy F08 и назначить порядок
security refresh/исправлений. Вопросы продублированы в STATE. Приоритеты,
принятый план и ACTIVE не переписаны. Все новые задачи open, не claimed.

Не выполнены exploitation/resource exhaustion/external/production checks,
новый EXPLAIN, полный advisory-by-advisory triage, real Redis worker race/crash
recovery, live logs/runner policy, Windows и реальный Telegram Android/iPhone.
Это точные limitations, не причина объявлять доступные независимые проверки
заблокированными. History/read receipts/freshness/ICS/release/restore/e2e остаются
в уже принятых задачах 0111/0113/0123/0114/0127/0128, не новые дефекты.


## Сдача после CI

[PR #84](https://github.com/nmetluk/whois-watcher/pull/84) открыт, non-draft.
Code/docs head `25bce65d84100dcab698b24a08dede36b4d079de` полностью зелёный:
[CI 48496895065](https://github.com/nmetluk/whois-watcher/actions/runs/48496895065),
[Handoff 48496895113](https://github.com/nmetluk/whois-watcher/actions/runs/48496895113).
Логи проверены: **1857 backend passed, 146 frontend passed**, Ruff/Black/mypy/
icons/build success, реальные PostgreSQL/Redis и migration regressions.
CLI submit успешно перевёл TASK-0134 в in_review и записал validated_head_sha.
Этот отдельный status commit также добавляет CI evidence в session/audit и
точные code links F07; продукт по-прежнему не меняется. Его SHA и итоговый
CI публикуются в PR/Issue после проверки, submit ради SHA повторяться не будет.
