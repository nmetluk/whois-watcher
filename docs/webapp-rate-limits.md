# WebApp API admission (TASK-0142 / ADR043)

Лимиты действуют на проверенного пользователя после initData auth/user lookup
и до чтения body, business session, записи, audit или enqueue. CORS, квота
портфеля, byte/record caps импорта и bot command throttling остаются отдельными.
User identity не берётся из body/IP/forwarded headers. Auth/user create/touch
по-прежнему выполняется перед limiter, поэтому это не perimeter защиты auth.

| HTTP запрос | Общий budget | Дополнительный budget |
|---|---|---|
| Любой GET/HEAD в WebApp subapp | read120/60s | GET/HEAD matched /export: export5/60s |
| POST/PATCH/PUT/DELETE | write30/60s | POST matched /add и /wishlist: общий add100/3600s |
| POST matched /import | write30/60s | import5/86400s, один файл/запрос |

Узкие классы определяются по named matched routes, одинаково standalone и
mounted. Query и похожие URL не создают собственные counters. Generic budgets
учитывают также attempts, заканчивающиеся404/405/invalid ID/payload или
business503; POST alerts/read сохраняет501 после admission. Bulk — одна write
attempt, import — одна attempt файла независимо от строк. Refund отсутствует.
Другие незарегистрированные методы сохраняют router error. OPTIONS исключён
из limiter с прежней auth/CORS/routing семантикой; root health/static/webhook
вообще не входят в WebApp user middleware. HEAD сохраняет пустое тело ответа.

## Конфигурация

Поля `Limits`/env (active app Limits имеют приоритет над global getter):

| Env | Default |
|---|---|
| WEBAPP_READ_REQUESTS / WEBAPP_READ_WINDOW_SECONDS | 120 / 60 |
| WEBAPP_WRITE_REQUESTS / WEBAPP_WRITE_WINDOW_SECONDS | 30 / 60 |
| WEBAPP_EXPORT_REQUESTS / WEBAPP_EXPORT_WINDOW_SECONDS | 5 / 60 |
| MAX_ADD_PER_HOUR | 100 |
| MAX_DOWNLOADS_PER_DAY | 5 |
| WEBAPP_RATE_TIMEOUT_SECONDS | 1 |
| WEBAPP_RATE_UNAVAILABLE_RETRY_SECONDS | 5 |

Нулём/отрицательным значением limiter не отключается. Timeout — положительные
конечные секунды, остальные поля — положительные integers. Read/write/export
windows задаются в секундах, имеют предел2147483s; script counts — до2147483647.
Для add/import windows фиксированы3600/86400s; их counts переиспользуют прежние
поля Limits, но API counters отделены от bot counters.

Это fixed TTL windows от первого admitted request на каждый соответствующий
ключ, не sliding window, не календарные сутки и не интервалы от каждого retry.
Исчерпанный запрос не продлевает TTL и не списывает остальные budgets.

## Redis / lifecycle / ошибки

Root использует уже существующий plain `Redis[str]` (`decode_responses=True`),
кладёт его в typed WEBAPP_REDIS до mount; subapp создаёт один RedisApiRateLimiter
на application. Root владеет close, subapp заимствует client и не закрывает его.
ARQ pool/FSM/lifecycle не меняются. Standalone `create_webapp_app` принимает
явный `redis=`; public factories также принимают typed `rate_limiter=` для DI.
Отсутствие Redis в production dependency не превращается в admitted fallback.

Конечные ключи `webapp:rate:v1:<internal user id>:<read|write|add|import|export>`
не содержат domain/query/initData/notes. Одна EVAL операция обрабатывает максимум
два ключа: сначала валидирует все arguments/types/canonical integer counters/
обязательные TTL и читает budgets, затем либо отказывает без записи, либо
увеличивает все с TTL новых ключей. На rollback Lua при runtime error не
полагаемся. EVAL не требует local SHA cache, работает после SCRIPT FLUSH.
Redis errors/неверное состояние/неверный результат не дают разрешения.

- 429 `{"error":"rate_limited"}`: positive integer Retry-After = ceil(max TTL
  исчерпанных применимых budgets /1000), Cache-Control:no-store.
- 503 `{"error":"rate_limit_unavailable"}`: fail closed, Retry-After по конфигу
  (default5s), no-store; без exception/address/SQL/initData в ответе.
- Missing/down/timeout/script failures не запускают handler. При неоднозначном
  сетевом результате списание могло произойти; не компенсируем и не повторяем
  admission/HTTP mutation автоматически. Cancellation не подавляется.

Другой app/client на том же Redis продолжает те же counters. Потеря данных
Redis может сбросить окна — durable quotas/outbox здесь не обещаются.
Утрата соединения не является разрешением на выполнение бизнес-операции.

Frontend сохраняет machine status/code/Retry-After в ApiError; только точные
429rate_limited/503rate_limit_unavailable показываются через RU/EN presenter.
Отсутствующий/неверный header даёт generic manual retry, без NaN/countdown.
Существующие owned error states сохраняют ввод/File/query/form и pending/
generation/unmount guards; mutations повторяются только явным действием.
Retry-After exposed вместе с Content-Disposition по прежнему CORS origin;
origins/credentials/method policy и HMAC/TTL не расширены.

## Проверки и границы

Обычные synthetic signed public factories/свой Redis7 с малыми budgets:
all routes, positive controls, boundaries/active Limits, multi-budget decline,
TTL/recovery, несколько clients/apps, ограниченные2–3 concurrent attempts,
wrong state/script result/down/timeout и отсутствие business side effects.
Frontend — настоящие Response bytes/headers и RU/EN error/retry/state cases.
Остальные business tests явно inject admitted test dependency с autospec,
production bypass/глобального skip нет. Нагрузочные/production/внешние проверки,
production config/deploy/schema/migrations этой задачей не выполняются.
