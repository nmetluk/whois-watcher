---
id: TASK-0135
title: Runtime dependencies: security refresh и transport review
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134]
branch: task/0135-runtime-dependencies-transport-caps
owner: codex
session: docs/sessions/2026-12-10_task-0135-runtime-dependencies.md
pr: https://github.com/nmetluk/whois-watcher/pull/86
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/85
validated_head_sha: de33e93b557437a96bd611ec913b5f6c22ddcd7f
merge_commit: f6ea519cbd4538fa77df93556ea10bee298a61a8
---

# TASK-0135 — Runtime dependencies: security refresh и transport review

**Severity:** high. **Основание:** [F01 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

Обновить совместимый Python runtime lock после triage текущих advisories;
защитить штатные transport limits, сохранив auth/CORS/TTL. uv.lock фиксирует
уязвимый aiohttp 3.12.15; первичные GHSA-6mq8-rvhq-8wgg и
GHSA-24c4-3p7v-29cm применимы к серверу и BodyPartReader.read_chunk.
Это подтверждённое version/call-path evidence; exploitation не проверялся.

Scope: pyproject/uv.lock, startup aiohttp и bounded upload при необходимости,
соответствующие regression tests. Проверить все runtime advisory packages
из audit отдельно от dev/build graph; не обновлять лишь aiohttp до первого
исторического patched version. Сохранить матрицу advisory/affected/fixed/
reachable/unresolved и объяснить игнорируемые записи. Node tooling graph
также triage, если включается в security refresh; не считать static dist
Vite dev-server. Не выполнять нагрузочные/эксплуатационные демонстрации.

## Проверки и DoD

Обычные auth/root/subapp/upload/parser tests с небольшими synthetic данными;
совместимость aiogram/whoisit/X509/DNS; актуальный pip-audit и npm audit с
разделением runtime/build/dev. Advisory applicability подтверждать первичными
ссылками и кодом. Полный PostgreSQL/Redis CI, тесты/formats/types/build.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Назначение архитектором — 2026-12-10

[Issue #85](https://github.com/nmetluk/whois-watcher/issues/85).

TASK-0134 принят в [PR #84](https://github.com/nmetluk/whois-watcher/pull/84).
Это первая и единственная назначенная задача исправлений. Новый claim из
актуального чистого main, ветка `task/0135-runtime-dependencies-transport-caps`,
один новый PR. Аудиторские сессии и старые task-ветки не продолжать.

### Уточнённый scope

Python runtime security refresh: pyproject.toml/uv.lock и совместимые
минимальные изменения startup/upload/tests только при реальной необходимости.
Обновить прямые и транзитивные runtime зависимости, сначала aiohttp и DNS/X509
пути; менять связанные framework constraints допустимо в пределах сохранения
aiogram 3/async/DI и действующих сервисных контрактов. При необходимости поднять
устаревший upper bound (например cryptography) обосновать совместимость.
Не ограничиваться минимальным историческим patched release: перед выбором
целевой версии сверить текущие первичные advisories/release notes.

Архитектор независимо проверил первичные
[GHSA-6mq8-rvhq-8wgg](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-6mq8-rvhq-8wgg)
(affected <=3.13.2, fixed 3.13.3) и
[GHSA-24c4-3p7v-29cm](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-24c4-3p7v-29cm)
(affected <=3.14.3, fixed 3.14.4). В текущем lock aiohttp 3.12.15;
сервер и BodyPartReader.read_chunk используются. Наличие patched 3.14.4
не означает автоматически отсутствие более новых advisories к моменту работы.
Эти конкретные affected ranges в финальном runtime lock недопустимы.

Проверить весь runtime inventory из аудита, а не только aiohttp. Сохранить
матрицу package/version/advisory/affected/fixed/использование/решение и источники.
Отделить исправленное обновлением, неиспользуемые условия из advisory и
действительно unresolved; число записей audit не равно exploitable incidents.
Не скрывать advisory ignore без объяснения и не обещать нулевой риск.
Неразрешённый reachable high/critical с доступным исправлением — не закрытый
F01; конфликт resolver/отсутствие fix — явный вопрос в Issue/PR с вариантом.
Не откатывать безопасность ради зелёных тестов и не ослаблять проверки.

Node tooling здесь только актуальный inventory/классификация; package-lock,
ESLint/Node/Vite/CI upgrade оставить TASK-0141/отдельному решению. Не смешивать
с TASK-0136…0142, outbox/API rate limits, схемой, миграциями или фичами.
Не менять workflows/VDS routing/tmpfs/random ports/permissions, icon assets,
auth/CORS/initData TTL и release version. Metadata lock должна соответствовать
pyproject; runtime обновление фиксируется явным lock diff, не случайным sync.

### Проверки и обратная передача

- Поддерживаемые Python 3.11 и CI Python 3.12: resolve/install, релевантные
  tests/imports. Не заявлять поддержку 3.14 по случайно выбранной системе.
- Frozen runtime/full inventory + повторный dependency audit; первичные ссылки
  и reachability notes, отдельные runtime/dev/build выводы. Никаких примеров
  эксплуатации, resource-exhaustion tests и внешних/production probes.
- Обычные небольшие auth/root/subapp/upload/parser tests: valid и invalid
  bodies, реальные file/JSON/лимиты/chunked envelope, controlled errors до
  бизнес-записи; новая библиотека не должна менять byte/count/rollback
  контракт и безопасную static/API раздачу. Если startup defaults меняются,
  проверить настоящий root app/subapp и соответствующие клиенты.
- Совместимость aiogram webhook/ARQ DI, proxy/direct WHOIS/PSL offline,
  async DNS, X509 fixtures и SSL invariants, CSV/IDN/parser и database paths.
  Сохранить 0104–0110/auth/ownership/handoff/DENIC/64-byte/Unicode CSV guards.
- Ruff/Black/mypy, unit/integration PostgreSQL/Redis CI, frontend tests/build,
  handoff validate. Добавлять тест только для конкретного изменившегося
  поведения/риска; не дублировать поведение библиотеки массовыми probes.
- Session с baseline/final pins и triage matrix, reproducible frozen commands,
  limitations и результатами. Зелёный CI кода → submit → отдельный status
  commit → все checks конечного SHA → PR архитектору. Самостоятельного merge,
  production/deploy/миграций и следующих задач нет. Только synthetic данные.


## Решение по resolver conflict — 2026-12-10

Вопрос исполнителя: [Issue #85, metadata и варианты](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580073741).
Архитектор проверил первичные PyPI metadata
[aiogram3.22](https://pypi.org/pypi/aiogram/3.22.0/json),
[aiogram3.34](https://pypi.org/pypi/aiogram/3.34.0/json),
[ARQ0.28](https://pypi.org/pypi/arq/0.28.0/json),
[aiohttp3.14.5](https://pypi.org/pypi/aiohttp/3.14.5/json).
Aiogram3.22 требует aiohttp<3.13; новый aiogram допускает aiohttp<3.15,
но его Redis extra требует >=6.2,<8, тогда как ARQ0.28 требует redis<6.
Совместимый опубликованный graph с сохранённым extra сейчас не разрешается.

**Выбран вариант1 — допуск ограниченного transport override к проверке.**
Сохранить aiogram[redis]==3.22.0 и ARQ==0.28.0; Redis5 в допустимом диапазоне
их metadata (baseline5.2.1). Не убирать extra и не override Redis/ARQ/
pydantic constraints. Единственное новое исключение — aiohttp>=3.14.5,<3.15,
с exact version/hash в uv.lock и таким же ограниченным direct requirement.
Использовать явный root `tool.uv.override-dependencies` для aiohttp,
с комментарием/ссылкой на это решение, а не изменять installed metadata,
не применять no-deps install/скрытый patched wheel/неосвещённый fork.
[Семантика uv overrides](https://docs.astral.sh/uv/concepts/resolution/#dependency-overrides)
заменяет опубликованное ограничение, а не доказывает runtime compatibility.

Это временное осознанное исключение из upper bound aiogram, **не upstream
supported graph** и не разрешение считать совместимость уже подтверждённой.
Выбор минимизирует текущую область изменения: не переводим Redis client
на новый major и не меняем ARQ. Остальные runtime updates/triage в исходном
scope продолжаются. Если исправление другого reachable advisory потребует
ещё одного исключения/смены framework graph, вернуть отдельный вопрос:
этот допуск не распространяется автоматически на другие пакеты.

В session/PR добавить отдельную матрицу published requirements vs resolved
pins и точную причину единственного исключения. Если pip check/uv pip check
сообщит ожидаемый конфликт aiogram→aiohttp, сохранить его честно как известное
metadata mismatch; не выдавать check за зелёный, не выключать общие tests и
не игнорировать другие mismatches. Обычный frozen resolver/install/CI проекта
должен работать воспроизводимо с явным override. Все иные constraints
соблюдаются. Запрещённые affected aiohttp ranges не возвращаются.

### Дополнительный compatibility gate перед приёмкой override

На Python3.11 и3.12 проверить настоящий aiogram AiohttpSession и Bot против
небольшого localhost fake Telegram API (без реального token/API): создание/
закрытие session, обычный getMe/sendMessage, маленький multipart sendDocument
через BufferedInputFile, перевод controlled HTTP/timeout ошибок. Использовать
публичный aiogram API, не мокать весь AiohttpSession вместо проверки связки.
Inbound webhook/root/subapp, auth/CORS, малые upload/file/JSON/лимиты и DI
проходят через реальные app factories; transport exception не ломает lifecycle.

Проверить FSM RedisStorage и используемую event isolation/TTL на настоящем
тестовом Redis, state/data round-trip и close; ARQ pool/enqueue/Job vs None/
worker/result/shutdown на том же client graph с DI. Существующие PostgreSQL/
Redis integration tests сохранить; дополнительные тесты защищают именно
проверяемую связку. Не обращаться к production/Telegram и не выполнять
эксплуатационные/нагрузочные сценарии. Общий CI1857+/146+ и прочие проверки
не заменяют этих точных compatibility paths.

Если gate не проходит или обнаруживается несовместимый вызов — не ослаблять
тест/границы ради обхода; зафиксировать контракт/ошибку и вернуться в Issue
до расширения scope. Override не принимается только на основании успешного
uv lock или импортов. Production/deploy не разрешён.

При подготовке PR создать через handoff.py отдельный **open** follow-up на
снятие этого исключения: зависимость TASK-0135, baseline metadata/причина,
условие удаления — совместимый upstream graph + те же regression gates,
повторная оценка при следующем dependency refresh/перед будущим release.
Это разрешённая постановка в docs того же PR, не claim/реализация новой задачи.
До создания сверить номера с GitHub. Все остальные назначения остаются прежними.


## Compatibility adaptation RequestKey — 2026-12-10

По [вопросу исполнителя](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580391450)
разрешена **механическая миграция ровно двух внутренних request context keys**:
пользователь ORM User и WebAppAuthResult. В aiohttp3.14.5 это публичный
[web.RequestKey](https://docs.aiohttp.org/en/stable/web_reference.html#aiohttp.web.RequestKey);
[source Request.__setitem__](https://github.com/aio-libs/aiohttp/blob/v3.14.5/aiohttp/web_request.py)
подтверждает NotAppKeyWarning для первого строкового ключа. Это адаптация
интеграции к выбранному transport, а не изменение auth policy.

В src/bot/webapp/dependencies.py определить общие typed RequestKey[User] и
RequestKey[WebAppAuthResult]; auth/api и все читатели/писатели/tests используют
**те же экземпляры** из одного модуля. Не создавать повторные RequestKey с
тем же именем в отдельных fixtures. Избежать circular import dependencies↔auth
через TYPE_CHECKING/forward annotation; при реальной необходимости допустимо
вынести только dataclass WebAppAuthResult в нейтральный types module,
сохранив прежний import/export для callers. Не подменять типы на Any ради mypy.

Область правок: эти две константы, механические request indexing/get и
соответствующие fixtures/readers/unit/integration compatibility tests/docs.
Это явно допускает необходимые внутренние изменения auth.py/api.py в рамках
TASK-0135. Auth extraction/validate_init_data/HMAC/TTL, user load/create/touch,
saved language, 401/200 outcomes, JSON/API DTO и middleware order не менять.
Ключ **user внутри подписываемого initData/JSON остаётся строковым**: мигрирует
только server request context. HTTP headers/query/payload names не трогать.
Application AppKey для settings/limits/ARQ и сторонние key contracts не менять.

Никакого dual string/typed fallback или двойной записи «для совместимости»,
монкипатча aiohttp/private seen-key state, подавления NotAppKeyWarning,
изменений filterwarnings или порядка тестов для сокрытия первого отказа.
Глобальный grep всех request context readers/writers, включая fixtures обоих
root/subapp paths, обязателен. Исправление fixture, которая инжектирует User,
должно следовать production context contract, а не обходить настоящую auth.

Добавить/расширить обычную regression через настоящие app factories и
подписанный synthetic initData: первый допустимый request успешен и видит
правильные User/auth identity/profile; missing/invalid/expired остаются401.
Standalone и mounted entry paths, saved-language и обычный add сохранить.
Выполнить соответствующий signed-request набор отдельно в **свежем процессе**
при прежнем warnings=error на Python3.11/3.12, затем общий suite/CI. Не
полагаться на то, что предыдущий тест уже зарегистрировал строковый ключ
в upstream once-per-key состоянии. Не обнулять это private состояние.

Остальные ограничения override/triage/compatibility gate/session/submit/CI
сохраняются. Если нужен другой source adaptation или смена поведения — новый
точный вопрос до расширения scope. Production/deploy не разрешён.
