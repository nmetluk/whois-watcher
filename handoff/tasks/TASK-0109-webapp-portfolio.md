---
id: TASK-0109
title: WebApp: пагинация и устойчивый поиск большого портфеля
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0105, TASK-0106, TASK-0107, TASK-0108]
branch: task/0109-webapp-portfolio
owner: codex
session: docs/sessions/2026-12-10_task-0109-webapp-portfolio.md
pr: https://github.com/nmetluk/whois-watcher/pull/80
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/79
validated_head_sha: fea781ae5d8f656e7de18944785e76776a358cc5
merge_commit: 221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6
---

# TASK-0109 — WebApp: пагинация и устойчивый поиск большого портфеля

## Цель и контекст

Убрать предел отображения первой страницы, согласовать total/offset/filter/group. Отменять или игнорировать устаревшие запросы поиска, сохранять выбранные фильтры при возврате из карточки.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

webapp/src/screens/ListScreen.tsx; webapp/src/App.tsx; src/bot/webapp/api.py; src/db/repositories/domains.py

Портфель >50 доменов доступен целиком без пропусков/дублей. Быстрый ввод не подменяет новые результаты старыми. Фильтры dashboard и групп реально применяются. Репозиторные запросы и интеграционные тесты на Postgres, без загрузки всего портфеля для одной страницы.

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

