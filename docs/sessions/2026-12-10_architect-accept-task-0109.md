# Приёмка TASK-0109 и назначение TASK-0110

**Дата:** 2026-12-10 · **Роль:** архитектор · **PR:** #80 · **Issue:** #79.
Проверен конечный head `f6646dbc53ea227ab32e8dde3ae00d71069bbfff`,
validated code `fea781ae5d8f656e7de18944785e76776a358cc5`.
[Review с приёмкой](https://github.com/nmetluk/whois-watcher/pull/80#pullrequestreview-6270526649).
Блокирующих замечаний в scope TASK-0109 не осталось.

## Что проверено

Прочитаны diff реализации, исходный контракт задачи и session исполнителя
`docs/sessions/2026-12-10_task-0109-webapp-portfolio.md`. Единый query scope
применяется к count/rows/order до LIMIT/OFFSET, group ownership проверяется,
Wishlist остаётся независимым DTO/negative IDs. Проверены UTC day predicates,
все глобальные sort/ties, literal/IDN search, unknown/failed email/SSL,
SQL health parity с текущей Python формулой, batch caches/membership только
текущей страницы. WHOIS-parent/original-source routing сохранён.

App хранит typed query/filter/sort/page, group и scroll переживают карточку;
после возвращения перечитываются rows/count и корректируется пустая страница.
Generation guards покрывают поздние success/error/group404. Dashboard links
задают соответствующие фильтры и сбрасывают scope. Сами sampled агрегаты и
StatsScreen не объявляются готовыми — они входят в следующую TASK-0110.
Bot /list семантика, auth и прежние сценарии не менялись.

## Проверки и merge

Независимо повторены локально **209 portfolio/groups/Wishlist/lifecycle
backend-тестов** и все **114 frontend-тестов** (13 файлов). Локальный повтор
PostgreSQL/50k smoke не заявляется; рассмотрены код тестов и evidence CI.
[CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48420254392)
подтверждён по checks и логам: **1757 backend passed**, **114 frontend passed**,
все пять PostgreSQL portfolio tests PASSED (504 health combinations,
50k bulk/одна page50/7 SELECT, UTC/ownership/parent-original cache routing).
Ruff/Black/mypy (174 source files), build/icon budget зелёные.
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48420254347)
зелёный. Новые тесты используют committed данные/новый AsyncSession,
реальные ORM/spec/autospec и App с RU/EN.

PR #80 слит с --match-head-commit проверенного head.
Merge commit — `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`.
После fetch/fast-forward main `scripts/handoff.py done TASK-0109` подтвердил
реальный merge через GitHub и записал done/merge_commit/INDEX.
Issue #79 закрывается после публикации итогового состояния.
Workflow/VDS/schema/lockfiles/icon assets не изменялись. Миграций и
production deploy нет; реальный мобильный Telegram smoke не заявляется.

## Следующее назначение

**TASK-0110 — реальные счётчики и статистика**,
[Issue #81](https://github.com/nmetluk/whois-watcher/issues/81).
После чтения Dashboard/More/Stats/Calendar/Alerts, API и ORM/notification
senders task дополнен конкретным контрактом. Общие SQL агрегаты всего своего
портфеля должны совпадать с PortfolioQuery/UTC/health; отдельно Wishlist.
StatsScreen и dashboard показывают реальные counts/distribution/average/top5.
Calendar — full month heat и bounded paginated agenda/day, Alerts —
scoped paginated journal/category и отдельный nullable tracked domainId.

Read state отсутствует в текущей схеме: явная capability/unavailable вместо
ложного ok/marked; новую схему тихо не вводить. Полная old/new history,
per-subsystem freshness и ICS остаются TASK-0111/0113/0123. Typed DTO,
loading/error/empty/retry/late guards, RU/EN и PostgreSQL/App regressions
обязательны. Новый claim/ветка/PR; merge/deploy и следующие фичи исполнителю
не поручены. Production данные для тестов не читать.

STATE/ACTIVE/TODO/план синхронизированы; все остальные рекомендации и аудит
0129 сохранены. Документы проверяются handoff validate/INDEX, локальными
Markdown-ссылками, git diff --check и hooks при коммите.
