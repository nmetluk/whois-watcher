# TASK-0113 — freshness phase1 proposal

## Основание и артефакты

[Task](../../handoff/tasks/TASK-0113-per-subsystem-freshness.md),
[Issue111](https://github.com/nmetluk/whois-watcher/issues/111).
Отдельный clone `/tmp/ww-task-0113-executor` от main
`106344eeec3d3e5e8ffd62d68f1364f4b2933cee`; frozen Python3.12.13/hooks,
CLI claim опубликован в `a762bde`. Старые149/чужие checkout сохранены.
План19рекомендаций/service-core очередь прочитаны; другие задачи не начинались.

[Concrete design](../freshness-design.md),
[proposed ADR048](../decisions.md#048-per-subsystem-freshness-task-0113).
Проверен свободный048 после последнего047. Это proposed, не accepted.

Source review моделей, original migrations, repositories, всех четырёх worker
paths/client result types/partial guards, scheduler/bootstrap/cron, facade,
add/batch/import/download/Wishlist, bot interactive/report/formatter consumers,
WebApp scoped detail/batch portfolio/runtime reader/card reload, timezone и
ADR047 receipt/cancellation/intent query paths. Source/caller matrix и точные
решения находятся в design, без копирования production данных.

## Рекомендуемое решение для gate

Все четыре last-success поля уже существуют; повторная миграция этих полей
не предлагается. Конкретный минимальный additive вариант:4 nullable typed
last_result_code + email nullable last_attempt_at. Сейчас email failure не
меняет fetched_at, а WHOIS/SSL/email raw message не сохраняет тип результата.
Без этих metadata нельзя правдиво восстановить failed-attempt time и no_https
vs network failure; парсить произвольный raw message вместо typed code нельзя.
Нет новой таблицы/index/FK/default-now/backfill. Полный nullable/check/rollout/
downgrade контракт описан; DDL/миграция не создавались и не исполнялись.

В design6 групп конкретных решений архитектору: схема и legacy-null;
retained-result/success/partial/negative/cancellation semantics; writer touch
list и typed incomplete provenance/first-failure persistence; tracked-only DTO
и bounded own-intent pending hint; read-only cache reload/бот action boundary,
RUEN/timezone/DST/privacy; coordinated writer/read rollout/rollback/test matrix.
Гарантии ADR047/схема intents/worker scheduling и notices не перепроектируются.
Прежние /whois/report actions явно отделены от read-only card metadata/GET.

## Actual проверки и ограничения

Read-only source review и повтор существующих offline synthetic тестов:
`python -W error -m pytest` для test_dns_partial_failures, test_check_dns_task,
test_check_ssl_task, test_check_email_intel_task, test_whois_parser,
test_portfolio_wire_fixtures, test_formatters_whois_card,
test_format_email_block, test_format_dns_block — **133 passed,9.99s**.
Это не реализация/проверка proposed DTO/schema. Новых runnable tests нет.

Архитектор подтвердил baseline main106344e: CI48672241693 SUCCESS,
2140backend/392frontend, Handoff48672241697 SUCCESS, actual Node22.23.5/npm10.9.9.
Это baseline, не замена current docs-head CI.

Проверяются hooks/links/diff/handoff и полный unchanged baseline CI exact docs
head; окончательный head/CI/design/session и решения будут в одном каноническом
comment Issue111 перед передачей архитектору. Публикация metadata PR/session
через CLI status claimed, не submit; status остаётся claimed, PR draft.

Допустимый diff: docs/freshness-design.md, ADR в docs/decisions.md, этот session,
свой task metadata/INDEX. Product/schema/tests/config/scripts/workflows/locks/
assets/engines/runtime graph/override143/cap147/auth/admission/SDK cleanup не
менялись. Локальные PG/Redis сервисы/миграции не запускались; полный baseline
PG/Redis выполняется существующим CI. Никаких production/user data/external/
load/live Telegram/WHOIS/DNS/SSL probes/старых experimental scripts/deploy.

На этом gate остановиться после передачи proposal. Task не завершён;
product/schema changes фазы2 требуют отдельного явного решения в Issue/task,
в той же ветке/PR. Не CLI submit/in_review/done/validated_head_sha, не merge,
не production deploy и не следующая задача.
