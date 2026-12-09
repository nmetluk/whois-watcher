# TASK-0110 — реальные агрегаты, Calendar и журнал уведомлений

Новый clean clone от main `aa26948`, hooks и claim --owner codex,
ветка `task/0110-webapp-statistics`. Прежние и чужие checkout сохранены.
Issue #81, один новый PR. Production данные не использованы.

## Реализация

Общие tracked_base/portfolio_predicates извлечены из TASK-0109 без смены
правил /portfolio; utc_days/health_expression переиспользуются в SQL aggregate.
GET /statistics и /dashboard используют один typed service/repository: весь
свой портфель, отдельный Wishlist, floor average (null при empty), пять полных
expiry buckets, nullable renewalBudget. Глобальные health<70 top5 ограничены
SQL и получают batch caches только для пяти строк. Bot /stats не менялся.

Calendar: строгие YYYY-MM (0001..9998)/day/pagination до DB, UTC interval,
полный heat <=31 SQL rows, SQL date/id ordering и agenda pagination. Добавлены
ISO date/total/limit/offset/day; UI не режет agenda и не парсит display dates.
Искусственный iCal success убран, показан честный planned text.

Alerts: категории сверены со всеми реальными sender types; unknown остаётся
в all с локализованным fallback. Journal id отделён от nullable domainId:
SQL join только своего tracked по точному исходному domain. Даты ISO, реальные
days_before (включая 0), без выдуманной history old/new. Read-state отсутствует:
GET readStateSupported=false/unreadCount=null/unread=null, POST /alerts/read
501 read_state_unavailable, без fake audit. Перед открытием карточки UI
перепроверяет ownership через настоящий detail endpoint; null links отключены.

Typed backend DTO + frontend runtime validators, malformed response — error.
StatsScreen подключён из More; dashboard/Calendar/Alerts loading/error/retry/
empty и late/unmount guards, RU/EN согласно сохранённому языку. More reload
сохраняет реальный профиль и повторно читает counts. Переходы dashboard из
TASK-0109 сохранены. Новые receipt/history/freshness/ICS schemas не вводились.

## Проверки

- Исходные 1716 unit tests прошли после backend refactor.
- 95 новых read HTTP/ORM/autospec/strict-param/auth/DTO/реальных RU/EN locale
  tests проходят; DB failure не превращается в успешный empty response.
- 146 frontend tests проходят, production build и прежний icon budget зелёные;
  icon assets/lockfiles не менялись. App RU/EN: More→stats/count reload,
  dashboard→matching list, Calendar >100/day/pages→tracked id, journal
  category/page/domainId/null links/no read, malformed/late/unmount guards.
- PostgreSQL tests подготовлены: committed new AsyncSession, >200 rows,
  aggregate↔portfolio counts/health/top5/distribution, parent/original caches,
  mutation counts/Wishlist/foreign; 205 calendar tie expiries + UTC boundaries;
  >50 journal rows/all sender categories/deleted/wish/foreign IDs; реальные HTTP
  read endpoints и profile counts. 50k одним INSERT SELECT: aggregate SQL,
  limited risks и agenda, bounded query/identity map assertions без time limit.
  Их выполнение подтверждается полным CI ниже; пока не заявляется как passed.
- Ruff/Black/mypy (178 source files), handoff validate проходят.

Полный финальный CI/submit evidence добавляется после завершения проверки.
Реальный мобильный Telegram smoke не заявляется. Workflow/VDS routing/auth/
CORS/TTL, icon assets и lockfiles сохранены. Merge/deploy и следующие задачи
не выполнялись. Открытых архитектурных вопросов нет.

Дополнительные client regressions отвергают невозможные ISO dates и строки
чужой категории Alerts вместо их отображения. PostgreSQL fixture специально
имеет первые 100 healthy rows, а global top5 находится вне этого sample;
HTTP identity получает реально сохранённый User.language из PostgreSQL.