TASK-0104–0108 приняты; последняя приёмка — PR #78, merge
`e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`.
Назначение — [Issue #79](https://github.com/nmetluk/whois-watcher/issues/79).
Новый claim из чистого актуального main, ветка `task/0109-webapp-portfolio`,
один новый PR. Не продолжать предыдущую ветку импорта/экспорта.

### Подтверждённое исходное состояние

- ListScreen запрашивает limit=50, но не имеет пагинации. Query/filter/sort
  локальны и теряются при размонтировании карточкой; group отдельно живёт
  в App. Guards позднего ответа уже есть — сохранить и расширить на page.
- Общий /portfolio делает overfetch 2×limit и фильтрует результат в Python;
  total/страницы расходятся. crit ошибочно пересекается с EPP critical вместо
  самостоятельного срока <7 дней. Group SQL-путь лучше, но имеет иную семантику.
- sort выполняется после page, added сортируется по DD.MM.YYYY строке,
  health — только внутри страницы. Query по регистратору есть лишь у group.
- Dashboard goToListWithFilter показывает toast, не меняет запрос. SSL <90
  ошибочно ведёт к problem, а «Без DMARC» к silent. Реальные агрегаты самого
  dashboard пока sampled — их исправление относится к следующей TASK-0110.
- _batch_caches делает несколько SELECT на каждый домен страницы. Не читать
  весь портфель и не переносить N+1 в новую пагинацию/сортировку.

### Серверный контракт

Сохранить GET /portfolio и items/total/limit/offset. User берётся только из
auth. Default limit=50, допустимо 1..200; offset>=0 в диапазоне bigint.
Неверные числа/неизвестные filter/sort — 400 с явным error code, а не silent
fallback. Group ID валидируется/проверяется по текущему владельцу; чужая или
несуществующая группа — 404. Строгие defaults сохраняют прежние валидные URL.

Один нормализованный query-контракт для rows/count/order: user + group + q +
filter, всё до LIMIT/OFFSET. Один now на операцию. Никаких фильтров/сортировки
ограниченной страницы для получения глобального результата и total. Пустая
своя группа даёт items=[]/total=0; несколько membership не дублируют домены.
Thin handlers → service/query DTO → repositories; SQL/ORM только repositories.
Старый bot /list и callers DomainRepository не менять на WebApp-семантику
по умолчанию. При смене сигнатур проверить все entry paths с autospec.

Для WebApp календарный daysLeft — разность UTC дат, как у текущего
_days_left. Применить одинаково к группам и общему портфелю:

| filter | Значение |
|---|---|
| all | все собственные tracked UserDomain |
| soon | 0 <= daysLeft < 30 |
| crit | 0 <= daysLeft < 7; EPP-флаги не обязательны |
| expired | daysLeft < 0 |
| nodata | нет WHOIS-кэша или expires_at; это неизвестный срок, не свобода |
| problem | EPP clientHold/pendingDelete/redemptionPeriod из текущего WebApp |
| silent | is_muted либо все четыре legacy expiry/ns/registrar/status notify выключены |
| wish | отдельная таблица Wishlist, прежний явный DTO/отрицательные IDs |

Сохранить legacy смысл silent, но назвать UI-фильтр точно (основные WHOIS
уведомления выключены); он не обещает отсутствие всех SSL/DNS/email сигналов.
Nodata подписать как отсутствие срока WHOIS, без ложного «домен свободен».
Даты на границах сегодня/6/7/29/30 дней проверить с разными часами UTC и
timezone-aware timestamp, не полагаться на timezone БД.

Добавить отдельные drill-down filters ssl_near и no_dmarc для dashboard:
ssl_near — существующий сертификат с not_after и SSL daysLeft <90 (включая
expired); отсутствие сертификата/даты не считать нулём дней. no_dmarc —
успешная email-проверка без ошибки, без dmarc_policy И dmarc_subpolicy;
missing/placeholder/failed cache не подтверждают отсутствие DMARC. Настоящие
имена полей сверить с ORM, без getattr fallback. WHOIS по registrable-родителю,
SSL/email/DNS по исходному домену; не делать запросы к источникам из HTTP.
Глобальные dashboard числа пока не объявлять исправленными — TASK-0110.

Q — literal case-insensitive substring по имени/регистратору; trim,
существующая IDN/punycode нормализация. Проверить полный IDN и полную Unicode
label, punycode, регистр, wildcard-символы %, _ и backslash как литералы.
Произвольный partial Unicode→punycode substring без сохранённого Unicode
индекса не обещать; новую схему поиска не вводить молча. Ограничение q —
Limits.webapp_search_max_chars default512, превышение 400 без усечения.

Sort глобально до пагинации: expiry ASC NULLS LAST, name ASC по каноническому
домену, added DESC по timestamp, health ASC (наиболее проблемные первыми).
Каждый порядок имеет стабильный ID tie-breaker, не display-строку даты.
Health соответствует существующему compute_health_score и HealthInputs,
новую формулу не вводить. Если нужен SQL expression, защитить parity с
Python на настоящих cache/UTC date/null/status/SSL/email ветках и clamp 0..100.
Нельзя получать health-sort загрузкой всех строк в Python. Для Wishlist
сохранять отдельную семантику/нулевой legacy health и стабильный порядок;
не придумывать score мониторинга. Default GET /wishlist остаётся added DESC.

Wishlist mode также получает правильные q/sort/count/offset через scoped
repository query, сохраняя канонический DTO/GET Wishlist и read/add/remove.
Wishlist не является tracked: group+wish остаётся пустым, ownership группы
проверяется; не смешивать обе таблицы по note и не отправлять отрицательный
id в tracked settings/groups/detail. Сохранять старые API поля/callers.

Связанные кэши/membership получать batch для текущей страницы, не по одному
на домен. Число запросов/загружаемых строк не растёт с размером всего портфеля
ради одной страницы; count и SQL-sort могут работать по всей scoped выборке.

### UI и навигация

Typed list state (q/filter/sort/group/page или offset) хранится выше ListScreen
или эквивалентно переживает его размонтирование. Настоящие next/previous и
показ диапазона/total, доступ ко всем >50/>200 доменам. Одна текущая страница
достаточна; не накапливать весь 50k портфель в браузере ради поиска.
При смене query/filter/sort/group — первая страница, при back из карточки —
тот же запрос/страница и восстановление scroll после matching response.

Dashboard links реально устанавливают all/soon/ssl_near/no_dmarc, с явным
сбросом старого group/page, а не toast/подменой другим filter. Group navigation
реально устанавливает group и начинает с первой страницы. После mutations
add/import/remove/membership перечитывать авторитетные rows/count; если
страница опустела после удаления, перейти к допустимой странице. Удалённая
выбранная группа — прежний понятный reset, защищённый от старого 404 ответа.

Loading/error/retry/empty различаются; ошибка не маскируется пустым портфелем.
Пустая filtered/search выборка — «нет совпадений» с действием сброса; initial
empty portfolio сохраняет add-flow. Запоздалые ответы старой query/page,
включая ошибки, не перетирают новый view. AbortController либо generation
guards, request pending не создаёт дубликаты навигации. Новые/изменённые
тексты RU/EN, сохранённый User.language, accessible controls/mobile width.
Не показывать искусственный progress/фиктивный success.

### Проверки и обратная передача

- HTTP/ORM/autospec: query validation/defaults, все фильтры/сочетания group/q,
  count/rows/order, ownership/404/auth, Wishlist mode и исходные contracts.
- PostgreSQL: >200 записей и несколько страниц, одинаковые expiry/added/health,
  точный total/без дублей/пропусков/double offset, совпадение за первой общей
  страницей, все sort глобально, границы UTC/NULL, правильный registrar/IDN
  search, буквальные wildcard-символы, чужой владелец, группы/Wishlist.
- Health SQL/Python parity и новые SSL/DMARC filters на настоящих моделях;
  unknown/failed не выдаются за отсутствие записи. Синтетический bulk smoke
  50k доменов: запрос одной страницы ограничен размером страницы и batch
  queries; без 50k одиночных INSERT/HTTP-запросов и хрупкого time threshold.
- Frontend/App-level: страницы >50/>200, search→filter→sort, быстрые
  конкурирующие ответы/ошибки, меню группы/dashboard links, карточка→back
  с той же страницей/query/scroll, empty last page после mutation, error/retry,
  Wishlist без tracked API. Реальные RU/EN, не только isolated mocked ListScreen.
- Сохранить add/settings/groups/Wishlist/import-export/handoff, Unicode CSV
  и DENIC/51-52 callback regressions, /csv/download и VDS/frontend CI;
  Ruff/Black/mypy, полный PostgreSQL/Redis CI, handoff validate.
- Новый session, submit после CI кода, отдельный коммит статуса и CI его SHA;
  вернуть PR архитектору, следующие задачи не начинать. Миграций не ожидается;
  новая схема/формула/семантика сверх этого — вопрос в GitHub до реализации.
  Production deploy не поручен, production данные для тестов не читать.
