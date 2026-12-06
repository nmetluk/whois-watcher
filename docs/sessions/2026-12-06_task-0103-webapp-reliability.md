# TASK-0103 — WebApp reliability и payload

**Дата:** 2026-12-06 · **Ветка:** task/0103-webapp-reliability · **Исполнитель:** Codex

Добавлен opt-in публичный WebApp smoke check в ARQ scheduler каждые пять
минут. Проверяет entrypoint, JS/CSS и unauthenticated API, не следует
редиректам/внешним assets, ограничивает время/размер/число запросов. Ошибка
отправляется существующим AlertService с дедупом. Отсутствие конфигурации
бота/Redis не ломает scheduler. WEBAPP_HEALTH_ENABLED по умолчанию false.

Шрифт Material Symbols сокращён до 96696 байт, все 74 используемых ligatures
сохранены. CSS и variable axes сохранены, upstream Apache license приложена.
Генератор и prebuild проверяют новые литералы, manifest и бюджет 256 KiB.
TypeScript/Vite сборка прошла. Локально проверено отсутствие пропущенных
ligatures через GSUB subset шрифта.

13 HTTP/cron тестов проходят, mypy проверяет 164 файла. Остальные проверки
и полный CI фиксируются в PR. Миграций нет. Production в этой сессии пока
не изменён; cron включается только после деплоя и проверки публичного адреса.
Авторизованный запуск на настоящем телефоне не проверялся агентом.
Инструкции оператора: docs/webapp-monitoring.md.

Browser smoke локальной сборки: иконки меню, поиска, ошибки и нижней навигации
визуально отображаются. Локальный dev frontend не подключён к backend
(ожидаемый HTTP 502), авторизованный портфель не проверялся.
