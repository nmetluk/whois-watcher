# TASK-0135: допуск механической RequestKey адаптации

Дата:2026-12-10. Роль:архитектор. Вопрос исполнителя:
https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580391450.
На обновлённом graph исполнитель сообщил2failed/1809passed из-за первого
string key warning; это его результат, полный новый graph архитектором не
запускался. Проверены публичная документация RequestKey и source aiohttp3.14.5
Request.__setitem__, а также текущие request user/auth readers/writers в
src/tests. Источники и контракт опубликованы в TASK-0135.

Разрешена только механическая миграция User и WebAppAuthResult request context
на общие typed RequestKey экземпляры из dependencies, включая fixtures и
прямых readers. Circular import не вводить; TYPE_CHECKING либо нейтральный
dataclass module с сохранённым import path. Auth policy/JSON/payload names
не меняются, имя поля user в signed initData остаётся прежним. HMAC/TTL/401/user
load/create/touch/middleware order/saved language сохраняются.

Нельзя подавлять warnings/править aiohttp private state/вводить dual fallback.
Нужны настоящие first signed request и invalid auth regression, standalone и
mounted paths, отдельный запуск strict-warnings в свежем Python3.11/3.12,
общий suite/CI и все прежние client/FSM/ARQ/transport gates. Продуктовый код
архитектор не менял. Scope опубликован в main/Issue до продолжения работ,
существующий claim/ветка сохраняются; production/deploy не поручены.
