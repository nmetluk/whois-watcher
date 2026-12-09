# Приёмка TASK-0108 после исправления и назначение TASK-0109

**Дата:** 2026-12-10 · **Роль:** архитектор · **PR:** #78 · **Issue:** #77.
Проверен конечный head `d20b1a983761f2e2e1f6ddd2767e37d378e8647a`.
[Повторное review](https://github.com/nmetluk/whois-watcher/pull/78#pullrequestreview-6269935458)
фиксирует принятие. Блокирующих замечаний в scope TASK-0108 не осталось.

## CSV framing P2 закрыт

Первое review и воспроизведения сохранены в
`docs/sessions/2026-12-10_architect-review-task-0108.md`.
Повторно рассмотрены исходная реализация и diff исправлений, tests и новый
session `docs/sessions/2026-12-10_task-0108-csv-framing-review.md`.

CSV iterator, поиск первой строки и physical count используют StringIO с
CR/LF boundaries. Unicode-текст ячеек сохраняется; TXT policy прежняя.
Реальный ORM renderer→стандартный csv.reader→parser, literal external CSV
всех трёх delimiters, production root/subapp HTTP и PostgreSQL round-trip
покрывают U+2028/U+2029/U+0085/VT/FF. Ровно исходный домен и note,
total/already_tracked/imported=1, без новых записей/queue jobs из note.
Исправление не ограничивается quoting собственного export; comments,
multiline, позиции/лимиты и formula protection сохранены.
Inline review thread отмечен resolved после проверки.

## Проверки и merge

Независимо повторены локально **142 parser/HTTP/download/CSV/add tests** и
все **107 frontend tests** (12 файлов). Локальный повтор PostgreSQL/мутаций
не заявляется; регрессии и evidence из отчёта исполнителя рассмотрены.
[CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48412945793)
подтверждён по GitHub checks и логам: **1695 backend passed**, все пять новых
PostgreSQL separator cases PASSED, **107 frontend passed**, Ruff/Black/mypy
(171 source files), build/icon budget.
[Handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48412945965)
зелёный. Исходные import status/legacy imported, rollback/ownership,
add/settings/groups/Wishlist/auth/handoff и VDS CI сохранены.

PR #78 слит с --match-head-commit проверенного head.
Merge commit — `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`.
После fetch/fast-forward main `scripts/handoff.py done TASK-0108` подтвердил
настоящий merge через GitHub, записал done/merge_commit и пересобрал INDEX.
Issue #77 закрывается после публикации итогового состояния.
Workflow/schema/lockfiles/icon assets не менялись. Миграций и production
deploy нет. Реальная мобильная upload/download проверка не заявляется;
ограничения layout-only browser smoke сохранены в исходном отчёте.

## Следующее назначение

**TASK-0109 — пагинация и устойчивый поиск большого портфеля**,
[Issue #79](https://github.com/nmetluk/whois-watcher/issues/79).
Спецификация дополнена после чтения ListScreen/App/DashboardScreen,
portfolio/group/Wishlist queries, health formula и реальных моделей caches.

Нужны единый query/count/order до LIMIT/OFFSET, глобальная сортировка с
tie-breaker и health parity, настоящие страницы/search, единые UTC границы
фильтров, отдельные SSL/DMARC drill-down и scoped Wishlist. Typed state должен
сохранять страницу/query/group и scroll при возврате из карточки, guards
защищают от старых ответов/ошибок. Нужны PostgreSQL и App-level regressions,
synthetic 50k bulk page smoke без загрузки всего портфеля в HTTP/браузер.
Dashboard aggregate/sample correctness и StatsScreen остаются TASK-0110.

Новая ветка/PR после claim актуального main; merge/deploy и следующие фичи
исполнителю не поручены. STATE/ACTIVE/TODO/план синхронизированы; оставшиеся
рекомендации и аудит 0129 сохранены. Проверки документов: handoff validate,
INDEX, локальные Markdown-ссылки, git diff --check и hooks при коммите.
