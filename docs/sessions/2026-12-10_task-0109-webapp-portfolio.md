# TASK-0109 — пагинация и поиск большого портфеля

Работа от актуального main `d5d0fa2`, новый claim --owner codex,
ветка `task/0109-webapp-portfolio`, hooks установлены. Чужие checkout
сохранены; предыдущая ветка импорта не продолжалась. Issue #79.

## Реализация

Отдельный валидированный PortfolioQuery задаёт q/filter/sort/group/limit/offset.
Limits.webapp_search_max_chars=512; неверные значения дают явные 400,
foreign/missing group — 404. WebAppPortfolioRepository применяет единый scope
к rows/count и глобальному order до LIMIT/OFFSET, со стабильным ID tie-breaker.
Legacy bot /list не менялся. WHOIS по registrable parent, остальные кэши по
исходному домену; четыре cache batches и membership только для текущей страницы.

UTC calendar-day filters общие для group/общего портфеля, crit независим от
EPP, silent включает is_muted/четыре legacy WHOIS flags. ssl_near и no_dmarc
используют реальные поля; unknown/failed email не подтверждают отсутствие DMARC.
SQL health зеркалит текущий compute_health_score, DNSSEC false как в текущем
DTO; новой формулы/схемы нет. Shaping вынесен из handler в service с настоящими
типами ORM. Wishlist остаётся отдельной таблицей/DTO/negative IDs; получает
literal q/sort/count/offset, его default GET sort=added DESC сохранён.

Typed list state в App сохраняет query/filter/sort/page, group и scroll
переживают карточку; запросы перечитываются при возвращении после mutations,
пустая последняя страница корректируется. Next/previous и диапазон/total,
сброс page при смене вида, loading/error/retry/no matches/reset. Generation
защищает от поздних успехов/ошибок/404. Dashboard drill-down задаёт реальные
all/soon/ssl_near/no_dmarc и сбрасывает старый scope; сами dashboard агрегаты
не исправлялись (TASK-0110). Новые элементы/названия фильтров RU/EN.

## Проверки и evidence

Локально исходный полный unit run: 1714 passed; затем добавлены ещё две
Wishlist forwarding регрессии. Frontend/App-level: 113 passed, build успешен.
App tests с реальными RU/EN покрывают offset 200, search/filter/sort,
card→back со scroll, dashboard links, late success/error и пустую страницу.
Старые add/settings/groups/Wishlist/import-export/auth/handoff сохранены.

PostgreSQL CI включает committed новые AsyncSession, >200 rows/pages,
global sorts, owner/group/Wishlist, IDN/literal %, _ и backslash,
504 health/cache combinations с SQL/Python parity, UTC timezone boundaries,
missing/failed SSL/email predicates и HTTP endpoints. 50k bulk smoke использует
один INSERT SELECT и одну страницу 50 строк с 7 SELECT (count/page/4 caches/
membership), без хрупкого time threshold. Результат полного CI фиксируется ниже
после выполнения; до этого PostgreSQL проверки не объявляются пройденными.

Production данные не читались. Merge/deploy не выполнялись. Workflow/VDS
routing/tmpfs/random ports/frontend CI не менялись. Реальная мобильная
Telegram проверка не заявляется. Следующие задачи не начаты.
