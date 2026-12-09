# Приёмка TASK-0106 и назначение TASK-0107

**Дата:** 2026-12-09 · **Роль:** архитектор · **PR:** #74 · **Issue:** #73.

## Ревью и приёмка

Проверен конечный head `c883979e5957e2e05d1a5a952d5598d07bb8da80`.
[Архитекторское review](https://github.com/nmetluk/whois-watcher/pull/74#pullrequestreview-6252372075)
фиксирует принятие изменений. Блокирующих замечаний в scope TASK-0106 нет.

Прочитаны service/validators, repository/API и frontend diff, callers и тесты.
Проверены ownership обоих объектов, 404 без ложного ok, idempotent false,
atomic mixed-patch rejection, omit/null, сохранение доменов и настроек при
удалении группы. Group-filter/search/filter/count выполняются в SQL до
LIMIT/OFFSET; фикстура с 120 общими доменами перед 13 членами и тремя страницами
воспроизводит исходный дефект. Исправление generic ARRAY comparator на явный
PostgreSQL && сверено с обоими query branches, тесты не ослаблены.

UI использует реальные имена/counts и подтверждённые membership, RU/EN,
loading/error/retry/confirmation/pending. Проверены обновление после mutations,
сброс недоступной выбранной группы и guards поздних ответов. Add/settings
регрессии сохранены. Полная пагинация остальных экранов остаётся TASK-0109.

Независимо повторены локально **223 backend-теста** групп/settings/auth,
**78 frontend-тестов** (8 файлов), TypeScript/Vite build и icon budget.
[CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48200423666)
подтверждён по GitHub checks и логам: **1512 backend passed**, оба новых
PostgreSQL integration tests (committed round-trip/ownership/cascade и
HTTP filter beyond first page), **78 frontend passed**, Ruff/Black/mypy
(168 source files), build.
[Handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48200423759)
зелёный; локально validate — 130 задач. Локальный повтор PostgreSQL не заявляется.
Workflow/VDS routing, lockfiles, auth/CORS и icon assets не менялись.

## Merge и завершение

PR #74 слит с --match-head-commit проверенного head.
Merge commit — `f7a0670d374e537e91a1e09fd3744cf795f4a2cc`.
После fetch/fast-forward main `scripts/handoff.py done TASK-0106` подтвердил
настоящий merge через GitHub и записал done/merge_commit, пересобрал INDEX.
Issue #73 закрывается после публикации итогового состояния.
Миграций и production deploy не было. Синтетический smoke исполнителя не
объявляется проверкой настоящего Android/iPhone Telegram или production flow.

## Следующее назначение

**TASK-0107 — рабочий независимый Wishlist**,
[Issue #75](https://github.com/nmetluk/whois-watcher/issues/75).
Спецификация дополнена после чтения ADR 039, моделей/repositories, API,
bot handler, scheduler/check_domain, sender и cleanup. Подтверждено, что POST
сейчас отвечает ok без add, GET отбрасывает WHOIS/точный total, экран — stub.

Контракт фиксирует строгую валидацию и IDN/PSL, duplicate до лимита, отдельную
квоту, scoped read/add/remove, независимость tracking, обязательный ensure/ARQ
по родителю новой подписки и rollback при отказе очереди. Нужны реальные DTO,
постраничный список, UI error/retry/pending и отсутствие tracked API для
отрицательного wishlist id.

Найдены два узких интеграционных дефекта этой же функции: cleanup учитывает
только UserDomain.domain, sender получает WHOIS-родителя вместо исходного
Wishlist.domain. В задачу включены защита wishlist-only/registrable кэша и
точная идентичность доставки с Postgres/notification регрессиями. Существующий
registered→free trigger и одноразовость сохраняются; новая схема доставки
не проектируется. Поддомену явно объясняется наблюдение регистрации родителя.

Новая ветка/PR после claim актуального main; merge/deploy и следующие фичи
исполнителю не поручены. STATE/ACTIVE/TODO/план синхронизированы; оставшиеся
рекомендации и аудит 0129 сохранены. Проверки документов: handoff validate,
INDEX, локальные Markdown-ссылки, git diff --check и hooks при коммите.
