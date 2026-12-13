# WebApp: smoke check и компактные иконки

## Проверка публичного приложения

Для включения `WEBAPP_HEALTH_ENABLED=true` в окружении scheduler согласуйте
изменение конфигурации и выполните [штатный выпуск](release-operator-guide.md)
со свежим проверенным ручным backup; для managed target не пересоздавайте
scheduler отдельно в обход плана. По умолчанию проверка выключена, чтобы
локальные/dev установки не обращались к публичному домену.

Cron каждые пять минут проверяет вычисленный `settings.webapp_url`:
HTML 200 с root и module/stylesheet references, доступность непустых JS/CSS
с правильным MIME, затем 401 JSON на API без Telegram авторизации. Редиректы
и ссылки на assets другого origin отклоняются. HTML ограничен по размеру,
число assets и таймаут каждого запроса ограничены настройками Limits.

Алерт в существующий админ-канал проходит через AlertService с Redis-дедупом.
В нём только стадия ошибки: entrypoint/script/stylesheet/api_auth. Содержимое
ответов, URL и данные пользователей не передаются. Проверка не имитирует
подписанную Telegram сессию и не заменяет тест на реальном телефоне.

Лимиты: WEBAPP_HEALTH_TIMEOUT_SECONDS (15), WEBAPP_HEALTH_MAX_HTML_BYTES
(262144), WEBAPP_HEALTH_MAX_ASSETS (16). Проверка всех assets ограничена
максимумом их количества и таймаутом каждого запроса.

## Иконки

Приложение использует subset исходного Apache-2.0 Material Symbols Rounded
из npm material-symbols. CSS и variable axes сохранены. Файл сокращён с
5347800 до 96696 байт; все 74 используемые ligatures проверены при генерации.
Лицензия сохранена рядом с файлом шрифта.

После добавления новых иконок:

```sh
npm ci --prefix webapp
uv run --no-project --python 3.12 --with 'fonttools[woff]==4.63.0' python scripts/build_icon_font.py
npm run build --prefix webapp
```

Скрипт собирает строковые литералы из TypeScript, пересекает их с набором
символов установленного material-symbols и генерирует font + manifest.
prebuild проверяет покрытие новых литералов и бюджет 256 KiB. Для динамического
имени из нового внешнего источника нужно добавить его в явный набор литералов
до генерации. Не импортируйте полный rounded.css: это вернёт полный шрифт.

Сборка frontend в CI добавлена отдельным PR #62; эта задача от него не зависит
по Python API и не меняет его настройки кэша/деплоя. Обе доработки должны быть
сохранены при объединении main.tsx.
