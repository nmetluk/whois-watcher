# Решение по resolver conflict TASK-0135

Дата:2026-12-10. Роль:архитектор. Issue #85, комментарий исполнителя
https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580073741.
Проверены первичные PyPI metadata aiogram3.22/3.29.1/3.34, ARQ0.28,
aiohttp3.14.5 и опубликованный RedisStorage. Graph с сохранённым Redis extra
имеет несовместимые диапазоны. Ссылки/точные границы — в TASK-0135.
Продукт и окружения исполнителя не изменялись, новый resolver/compatibility
run архитектором не объявляется выполненным.

Выбран к проверке вариант1 исполнителя: сохранить baseline aiogram[redis]
3.22/Redis5/ARQ0.28, единственный явный root override aiohttp>=3.14.5,<3.15.
Это осознанный выход за upper bound aiogram, не upstream-supported graph.
Не разрешены другие overrides, удаление extra, скрытые metadata patches или
понижение transport в affected range. Остальной runtime triage продолжается.

Допуск условный: реальные localhost AiohttpSession/Bot обычные методы/малый
file multipart/ошибки/close, inbound webhook/root/subapp/auth/uploads, реальный
RedisStorage/FSM/TTL и ARQ worker/Job/None/lifecycle на Python3.11/3.12, полный
существующий CI. Никаких production/Telegram/эксплуатационных проверок.
Если совместимость не подтверждается — вопрос в Issue, без ослабления gate.

Известный mismatch dependency checker сохраняется честно, не объявляется
зелёным и не скрывается вместе с другими ошибками. PR/session содержат
published-vs-resolved matrix, exact lock/version/hash, ADR/решение и отдельную
open follow-up задачу снятия override после совместимого upstream graph.
Это не production deploy approval. Task/ACTIVE/STATE публикуются архитектором;
свою прежнюю ветку исполнитель обновляет merge main, без повторного claim.
