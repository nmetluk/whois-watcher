---
id: TASK-0110
title: WebApp: реальные счётчики и статистика
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0109]
branch: task/0110-webapp-statistics
owner: codex
session: docs/sessions/2026-12-10_task-0110-webapp-statistics.md
pr: https://github.com/nmetluk/whois-watcher/pull/82
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/81
validated_head_sha: 32a1783d6b2c4e008f71f8253287baa58f2f1462
merge_commit: 582f824f95bb5a290d76e678baf94961e8cbe259
---

# TASK-0110 — WebApp: реальные счётчики и статистика

## Цель и контекст

Подключить StatsScreen и раздел Ещё к агрегатам портфеля; сверить dashboard/calendar/alerts со схемами API и обработкой ошибок.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

webapp/src/screens/MoreScreen.tsx; webapp/src/screens/DashboardScreen.tsx; src/bot/webapp/api.py; src/db/repositories/domains.py

Нет hardcoded имени/числа доменов/успешной пустоты при ошибке. UI различает loading/error/empty. Счётчики после добавления/удаления и Wishlist совпадают с БД, включая портфель >50 доменов.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.


## Конкретизация контракта архитектором — 2026-12-10

TASK-0109 принят: [PR #80](https://github.com/nmetluk/whois-watcher/pull/80),
merge `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`.
Назначение — [Issue #81](https://github.com/nmetluk/whois-watcher/issues/81).
Новый claim из чистого актуального main, ветка `task/0110-webapp-statistics`,
один новый PR. Предыдущую ветку портфеля не продолжать.

### Подтверждённое исходное состояние и границы

- /dashboard берёт до 500 rows, но health/SSL/DMARC считает по первым 100.
  Поэтому KPI, top risks и average не описывают весь портфель. WHOIS counters
  DomainRepository.get_user_stats используют timestamp thresholds, отличные
  от календарных UTC фильтров WebApp. Bot /stats менять по умолчанию не нужно.
- StatsScreen — stub. MoreScreen/profile уже получает настоящие имя и counts
  через настройки (TASK-0105); сохранить этот контракт и actual auth identity.
- Calendar читает весь портфель, режет agenda до 100, UI дополнительно до 5;
  парсит отображённую DD.MM.YYYY строку. Неверный month молча заменяется текущим.
- Alerts показывает SentNotification.id как tracked domain id, UI использует
  id||1. Фильтры категорий не применяются. /alerts/read возвращает ok/marked,
  хотя read state в модели отсутствует. Это журнал дедупликации отправок,
  а не полная история WHOIS/DNS/SSL/email old/new.
- Текущие Dashboard/Calendar/Alerts не имеют строгих DTO/late-response guards,
  тексты частично RU-only. Задача закрывает существующие read-сценарии,
  их счётчики и честные состояния; не строит новую подсистему событий.

История old/new и ADR/retention остаются TASK-0111, per-subsystem freshness —
TASK-0113, настоящий ICS/секретные ссылки — TASK-0123. Новые read receipts,
схема/миграции, формула health, источники WHOIS/DNS/SSL/email и цены продления
в этот scope не входят. Production deploy/чтение production данных не поручены.
Если реализация требует изменения этих границ — сначала вопрос в GitHub.

### Агрегаты всего портфеля

Добавить authenticated GET /statistics с явным typed DTO и подключить
StatsScreen. Сохранить /dashboard и его действующие поля, уточнив nullable
значения и дополнив поля там, где это нужно. Общий service/repository слой
считает оба ответа по одному набору правил. SQL/ORM — только repositories,
handlers тонкие; один now UTC на операцию. Не использовать выдачу первой
страницы, sample, iter_all или загрузку всех ORM/DTO в Python для агрегатов.

Scope — только свои UserDomain, WHOIS по registrable parent, SSL/email по
исходному domain. Два своих поддомена одного родителя — две tracked записи;
join не умножает counts. Wishlist считается отдельно и не входит в tracked
health/expiry/risks. Чужие домены/группы/notification rows недоступны.

Минимальные реальные показатели /statistics: totalDomains, withExpiry,
withoutExpiry, expired, expiring7, expiring30, sslNear, noDmarc,
silentWhois, wishlistCount и avgHealth. Названия/типы зафиксировать в DTO,
без loose any/getattr fallback. Expiring7 соответствует crit, expiring30 —
soon, withoutExpiry — nodata, silentWhois — silent, sslNear/noDmarc —
одноимённым фильтрам TASK-0109. Числа /dashboard должны совпадать с total
соответствующих /portfolio queries; профиль More совпадает по tracked и wish.

Переиспользовать общие SQL predicates/utc_days/health_expression из TASK-0109,
при необходимости аккуратно извлечь shared base query. Не копировать ещё
одну несовместимую версию правил. Missing/failed email не считается отсутствием
DMARC, unknown SSL не считается истекающим, null expiry не означает свободный
домен. Health формула/legacy unknown score=0 остаются текущими; global
avgHealth — floor среднего по всем tracked, null при пустом портфеле.
Не выдавать пустой портфель за плохое здоровье. TopRisks — глобальные пять
tracked с health<70, health ASC/id ASC, со scoped реальным положительным id,
корректным DTO; ограничение применяется в SQL до batch shaping.

Distribution сохраняет ключи 0-30 (0<=days<30), 30-90 (30<=days<90),
90+ (days>=90), добавляет expired (<0) и nodata (нет expiry).
Каждый tracked входит ровно в одну корзину; сумма равна totalDomains,
никаких отрицательных корзин от вычитания несовместимых счётчиков.
WHOIS daysLeft — разность UTC dates, как PortfolioQuery, включая 0/6/7/29/30/
89/90 и timestamp со смещением timezone. renewalBudget пока неизвестен:
nullable/unavailable, UI не представляет 0 как подсчитанную стоимость.
Старые ключи без необходимости не удалять; новую null-семантику проверить
через реальные consumers, а не только isolated mocked component.

### Calendar: точный месяц и доступная agenda

Сохранить GET /calendar и существующие heat/agenda поля. Month — строгий
YYYY-MM (год 0001..9998); default от текущей UTC date; invalid — 400 с error
code до DB, без молчаливого fallback. Только WHOIS expiries текущих своих
tracked, UTC month interval [start,next_month), unknown исключён. Heat —
полный count по UTC date выбранного месяца, через SQL aggregation <=31 rows.
Agenda — scoped SQL selection до LIMIT/OFFSET, date UTC ASC/id ASC; default
limit50, 1..200, offset>=0 bigint, total/limit/offset. Не читать все домены
ради месяца или все записи месяца ради страницы. Для выбора дня допустим
параметр day=YYYY-MM-DD внутри month (invalid — 400); heat остаётся за весь
месяц, agenda/total — за выбранный день. Сохранить display date, добавить
явный dateIso и использовать его в UI вместо разрезания DD.MM.YYYY.

UI показывает весь месяц и реальные next/previous agenda, без hidden cap100/
slice(0,5). При смене месяца/дня — page0, matching header/heat/items, stale
success/error не подменяют новый месяц. Пустой месяц/день, loading/error/retry
различаются; переход открывает только настоящий tracked id. iCal пока не
реализован: убрать активную stub-action либо показать disabled с честным
RU/EN пояснением «планируется», без имитации экспорта. Сам ICS — TASK-0123.

### Alerts: действительный журнал отправок и безопасная навигация

Сохранить GET /alerts как scoped чтение существующего SentNotification.
Журнал описывает только реально имеющиеся rows; не обещать полную историю
всех изменений или доставку, которую эта таблица не доказывает. Добавить
limit/offset/total с той же строгой пагинацией и стабильным sent_at DESC/id
DESC до LIMIT/OFFSET. Filter=all|expiry|ssl|changes применяется сервером до
count/page. Явно отобразить реальные notification_type в категории: expiry —
WHOIS expiry; ssl — все текущие SSL types; changes — остальные известные
change/problem/DNS/email/subdomain/Wishlist types. Новые/неизвестные types
видны в all с безопасным локализованным fallback; mapping сверить с senders,
без потери строк и предположения по одному prefix.

Notification id остаётся id журнала. Отдельный domainId — только собственный
UserDomain по точному исходному domain, иначе null (включая удалённый домен/
Wishlist-only/чужой tracked). Batch/SQL join без N+1, current ownership перед
открытием карточки. UI не использует notification.id или запасной id=1 для
tracked API; при null показывает запись без активной ссылки. Временная метка
имеет ISO поле, RU/EN текст типа/дней из реальных данных, без выдуманного
old/new. Не хранить/раскрывать WHOIS контакты, notes или чужие данные.

Read state отсутствует в схеме: GET явно сообщает readStateSupported=false,
unreadCount=null и unknown unread, UI не показывает работающие unread/mark
controls. POST /alerts/read возвращает явный 501 read_state_unavailable,
без ok/marked и ложного audit «marked read». Auth остаётся обязательной.
Не добавлять read-state schema в обход TASK-0111/ADR. Это честное ограничение
текущего журнала, не фиктивный успех при сохранении только в React state.

### UI, проверки и обратная передача

Dashboard, StatsScreen, Calendar, Alerts и затронутый More: typed response
contracts/валидаторы (malformed response — error, не empty/0), реальные RU/EN
из сохранённого User.language. Перезагрузка при входе/возврате после add/
import/remove/Wishlist mutation; профиль и статистика не остаются устаревшими.
Loading/error/retry/empty различаются, generation/abort guards покрывают
поздние success/error и unmount. Accessible controls на mobile width.
Dashboard KPI links/task0109 state/group/page reset сохраняются; all/soon/
ssl_near/no_dmarc ведут к той же выборке, которую считает число.

- HTTP с настоящими моделями/spec/autospec: auth/ownership, DTO/strict params,
  empty/error, прямые endpoints и все entry paths, без SQL в handlers.
- PostgreSQL commit→новый AsyncSession: >200 tracked и wish/foreign,
  WHOIS parent/original caches, unknown/failed, UTC month/day/expiry boundaries,
  global average/top5/distribution, equality aggregate↔portfolio counts.
  После добавления/удаления tracked и Wishlist реальные counts меняются.
- Calendar >100 истечений, tie dates и разные UTC timezone: full heat,
  несколько pages/day filter, без потерь/дублей и тихой обрезки. Alerts >50,
  tie sent_at, type filters, deleted/wish-only/foreign domainId null,
  notification id заведомо отличается от tracked id. Read не сообщает success.
- Synthetic bulk 50k одним INSERT SELECT: aggregate SQL и одна agenda/risks
  page не грузят весь портфель/50k ORM; число queries/returned rows bounded,
  без 50k отдельных INSERT/HTTP и хрупкого time threshold.
- App-level RU/EN: More→stats, dashboard→matching filtered list, calendar
  month/day/pages→правильная карточка, alerts page/category→domainId,
  null domainId без tracked запроса, no fake read/ICS success; loading/error/
  retry/empty, malformed DTO, concurrent late responses, counts после mutation.
- Сохранить все add/settings/groups/Wishlist/import-export/portfolio/auth/
  handoff, Unicode CSV, DENIC/51-52 callbacks и VDS/frontend CI. Workflow,
  lockfiles, icon assets, auth/CORS/TTL не менять ради этой задачи.
- Ruff/Black/mypy, frontend tests/build, полный PostgreSQL/Redis CI,
  handoff validate. Новый session с ограничениями smoke; только synthetic
  локальные данные. Submit после зелёного CI кода, отдельный status commit,
  проверить все checks конечного SHA и вернуть PR архитектору. Следующие
  задачи не начинать, самостоятельного merge/deploy нет.
