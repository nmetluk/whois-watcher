---
id: TASK-0142
title: WebApp API: серверные rate limits по ADR 043
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134, TASK-0139]
branch: task/0142-webapp-api-rate-limits
owner: codex
session: docs/sessions/2026-12-10_task-0142-webapp-api-rate-limits.md
pr: https://github.com/nmetluk/whois-watcher/pull/94
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/93
validated_head_sha: 84b8be232af836f8ef435cc53368490b65fe84b3
merge_commit: b73450457fabb8fa5f86d6c4b2a29c4692f24c4c
---

# TASK-0142 — WebApp API: серверные rate limits по ADR 043

**Severity:** medium. **Основание:** [F08 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

ADR 043 и TASK-0066 требуют API rate-limit с Limits. В create_webapp_app
только auth/CORS; bot throttling middleware к HTTP API не применяется.
max_domains_per_user — общая квота, не rate budget; upload byte cap — также
отдельное ограничение. Отсутствие API throttle подтверждено кодом, нагрузка
и production perimeter не проверялись.

Согласовать с архитектором read/write/import budgets и единицы batch budget;
затем реализовать server-side per-user API throttling через shared Redis с
Limits, контролируемым 429/Retry-After и понятным UI retry. Не доверять
клиентскому pending, не подменять rate-limit CORS/HMAC/квотой. Сохранить
легитимный import и согласованное поведение при отказе Redis.

## Проверки и DoD

Обычные deterministic unit/HTTP tests с малыми budgets/контролируемым
временем: 429 без DB/queue side effect, разные users, shared workers,
read/write/import accounting и Redis failure policy; UI error/retry RU/EN.
Никаких сценариев истощения ресурсов или внешних probes.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Архитектурное решение по budgets/policy — 2026-12-10

Согласованы следующие начальные HTTP API defaults, все через Limits/env:

| Класс | Budget | Единица |
|---|---|---|
| Authenticated WebApp GET | 120 за 60 секунд | запрос |
| WebApp business mutations | 30 за 60 секунд | запрос |
| POST /add и POST /wishlist, общий узкий budget | max_add_per_hour (сейчас 100/час) | попытка запроса |
| POST /import | max_downloads_per_day (сейчас 5/сутки) | файл/запрос, не число строк |
| GET /export, дополнительный budget | 5 за 60 секунд | запрос экспорта |

Batch import не расходует 100 единиц /add на каждую строку: отдельные
file/count/body/portfolio caps сохраняются. Bulk расходует общий write budget,
размер списка ограничивает TASK-0136; mutations групп/настроек/delete тоже
расходуют write budget. Все одновременно применимые budgets проверяются
атомарно; отказ по одному не должен частично списывать остальные. Валидный
authenticated запрос учитывается как попытка, в том числе повтор/invalid
business payload; отказ limiter до чтения большого body/дорогого query и
business write/enqueue. Authentication/user lookup остаётся до user limiter.

Shared Redis, атомарные операции/TTL для нескольких процессов; нельзя заменять
per-user лимит памятью одного процесса, клиентскими headers или CORS.
Ключи API отделены от bot general limiter; пользователь определяется только
проверенной auth identity. Ограничения bot commands здесь не переделываются.
Методы OPTIONS preflight, static/health и Telegram webhook — вне этого
WebApp user middleware. Неверный auth — обычный 401, без запуска business logic.

Превышение — 429, стабильный rate_limited, Retry-After (секунды до допуска
по всем применимым budget), RU/EN понятный retry с сохранением ввода/файла.
Redis limiter unavailable — **503 rate_limit_unavailable, fail closed** для
API business reads/writes; не выдавать 429 и не отключать лимит молча.
Небольшой Retry-After configurable (default5s), raw Redis error не раскрывать.
Health/static/webhook не получают этот отказ. Это требование limiter к допуску
запроса, отдельное от восстановления committed intent publisher в TASK-0138.

Проверки с очень малыми test budgets/контролируемым временем, Redis/restart/
несколько app instances, независимые users/classes, TTL/Retry-After и atomic
multi-budget accounting, отсутствие business side effects при 429/503.
Не нужны нагрузочные сценарии или внешние probes. Перед реализацией уточнить
полный список методов/routes по актуальному main; новые поля Limits/тексты
задокументировать, ADR 043 дополнить этим решением в task PR.
Актуальное назначение — ниже. Production deploy/изменения production
config не назначены.


## Назначение и конкретизация — 2026-12-10

Единственное назначение — [Issue #93](https://github.com/nmetluk/whois-watcher/issues/93).
TASK-0139 принят в PR #92, merge `9c797263b3dd3be283e5b975693388fae6c1bd2e`.
Clean актуальный main/hooks/new claim --owner codex, отдельная ветка
`task/0142-webapp-api-rate-limits`, один новый PR. Предыдущую ветку портфеля/
чужие checkout сохранить, другие задачи не брать. Предыдущее решение по
budgets/fail-closed утверждено; повторное согласование этих defaults не нужно.

### Точный scope и классификация

Изучить все routes актуального api.py, CORS/auth/RequestKey, root lifecycle/
Redis DI, requestResponse и error paths экранов. Middleware admission после
успешной auth/user load, до handler/body parsing/business session/queue.
Auth lookup/touch/create существующим middleware допускается; HMAC/TTL/
user identity/unauthorized outcomes/order не менять. Нельзя считать body
user_id, forwarded IP или headers доверенной identity для limiter.

| Запрос в WebApp subapp | Применимые budgets |
|---|---|
| Любой GET/HEAD | read120/60s |
| POST/PATCH/PUT/DELETE | write30/60s |
| POST /add, POST /wishlist | write + общий add100/3600s (max_add_per_hour) |
| POST /import | write + import5/86400s (max_downloads_per_day), один запрос/файл |
| GET/HEAD /export | read + export5/60s |
| OPTIONS, root health/static/webhook | вне WebApp user limiter |

Остальные текущие mutations: POST/PATCH settings; PATCH domain settings;
POST domain toggle; POST/PATCH/DELETE groups; POST domain groups/DELETE
membership; DELETE domain/Wishlist; POST bulk и POST alerts/read (его501
read_state_unavailable сохраняется после admission). Все текущие GETs,
включая profile/settings/groups/detail/statistics/dashboard/calendar/alerts/
portfolio/Wishlist, относятся к read. HEAD использует те же budgets, что
GET, включая дополнительный export cap. Сохранить стандартную HEAD semantics.

Generic классы применяются и к authenticated attempts с последующим404/405/
invalid ID/payload/DB/queue failure, если запрос дошёл до middleware. Узкие
budgets определять по методу и реально matched route/handler, одинаково
standalone/mounted, без substring/raw-path/query matching и per-URL ключей.
Другие незарегистрированные методы сохраняют router error; новых business
verbs без классификации не вводить. OPTIONS исключён только из user limiter,
не изменять существующие auth/CORS/routing outcomes. Preflight не требует
Redis и не расходует budgets. Ни nginx perimeter, ни bot command throttling
в эту задачу не входят. Не вводить exemptions для обычных API handlers.

### Redis, окна и атомарный admission

Per-user namespace API отделён от bot counters/FSM/ARQ; конечный набор
ключей по классам, без domain/query/initData/пользовательских notes в ключах.
Общий бюджет add — только между указанными API routes, bot counters не
объединяются/не переделываются. Read/write/export counts и окна, limiter
operation timeout (default1s) и unavailable retry delay — через positive Limits/env;
add/import counts переиспользуют существующие Limits. Активный WEBAPP_LIMITS
приложения имеет приоритет над global getter, включая public limits= tests.

Выбраны fixed TTL windows от первого admitted request по соответствующему
ключу (не скользящее окно и не календарные сутки). TTL новых окон:60s для
read/write/export,3600s add,86400s import. Denied requests не продлевают TTL.
Честно описать эти semantics в ADR043/.env.example/docs; нулём/отрицательным
env нельзя незаметно отключить limiter. Значения/ответы script валидировать.

Одна bounded атомарная Redis операция проверяет все применимые budgets:
если любой исчерпан, не увеличивает ни один; иначе увеличивает все и
устанавливает TTL новых ключей. Не per-key последовательность INCR/EXPIRE/
check с частичным списанием, не память процесса. Например Lua с полным
чтением/проверкой arguments/counters/TTL ДО первой записи: не полагаться
на rollback Lua при runtime error. Неверное Redis state/нет обязательного
TTL/неверный script result — controlled unavailable, не unlimited admission.
Если используется EVALSHA/cache, проверить cold cache/SCRIPT FLUSH recovery
на собственном тестовом Redis. Script workload bounded числом классов,
не длиной import/bulk/портфеля.

429: {error:'rate_limited'}, Retry-After — positive integer seconds,
ceil(max remaining TTL исчерпанных применимых budgets /1000). Остальные
budgets/TTL не списываются/не сбрасываются. Admitted attempt учитывается,
даже если handler потом вернул400/404/409/413/501/503; refund/automatic HTTP
replay не вводить. При network timeout результат Redis может быть неизвестен:
бизнес handler не запускать, компенсирующее списание/повтор mutations не делать.

Missing Redis DI, Redis/timeout/script unavailability →503
{error:'rate_limit_unavailable'}, configurable Retry-After default5s.
Не выдавать429/ok и не отключать gate молча; CancelledError не подавлять.
Оба rate error responses — no-store, без raw exception/Redis address/SQL/
initData/budget internals. Не делать DB audit на каждый отказ: после auth
никаких business SQL/queue side effects при429/503. Health/static/webhook
и прежний401 от auth остаются независимыми от limiter outage.

Typed dependency в dependencies.py/DI. Production root уже получает plain
Redis[str] с decode_responses=True в create_app; можно положить существующий
заимствованный client в typed AppKey до mount, не создавать второй pool на
request/не менять ARQ lifecycle. Standalone public factory должна допускать
явный test/application DI; отсутствие client проверяется fail-closed.
Источник клиента/владелец close однозначны, subapp не закрывает borrowed
client. Recreated app/client с тем же Redis продолжает те же counters.
Redis data loss не объявлять сохранением квот, проверять recovery без
фиктивной durable guarantee/outbox. Schema/миграции не нужны.

### Frontend и существующие ошибки

Через requestResponse/общий typed error сохранить status/code и Retry-After.
Машинные code/auth/queue/limit/import error contracts остальных callers не
ломать. Представление rate_limited и rate_limit_unavailable — через RU/EN
текущей/saved locale с wait seconds (если header валиден) и manual retry.
Absent/malformed Retry-After не порождает NaN/отрицательное время/выдуманный
success: понятный generic retry. Не путать любой503 с limiter outage.

Проверить все API consumers, которые сейчас заменяют exception boolean/
generic error: одного локализованного Error.message в fetch недостаточно,
если screen его отбрасывает. Небольшой общий presenter/helper можно
переиспользовать в существующих error states. Без глобального banner/toast,
обходящего generation/unmount guards, и без нового дизайна/экрана.

На reads/mutations сохраняются query/filter/sort/group/page/scroll,
пользовательский ввод/File, form settings/groups/Wishlist state и pending
release. Никакого ложного сохранения/added/deleted/download success. Retry
не повторяет mutation автоматически; только явное действие пользователя
с прежним вводом. Сохранить late/unmount/error guards и portfolio strict
reader, включая whitespace SSL issuer/DENIC unknown/legacy Wishlist echo.

CORS остаётся на прежнем allowed origin. Допустимо только добавить
Retry-After к expose headers рядом с Content-Disposition, в том числе на
rate errors; не расширять origins/credentials/allow-methods и HMAC/TTL.
Обновить ADR043 и документацию новых Limits/error/Redis dependency/policy
в task PR, без неподтверждённых production claims.

### Проверки и сдача

- Unit/service/HTTP: классификация каждого route/method family, оба entry
  forms, HEAD/export и OPTIONS/health/webhook exemptions; active vs global
  Limits/DI, invalid config, user isolation, boundaries N/N+1, raw malformed
  payload считается attempt только после auth/admission, до body parsing.
- Authenticated/signed HTTP на standalone и настоящем webhook root:429/503
  без business session/query/write/enqueue/audit (auth lookup допустим),
  invalid/missing/expired auth401 без limiter/business calls. Не подменять
  собственный guard несвязанным отказом; positive controls и точные причины.
- Настоящий свой Redis7: два app/client instances/повторное создание app
  разделяют counters; bounded конкурентные2–3 admission при test cap1;
  multi-budget decline не списывает другой, TTL не продлевается, positive
  ceil/max Retry-After и восстановление окна. Управляемое время/PEXPIRE на
  своих keys/малые test windows, без длительных sleeps/нагрузочных сценариев.
- Redis missing/down/controlled timeout/bad state/script/cache cold path и
  recovery; no raw leakage/side effects/automatic bypass. Typed mocks только
  spec/autospec. Остальные unit fixtures могут явно inject admitted test
  dependency, но не глобальный production bypass/blanket skip middleware;
  реальные Redis/signed gates защищают production wiring и оба factories.
- Fetch-boundary реальные Response bytes/headers:429/503/error codes/
  Retry-After, malformed header/body,401/queue/import/validation errors
  сохраняют прежнюю semantics. RU/EN screen/App tests по read и mutation
  families, включая add/Wishlist/import File/export, input/state/retry,
  stale response/unmount и отсутствие false success/automatic resubmit.
- Сохранить все0104–0110/auth/ID/RequestKey/bulk actual counts/active Limits/
  portfolio/DENIC/CSV/transport/FSM/ARQ guards. Frozen Python/Node locks/
  override/TASK-0143, workflows/VDS/tmpfs/random ports/schema/icon assets
  не менять. Только необходимые middleware/DI/error UI/docs/fixtures.
- Если меняются переиспользуемые signatures, найти все callers и проверить
  каждый factory/entry/callback путь с autospec. Fresh-process signed strict
  warnings gates на3.11/3.12 сохранить с явным limiter test DI, без warning
  suppression/подмены private state. Ruff/Black/mypy, frontend tests/build,
  полный PostgreSQL/Redis CI, handoff validate/hooks.
- Новый session с отсутствовавшим limiter baseline/реализацией/проверками/
  честными limitations. Code CI → submit → отдельный status commit → CI
  конечного SHA → review. Production/external/load/Telegram-network tests,
  schema/migrations/deploy/self-merge и следующие задачи не назначены.
  DB↔queue/outbox0138, import perf0140, lint0141 и dev0144 отдельно.
