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
Нативная команда требует уже доступных OS browser prerequisites. Installer не
запускается с `--with-deps`, системные пакеты автоматически не устанавливаются.
После завершения удалите только свои временные сервисы/данные/browser directory.

## CI browser server — Q128-01

[Согласованный вариант](https://github.com/nmetluk/whois-watcher/issues/117#issuecomment-7662341828)
исключает зависимость от разных OS libraries трёх VDS. Из `webapp/`:

```text
node --test scripts/browser-server.check.mjs
node scripts/browser-ci.mjs
```

Это только native Linux/x64 CI с существующим Docker, без QEMU/нового daemon.
Host Node22, test driver, API и PG/Redis остаются на прежних путях; PG/Redis
services имеют random loopback ports/tmpfs. Только Playwright server/Chromium
запускаются в официальном Noble образе1.66.0:
`mcr.microsoft.com/playwright:v1.66.0-noble@sha256:53d5d5e3cd8179ce4918b00797931f5bc2c4ea4963349bef423e6d43628308e9`.
Index digest, сверенный архитектором:
`sha256:34fd38488e4367bb217f88795119f8f07eb2822ee8684d7f24d3430945319bbe`.
Первый pull — около999MB compressed, не обещание времени загрузки. Pull request
ограничен180s; измерение в job учитывает возможные уже существующие слои.

Driver берётся из frozen npm installation: проверяются installed/lock versions
1.66.0; копируются только cli/package/browsers metadata и lib (≤32MiB), без
symlinks, с отдельными0755/0644 permissions при runner umask0077. Original
node_modules не chmod'ится. В контейнер монтируется только эта копия readonly.
Нет Docker socket, host home, application files, tokens/SSH/GitHub credentials,
привилегированного режима или host network/IPC. `pwuser`, CPU1/memory1GiB/PIDs256,
actual image ID/platform/user/mounts/ports/caps проверяются inspect/uid перед
тестами. Это caps отдельного контейнера, не утверждение host-wide CPU ceiling.

Server доступен через random127.0.0.1 port + private64hex WS path. Endpoint
передаётся только child env, не GITHUB_ENV/консоли. Применяется поддержанный
`exposeNetwork: '<loopback>'`; dynamic API origin остаётся loopback. Closed
WS Host header `127.0.0.1:3000` соответствует внутреннему порту сервера при
случайном внешнем mapping; это только private Playwright transport, не обход
application Host/auth/CORS. Browser request guards и SDK response перехват
сохраняются. Child stdout/stderr redacts private path даже при connect failure;
traces/HAR/video не включаются.

Cleanup использует только записанный CID + UUID + проверенный profile. После
own stop/wait снимается только этот контейнер и собственная driver copy; images
и shared networks не удаляются. Потеря записи/несовпадение ownership → UNKNOWN,
retain/report, без broad scan/label guesses/force rm. Hard crash не даёт обещания
zero leaks. Реальный SIGTERM control запускает тот же Node entry, после
положительного browser/page шага ждёт доставки сигнала в исходный handler и
требует nonzero + confirmed cleanup; normal-return callback не должен
превращать cancellation в success. Контроль выполняется один раз в общем
browser job, sequential с journeys, а не новый параллельный helper. Current
native Release/Restore ownership protocol не меняется.

Существующий VDS smoke проверяет каждый из трёх хостов тем же helper:
`node scripts/browser-ci.mjs --smoke`. Это настоящий browser launch, localhost
HTTP200/видимый заголовок/mobile screenshot PNG и cleanup, не full WebApp proof.
Full18 WebApp tests выполняются отдельным общим job. Routing/fork policy,
permissions, runner services и прежние10/20min job limits сохраняются.
Primary: [официальный Docker](https://playwright.dev/docs/docker#remote-connection),
[connect/exposeNetwork](https://playwright.dev/docs/api/class-browsertype#browser-type-connect).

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
состояние; production Lua и error path дают настоящий 503 до business subscription write.
Обычная auth/user lookup/touch семантика сохраняется; нулевой SQL/всеобщий
rollback auth side effects этим тестом не заявляются.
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
