# WebApp browser scenarios

`npm run test:e2e` в `webapp/` запускает Chromium Headless Shell через
Playwright, собранный WebApp на `/app/` и настоящий
`src.bot.webhook.create_app` с API `/api/webapp/` на том же loopback origin.
Это тестовый сервер из `tests/integration/webapp_e2e_server.py`, не новый
production entry point. Production handlers, auth, admission, services,
repositories, transaction/commit и Redis/ARQ connection остаются настоящими.

## Воспроизведение

Нужны Node 22, Python 3.12 и отдельные **пустые синтетические** PostgreSQL 16
и Redis 7 на `127.0.0.1`. Используйте собственные временные сервисы, а не
пользовательскую БД или общий Redis. Задайте `POSTGRES_HOST`, `POSTGRES_PORT`,
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `REDIS_HOST`, `REDIS_PORT`.
Имя БД обязано начинаться с `ww_e2e_`; тестовый сервер отказывает другим БД.
Для Alembic нужны также синтетические `BOT_TOKEN`, `WEBHOOK_BASE_URL` и
`WEBHOOK_SECRET`. Это отдельные тестовые значения, не production secrets.
Перед командой миграции самостоятельно проверьте адрес и имя временной БД.

Из корня репозитория:

```text
uv sync --frozen
uv run --frozen alembic upgrade head
```

Из `webapp/`:

```text
npm ci
npm run build
npx playwright install chromium --only-shell
npm run test:e2e
```

Можно задать `PLAYWRIGHT_BROWSERS_PATH` в собственный временный каталог.
Installer не запускается с `--with-deps`, не устанавливает системные пакеты.
Отсутствующие OS/browser prerequisites — ошибка задания, а не разрешение
изменять runner или обходить browser sandbox. После завершения удалите только
свои временные сервисы/данные/browser directory. В CI отдельное задание
`WebApp browser scenarios` создаёт PostgreSQL/Redis services с random
loopback ports/tmpfs; принятая VDS/fork routing policy сохранена.

## Что проверяется

Семь пользовательских сценариев и два отрицательных startup controls выполняются
отдельно с сохранёнными RU и EN (18 tests):

- Видимый первый экран на mobile viewport 390×844: assets/CSS, API 200,
  настоящий empty state, навигация, отсутствие горизонтального overflow.
  До этого проверяются запрос настоящего SDK script из HTML, исполнение его
  локального ответа и вызов приложением `WebApp.ready()`.
- Добавление, duplicate, reload и повторное открытие карточки.
- Пользовательские timezone/hour=0 и domain notify_expiry=false после
  повторной загрузки и чтения нового сеанса БД.
- Настоящий CSV File: новый/существующий домен, точные counters, Unicode
  в note не становится доменом. При реальном Redis bad-state 503 File
  сохраняется; после устранения сбоя пользователь нажимает повтор сам.
- Создание группы, реальная membership, фильтр, detach без удаления домена.
- Wishlist add/remove независимо от уже существующей tracked-подписки.
- Signed owner/foreign owner, foreign GET/PATCH 404, missing/forged/expired
  initData 401; сохранение ввода и отсутствие лишней записи при 503/retry.

Каждый DB oracle открывает новый `get_session`, читает реальные ORM-поля и
проверяет committed state. Никаких session/handler/service/limiter mocks.
Failure fixture меняет ровно свой user write-budget key на некорректное
состояние; production Lua и error path дают настоящий 503 до записи.
Очередь настоящая, workers не запускаются: lookup остаётся pending, а не
выдаётся за успешный сетевой WHOIS. Проверка TLS/WHOIS здесь не выполняется.

## Изоляция, доказательства и ограничения

Подписанные initData создаёт существующий HMAC helper для тестового Bot
токена. Токен генерируется в private child env **после** frontend build,
не из production env; дополнительно проверяется его отсутствие в JS bundle.
SDK double и signed initData устанавливаются **только телом локального ответа
на настоящий запрос** `telegram-web-app.js` из страницы. `addInitScript` не
используется. Отсутствие тега даёт `sdk_script_not_requested`, отсутствие
исполнения — `sdk_script_not_executed`, удаление реального compiled ready-call —
`sdk_ready_not_called`. Оба отрицательных RU/EN controls читают настоящий
HTML/JS response и удаляют ровно один тег/call только для своей страницы;
исходные dist/source не изменяются. В ready-control SDK и signed API остаются
рабочими (settings200), поэтому отказ не маскируется auth ошибкой. Production
validation не меняется.
Saved EN проверяется при SDK language_code=ru. Bot transport допускает только
startup/shutdown методы без Telegram network. Python audit guard блокирует
внешние socket/DNS attempts, браузер блокирует внешние origins; единственное
внешнее SDK URL обслуживается локальным double. Каждый тест проверяет ноль
запрещённых попыток и browser pageerrors.

Private fixture control идёт через stdin/stdout, не HTTP. Репорт содержит
названия сценариев/версию браузера; request evidence ограничено
method/path/status. Подписи/headers/body не выводятся. Trace/HAR/video
отключены. `test-results/` игнорируется git; там только UI screenshots и
синтетический CSV. Начальный RU/EN screenshot сохраняется всегда, failure
screenshot — при отказе. CI log с exact SHA и 18 outcomes — каноническое
автоматическое доказательство; локальный screenshot сам по себе CI не заменяет.

Локально проверено Chromium Headless Shell **160.0.8195.19** (Playwright
**1.66.0**, revision **1259**), macOS arm64; CI использует Linux/Node22.
Playwright добавлен только как exact dev dependency; runtime React/fonts/icons
и Python lock не меняются. Первичные сведения:
[установка](https://playwright.dev/docs/intro),
[браузеры](https://playwright.dev/docs/browsers),
[CI](https://playwright.dev/docs/ci).

**Реальный Android/iPhone/Telegram mobile smoke не выполнялся.** Touch/mobile
viewport в Chromium не подтверждает реальный Telegram WebView, device keyboard,
загрузку File picker или SDK на телефоне. Это отдельная проверка владельцем.
