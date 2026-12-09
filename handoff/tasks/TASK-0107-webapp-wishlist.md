---
id: TASK-0107
title: WebApp: рабочий независимый Wishlist
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0105, TASK-0106]
branch: task/0107-webapp-wishlist
owner: codex
session: docs/sessions/2026-12-09_task-0107-review-fixes.md
pr: https://github.com/nmetluk/whois-watcher/pull/76
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/75
validated_head_sha: b93654cf836312493e62ff115c5a54e8892d1f7c
merge_commit: 5d0edf3394829ea38702716f8612cfe9ab92918f
---

# TASK-0107 — WebApp: рабочий независимый Wishlist

## Цель и контекст

Реализовать read/add/remove Wishlist поверх существующей отдельной таблицы и репозитория. Добавление должно записывать данные, а не только audit-событие.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/db/repositories/wishlist.py; src/bot/webapp/api.py; webapp/src/screens/MoreScreen.tsx

Wishlist и tracked независимы (ADR 039); duplicate идемпотентен. После перезагрузки записи остаются. Валидация IDN/PSL и лимиты через существующие компоненты. Ownership и реальные repo-вызовы защищены autospec-тестами.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.

## Конкретизация контракта архитектором — 2026-12-09

TASK-0104–0106 приняты в main; последняя приёмка — PR #74, merge
`f7a0670d374e537e91a1e09fd3744cf795f4a2cc`.
Назначение — [Issue #75](https://github.com/nmetluk/whois-watcher/issues/75).
Новый claim из чистого актуального main, ветка `task/0107-webapp-wishlist`,
один новый PR. Не продолжать ветку групп TASK-0106.

### Подтверждённое исходное состояние

- Таблица Wishlist и WishlistRepository (add UPSERT, exists/remove/count,
  list_with_whois, subscribers, mark_notified) уже есть. Лимит ADR 039 —
  отдельный count wishlist с тем же порогом Limits.max_domains_per_user.
- POST /wishlist создаёт только audit, не вызывает repository.add. GET
  отбрасывает уже полученный WHOIS, всегда показывает noData и подменяет
  total размером страницы до 200. WishlistScreen — stub.
- `/portfolio?filter=wish` имеет отдельную форму wishlist DTO, также
  отбрасывает кэш. Wishlist id там отрицательный; это не UserDomain.id.
  `_shape_domain` не должен определять wishlist по UserDomain.note.
- Bot wishlist-handler уже содержит похожую логику. Переиспользовать
  нормализацию/валидацию/репозитории, не вызывать Telegram handler из HTTP
  и не копировать известный порядок limit-before-duplicate.
- Два интеграционных дефекта препятствуют рабочему wishlist-only/поддоменам:
  `WhoisCacheRepository.delete_orphans` учитывает только UserDomain.domain,
  а `_enqueue_wishlist_notices` передаёт WHOIS-родителя вместо sub.domain.
  В результате cleanup может удалить нужный кэш, а sender.exists не находит
  исходную подписку поддомена. Эти два узких исправления входят в задачу.

### Запись, независимость и фоновые проверки

GET/POST/DELETE /wishlist сохранить, заменить фиктивный успех настоящим
сервисом и scoped repository-операциями. Только текущий User.id из auth.
Handlers тонкие; бизнес-правила в сервисе, SQL/ORM — repositories.

- POST принимает ровно непустой JSON object {domain: string}. Malformed,
  non-object, missing/unknown/readonly поля, null/bool/числа вместо домена,
  неверное имя — 400 до любых записей. Существующие normalize_domain,
  is_valid_domain и offline PSL: URL/регистр/trailing dot и IDN нормализуются,
  IP/email/localhost/public-suffix-only вроде co.uk отвергаются.
- Каноническая Wishlist.domain сохраняет исходный нормализованный FQDN;
  registrable_domain/is_subdomain вычисляются существующим PSL. WHOIS cache
  и check_domain используют eTLD+1, не создают проверку WHOIS поддомена.
- Duplicate проверять до квоты: ниже/на/выше лимита одна своя запись остаётся
  одной; ответ 200 {ok:true, domain, status:already_wishlist}. Для новой записи
  count только wishlist, не tracking; лимит — 409 limit_reached до записи.
  Новая запись — 201 {ok:true, domain, status:added} после commit. Успех
  означает сохранённую подписку, не подтверждённую свободу/WHOIS-проверку.
  Конфликт UPSERT параллельного дубля также не создаёт вторую запись.
- Для каждой новой подписки ensure WHOIS-кэш родителя и enqueue существующего
  check_domain по нему через уже настроенный WEBAPP_ARQ_REDIS. Это нужно и
  при тёплом кэше, чтобы worker пересчитал wishlist-only TTL. Не запускать
  live WHOIS в HTTP и не заводить новую очередь/cron.
- Missing ARQ DI — 503 queue_unavailable до вставки новой подписки/cache;
  runtime enqueue failure — контролируемый 503 с rollback этих новых записей.
  Дубль можно подтвердить без нового enqueue, чтение/удаление от очереди
  не зависят. Проверить, что не остаётся неподтверждённой «живой» подписки
  после отказа очереди; None результата enqueue не трактовать как ошибку,
  если он означает штатную дедупликацию ARQ.
- DELETE использует нормализованный домен пути и текущего владельца,
  возвращает {ok:true, domain, removed:boolean}. Повтор/отсутствие собственной
  записи — removed=false; чужая запись этим запросом не удаляется и не
  раскрывается. Invalid domain — 400, а не 500 или произвольный SQL key.
- Добавление/удаление Wishlist не меняет UserDomain, его flags/overrides,
  группы и чужие подписки. Добавление tracking не удаляет Wishlist. Операции
  независимы даже для одного домена/поддомена и пользователя (ADR 039).

### Жизненный цикл подписки

Сохранить существующий триггер только old.registered=True → new=False;
первый fetch/placeholder, отсутствие expiry или ошибка источника не являются
освобождением. Существующий sender удаляет точную Wishlist-подписку только
после успешной отправки; при failed send/blocked user она не пропадает.
Новый API не рассылает Telegram-уведомления сам.

Cleanup WHOIS-кэша должен сохранять все registrable-родители, на которые
ссылаются Wishlist ИЛИ tracked UserDomain любого пользователя, включая
случай единственной подписки на поддомен. Удалять только настоящие orphan;
не перепроектировать retention остальных подсистем.

При событии родителя ставить sender с идентичностью исходного sub.domain,
чтобы exists/mark_notified соответствовали записи (в том числе если у одного
владельца есть родитель и поддомен). Для поддомена текст/UI явно объясняет,
что наблюдается регистрация eTLD+1; не утверждает отдельную регистрацию
поддомена. Проверить все callers сигнатур и реальные локали sender.
Не вводить новый delivery/outbox/history механизм в этой задаче.

### Чтение и UI

Явный Wishlist DTO и общий shaping для GET /wishlist и portfolio wish.
Домены/Unicode, время добавления и доступные WHOIS-поля — из настоящих ORM;
не выдавать пустой кэш за свободный домен, не придумывать registrar/expiry.
Для поддомена WHOIS от родителя, исходное имя сохраняется. DTO не возвращает
notes/контакты/чужие user_id. Не использовать getattr-fallback к полям,
которых нет в Wishlist; её id не используется для tracked settings/groups.
UserDomain.note — личная заметка, не источник membership Wishlist.

GET /wishlist принимает limit (по умолчанию 50, 1..200) и offset (>=0),
возвращает items/total/limit/offset. Неверные числовые параметры — 400.
Total — repository count по тому же владельцу, не len(items); порядок
стабилен при одинаковом added_at (id как tie-breaker). Доступ к списку
не ограничен первыми 200: достаточно обычного следующего блока/«ещё» в
WishlistScreen, без новой виртуализации/cursor-framework TASK-0109.

Из «Ещё → Wishlist» — настоящий список, loading/error/retry и пустое
состояние; форма добавления и удаление конкретной записи с подтверждением.
Успех только после сервера с reload; ввод при ошибке остаётся, pending
блокирует повтор, поздний ответ старой страницы/запроса не перетирает новый.
Duplicate имеет понятный идемпотентный результат; limit/queue/auth ошибки
не становятся «добавлено». После записи обновляются список/total/профиль,
вкладка portfolio Wishlist согласована с ним. Новые/изменённые тексты RU/EN,
сохранённый User.language приоритетен. Никаких console.log/demo toast вместо
действия, никаких tracked-settings/groups запросов с отрицательным id.

### Проверки и обратная передача

- HTTP read→add→read→remove→read с ORM/autospec; все типы/payload/ошибки,
  normalized URL/IDN, PSL родитель/public-suffix-only, limit до/на/после,
  duplicate на лимите, malformed JSON, auth и второй владелец.
- Missing/runtime-failed queue: 503 и нет insert/orphan записи; parent для
  ensure/enqueue, тёплый и пустой кэш. Не мокать несуществующий repo method.
- Реальный PostgreSQL commit + новый AsyncSession: сохранение/UPSERT duplicate,
  независимость tracked/wishlist/groups/flags, удаление только своего,
  total и несколько страниц (включая >200 записей и одинаковые added_at).
- Реальный PostgreSQL cleanup: wishlist-only, tracked-only, mixed, поддомены,
  другой владелец и истинный orphan; нужные кэши остаются в due scheduler.
- Registered→free / first-fetch / failed lookup, identity parent+subdomain,
  success→точное удаление и failed send→сохранение; реальные локали и
  autospec на изменённых внутренних границах. Сохранить старые wishlist tests.
- Frontend/App-level: меню→Wishlist→добавление→reload→удаление/отмена,
  error/retry/pending/duplicate/лимит/очередь, RU/EN, paging и отсутствие
  обращения к tracked API по wishlist id. Сохранить add/settings/groups/handoff,
  VDS routing и frontend CI; Ruff/Black/mypy, полный PostgreSQL/Redis CI,
  handoff validate.
- Новый session-отчёт, submit после CI кода, отдельный коммит статуса и
  зелёный CI финального SHA; вернуть PR архитектору, следующие задачи не
  начинать. Миграций не ожидается, production deploy не поручен.

Профили уведомлений, импорт/экспорт, общая пагинация портфеля, новый механизм
release/history/delivery и остальные фичи плана — вне этой задачи. Если
нужна новая схема/семантика — вопрос архитектору в GitHub до реализации;
production данные для тестов не читать.

## Повторная доработка по ревью PR #76 — 2026-12-09

[Архитекторское review](https://github.com/nmetluk/whois-watcher/pull/76#pullrequestreview-6252705722)
на `2e1f39e7d404582c38fe4ce91b9b8ff974c8febf`: два P2, merge отложен.
Продолжить ту же ветку/PR, не выполнять новый claim и не начинать TASK-0108.

1. `tests/fixtures/whois/example_de.txt` → настоящий parse_whois_text возвращает
   registered=True без expiry/registrar, а новый Wishlist DTO — False.
   Timestamp успешного fetch не доказывает отсутствие регистрации. В текущем
   кэше без достоверного отдельного подтверждения false возвращать unknown/null.
   Нужны parser→cache→DTO/оба GET и UI regressions; synthetic state=free не
   должен закреплять предположение «нет expiry/registrar → свободен».
2. При передаче sub.domain валидный `'a'*50 + '.example.com'` роняет sender:
   legacy WishlistAction.pack >64 байт до Bot.send_message. Полный domain для
   exists/mark_notified сохранить. Callback_data каждой кнопки ≤64 байт;
   для длинного payload допускается локализованный текстовый путь к /add
   и короткая клавиатура вместо непомещающегося legacy callback. Короткие
   действующие callbacks сохранить; не урезать валидные домены и не терять
   уведомление. Sender-level regression без мока _build_keyboard на длинный
   ASCII/IDN, RU/EN, callback byte lengths, send и точное удаление после
   успешной отправки; failed send сохраняет подписку.

После интеграции документов main — status in_review → claimed через CLI,
исправления и новый session результат, полный CI, submit, отдельный коммит
статуса и CI его SHA. Вернуть PR на повторное ревью без merge/deploy.

## Приёмка после исправлений — 2026-12-09

Оба P2 из раздела выше закрыты на `c04368eade40676959a65c46b105eb63c8f30e0f`;
PR #76 слит, merge `5d0edf3394829ea38702716f8612cfe9ab92918f`.
Done подтверждён CLI через GitHub. Итоговое review/CI и новое назначение:
`docs/sessions/2026-12-09_architect-accept-task-0107.md`, `handoff/ACTIVE.md`.
Предыдущие указания о возврате PR/запрете TASK-0108 — история первого ревью.
