# TASK-0105 — реальные настройки, профиль и уведомления WebApp

Исполнитель: Codex. Основание: [Issue #71](https://github.com/nmetluk/whois-watcher/issues/71),
полная спецификация TASK-0105 в main `1e09b2269d8b0d2b13bf94a97042fe33a7164986`.
Ветка `task/0105-webapp-settings` создана новым проверенным claim --owner codex,
claim опубликован отдельным коммитом. TASK-0104 и TASK-0133 остаются done.

## Backend и контракт

Новый WebAppSettingsService содержит явные JSON↔ORM whitelist, валидацию и
DTO. User GET/POST/PATCH /settings согласованы: language, timezone, notifyHour,
notifyDays, notifySslDays, subdomainIntervalDays. Поддержаны только два явных
legacy alias: notify_days/notify_at_hour. Неизвестные/readonly поля,
несуществующий default_language, повтор aliases, пустой/malformed/non-object
patch, null non-null User-полей, строки/float/bool вместо integer отвергаются
400 до изменения настроек. Дни 1..10 × 1..365 нормализуются уникально по убыванию;
час 0..23, интервал — по Limits, timezone проверяется ZoneInfo, включая отказ
абсолютным/ненормализованным/traversal-путям. Сначала валидируется весь patch.

Profile DTO содержит firstName/lastName/username и собственные
profile.domainsCount/profile.wishlistCount; только реальные User/подписанный
Telegram auth и scoped count repositories. Нет ORM целиком, Telegram ID,
contacts или notes. Имя/username без источника возвращаются null. User после
update перечитывается из repository с populate_existing: ответ не использует
старый request.user snapshot. Readonly limits.maxSubdomainIntervalDays сообщает
клиенту действующий кап сервера.

GET/PATCH /domain/{id}/settings scoped по User.id + UserDomain.id. settings
содержит все 21 существующих boolean и три nullable override из task-файла.
Отсутствующее поле сохраняется, false и explicit null не теряются. effective
содержит notify_days, notify_ssl_days и subdomain_check_interval_days с
приоритетом override → текущий User default. Чужой/отсутствующий домен — 404;
слишком большой для PostgreSQL bigint ID не доходит до SQL. Общий кэш и чужие
подписки не меняются. GET/изменения идут через новые scoped repository методы.

Legacy /toggle сохранён для expiry/ns/registrar/status и общего WHOIS toggle
с его прежними четырьмя дефолтами; enabled теперь только JSON true/false.
is_muted сохраняет индивидуальные флаги, track_* не подменены notify_*.
CORS добавляет PATCH только для настроенного origin; preflight не требует
initData, реальные запросы по-прежнему проверяют подпись/TTL/auth. CORS-headers
для разрешённого origin присутствуют и у auth-ошибок.

Подписанный auth DTO дополнен language_code. Только новому пользователю
задаётся поддерживаемый язык из подписанного initData; существующий
User.language автоматически не меняется. Алгоритм подписи/TTL не ослаблялся.
Миграций и новых ORM-полей не требуется.

## UI

SettingsScreen и профиль «Ещё» используют реальные API, loading/error/retry,
редактирование только после загрузки, partial patch и pending guard. После
записи выполняется повторный GET; success появляется только после подтверждения.
При ошибке ввод сохраняется. Демо НМ/@user/Free, счётчики из пустого массива
и фиктивное сообщение о готовом экспорте из меню удалены; UI экспорта не
реализовывался. Профиль без имени/username не подменяется выдуманным человеком.

Карточка домена использует DomainSettingsPanel: все toggle'ы имеют отдельные
локализованные accessible labels, overrides показывают effective value и
управление наследованием с явным null при сбросе. Успех проверяется GET,
ошибка не выдаётся за сохранённое состояние. Сохранённый язык применён к
настройкам, профилю, навигации и add-flow; устройство — первоначальный fallback.
Запоздалый startup GET не отменяет более новый подтверждённый выбор языка.
Нет localStorage-копии настроек: reload читает сервер. Новые строки RU/EN,
существующий иконковый сабсет и VDS/frontend CI сохранены.

## Проверки

- 1417 unit-тестов полным локальным прогоном, затем отдельно добавленная
  exhaustive ORM-whitelist регрессия: 1 passed. Текущий полный набор проверяет CI.
- 148 HTTP/settings/auth тестов после расширения legacy toggle/языка + отдельная
  whitelist-регрессия. Реальные User/UserDomain; spec/autospec для границ.
  Проверяются каждый mutable field, GET→PATCH→GET, нормализация, false/null,
  reset, mixed invalid patch без частичной записи, auth/ownership/CORS.
- 64 frontend-теста: типизированные DTO/API, profile/counts, load/save/reload,
  error/retry/pending, все 21 boolean, overrides/null, настоящие RU/EN,
  приоритет сохранённого языка и late startup response; add-flow сохранён.
- TypeScript/Vite, icon budget, Ruff/Black, mypy src (166 файлов), handoff validate.
- Добавлен PostgreSQL integration round-trip User + UserDomain с commit и
  новым AsyncSession, всеми flags/overrides, наследованием, вторым владельцем,
  mixed invalid patch и реальными scoped счётчиками. Запускается в существующем
  полном PostgreSQL/Redis CI, без новых runner'ов/workflow или production данных.

## Локальный UI-smoke и ограничения

На 390×844 проверены профиль, ошибка timezone без потери ввода, нормализация
дней, час 0, язык после reload, сохранение false, override и сброс к User-default.
Для браузера использовался временный localhost API с синтетическими ORM/DTO
и теми же чистыми validators, вне git/production bundle; это не настоящий
Telegram/production DB smoke. Шрифт иконок в IAB preview отображал лигатуры
текстом; неизменённые CSS/font отвечают HTTP 200 и font-budget проходит.
Эта browser-среда не служит подтверждением финального рендера в Telegram;
реальная мобильная проверка остаётся отдельной. Файлы шрифта/иконок не менялись.
Снимки фиксируют функциональный smoke, а не production-профиль.

![Локальный synthetic UI: пользовательские настройки](assets/task0105-user-settings.jpg)
![Локальный synthetic UI: наследование доменных настроек](assets/task0105-domain-settings.jpg)

Группы/Wishlist UI, импорт/экспорт, статистика, пагинация и новые профили
уведомлений не реализовывались. Production deploy, миграций и merge нет.
Архитектурных вопросов по текущей схеме/семантике не возникло. Передача —
новый PR, submit после полного зелёного CI, затем CI финального коммита статуса.

## Сдача на ревью

[PR #72](https://github.com/nmetluk/whois-watcher/pull/72) открыт без merge.
На `0923f974a3d3ac47b8114f3e8b3994dca93a6a8c`
[полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48193768354)
зелёный: **1443 backend-теста** на PostgreSQL/Redis, в том числе новый
`test_user_domain_settings_postgres_roundtrip_and_ownership`, и **64 frontend-теста**,
build, Ruff/Black/mypy. [Handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48193768123)
также успешен. Проверка очень длинных и NUL timezone отдельно даёт
SettingsValidationError, без исключения файловой системы.

Submit проверил этот настоящий PR/head и все checks, записал PR/session,
validated_head_sha и in_review, пересобрал INDEX. После отдельного коммита
статуса исполнитель проверяет полный CI конечного SHA и возвращает PR
архитектору, без цикла обновления SHA-свидетельств и без самостоятельного merge.
Временные localhost preview-процессы остановлены; синтетический API в git
и production bundle не входит.
