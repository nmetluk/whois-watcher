# TASK-0139 — runtime contract портфеля

Дата:2026-12-10. Исполнитель:Codex. [Issue #91](https://github.com/nmetluk/whois-watcher/issues/91).
Новая собственная чистая копия от main65eb2cb623ffe191e60ce3c7d8133e3f781ba132;
claim e0ac6f6 опубликован CLI, ветка task/0139-webapp-portfolio-runtime-contract.
Frozen Python3.12 hooks установлены. Предыдущие и чужие checkout сохранены.

## Исходный дефект и результат

Реальный App/fetch regression на claim source с HTTP200{} не нашёл role=alert:
вместо ошибки UI показывал empty portfolio. Тест упал1/1; собственный новый
source был сохранён и восстановлен в finally, чужие файлы не затрагивались.
После исправления тот же test проходит:локализованный error/retry, без empty/
no-matches, raw invalid_response и выдуманного count0.

fetchPortfolio теперь получает unknown из настоящего Response.json и вызывает
strict runtime reader до возврата страницы. Non-JSON200 также становится
invalid_response. Request/normalized query/page и discriminated tracked/Wishlist
items имеют явные types. Legacy detail/statistics WebAppDomain оставлен отдельно;
прочие endpoints не переписывались. Новый schema framework не добавлялся.

Reader требует items/total/limit/offset, safe integers/границы/совпадение page
с запросом, отсутствие duplicate IDs и превышения limit/total длиной items.
Фильтры/sort/q проверяются по поддержанным значениям/нормализованному запросу,
включая Python str.strip whitespace (проверен NEL/control/Unicode case и BOM).
Group не требуется в server echo. Не происходит coercion/default count/item
fallback/отбрасывания отдельных плохих items; одна ошибка отклоняет весь ответ.
Unknown extra fields можно игнорировать без смены wire API.

Tracked echo filter/sort/q обязателен. Только filter=wish без group допускает
отсутствие этих полей; присутствующие legacy поля всё равно проверяются.
Внутренняя metadata querySource=legacy-request отличает metadata из typed
request от полного server echo. Wishlist sort по /portfolio остаётся expiry
по умолчанию, /wishlist producer semantics не менялись.

Item reader проверяет sign/safe ID, обязательные имена/booleans/counts/groups/
flags/notify/cost/dates и nullable cache fields. Вложенные SSL/DNS/email проверяются
по настоящим producers. Tracked DD.MM.YYYY/legacy lastCheck и Wishlist ISO/null
не унифицировались искусственно. Unknown registration null, включая настоящий
DENIC fixture, сохраняется как null; не превращается в false/free. Wishlist
negative ID не попадает в tracked detail/settings/groups. Browser PSL/WHOIS/DNS
validation, health/registration пересчёт и backend wire changes не вводились.

ListScreen использует только validated items/total. Catch скрывает прежние
данные error state без замены на успешную пустую страницу. До первого valid
ответа total=null, поэтому group badge не придумывает0. Page correction,
onLoaded/scroll и state updates происходят после reader и generation checks.
Query/filter/sort/group/page/back/scroll и существующий late/unmount/404 flow
сохраняются; malformed не запускает page correction с выдуманным total0.

## Canonical producer fixtures без drift

`tests/unit/test_portfolio_wire_fixtures.py` строит настоящие SQLAlchemy ORM
values и вызывает реальные standalone/mounted public HTTP factories и
api/service producers; mocked только session/repository boundaries с autospec
и identity middleware. Время/данные synthetic фиксированы. Покрыты tracked
с полными cache/без cache, IDN, group/query/page, legacy Wishlist без echo,
grouped Wishlist с echo, DENIC unknown/lookup error, empty и past-last page.

Общий JSON: `webapp/src/test/portfolio-fixtures.json`. Python2 tests сверяют
его с настоящими HTTP responses; frontend читает эти же bytes через fetch
и reader. Изменение producer без обновления fixture падает в pytest, неверное
ослабление/усложнение reader — в frontend. Регенерация с тестовым окружением
воспроизводится без новой инфраструктуры:

```text
uv run --frozen python -m tests.unit.test_portfolio_wire_fixtures --write
uv run --frozen pytest tests/unit/test_portfolio_wire_fixtures.py -q
npm --prefix webapp test -- src/lib/portfolio-contract.test.ts
```

Скрипт регенерации использует synthetic defaults, не настоящий Telegram/БД.
Существующие PostgreSQL portfolio tests сохранены. Старые simplified mocks
трёх UI suites заменены полными typed producer-derived helpers без ослабления
assertions; App.reads fixture теперь возвращает настоящий page/query envelope.
Протокольные echo keys вынесены в literal registry:icon scanner иначе принимал
quoted filter/sort за имена иконок. Scanner/font/manifest и wire keys не менялись.

## Проверки

- 97 reader/fetch-boundary cases:canonical producer bytes, {},null,array/
  non-JSON, page/query mismatch, missing/wrong fields, unsafe/duplicate IDs,
  discriminator/cache/notify/date errors, no-cache/unknown/empty/past-last,
  strict tracked echo и узкое legacy исключение.
- 16 App/List tests с настоящим fetch и RU/EN/saved language:malformed→error,
  retry с теми же params→valid/empty, pages за200, group/query/filter/sort,
  card/back/scroll, add counters и removal/past-last correction, dashboard
  links, Wishlist navigation, late malformed/success и unmount callbacks.
  Remove проверен через существующий helper/реальный fetch stub и back;
  нового delete/bulk экрана не создавалось.
- Локально full Python3.12 PostgreSQL/Redis suite:1926 passed (105.13s).
  После уточнения parent cache identity fixture повторно2/2 HTTP snapshot
  tests прошли, JSON output не изменился. Frontend266 tests/build зелёные;
  прежние153 tests сохранены.
- Frozen Python3.11:canonical producer/real transport/FSM/ARQ6 passed (9.94s).
  Fresh-process first signed strict-warnings2/2 на3.11 и3.12. Ruff/Black/
  mypy180 source modules/handoff141 задач зелёные.

```text
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
python3 scripts/handoff.py validate
uv run --frozen pytest -q
UV_PROJECT_ENVIRONMENT=/tmp/ww-0139-py311 uv sync --python 3.11 --frozen
UV_PROJECT_ENVIRONMENT=/tmp/ww-0139-py311 uv run --python 3.11 --frozen pytest tests/unit/test_portfolio_wire_fixtures.py tests/unit/test_transport_compatibility.py tests/integration/test_runtime_dependency_compatibility.py -q
uv run --frozen pytest tests/unit/test_webapp_auth.py -k first_signed -q
npm --prefix webapp ci
npm --prefix webapp test
npm --prefix webapp run build
```

Для full/integration tests использованы собственные временные PostgreSQL16/
Redis7 на случайных localhost ports, synthetic CI env. Python3.11.15/3.12.13.
Опубликованный code CI/submit/final SHA evidence фиксируется после публикации PR.

## Границы

Backend wire API/схема/миграции, auth/HMAC/TTL/CORS, bulk actual counts/active
Limits/ID/RequestKey, locks/override/TASK-0143, workflows/VDS/tmpfs/random ports,
icon assets, rate/queue/outbox/import perf/global frontend cleanup не менялись.
Все0104–0110/transport/FSM/ARQ/DENIC/CSV guards сохранены. Lock SHA256:
`ba4ea27172b8e3680327a89c823dcba809ee36a241d2471eedd95642103fb71d`.
Данные только synthetic; production/external/нагрузочные/Telegram mobile
проверки, deploy/PR merge и следующие задачи не выполнялись.
Новых архитектурных вопросов по контракту нет.

## Опубликованный CI и submit

[PR #92](https://github.com/nmetluk/whois-watcher/pull/92), code head
`e825efa23bd9833f030512eebfe6f695b01adf23`.
[Полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48542742637) success:
1926 backend tests (233.75s),266 frontend tests/build, Ruff/Black/mypy и
настоящие PostgreSQL/Redis contracts.
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48542742813) success.
CLI submit проверил опубликованный head, PR/report и все checks, установил
in_review/validated_head_sha code head. Далее отдельный status commit должен
пройти полный CI; exact final SHA/checks передаются в PR/сессию архитектора,
без повторного submit ради SHA коммита статуса.

Hooks файлов коммита зелёные. Fixture чтение/регенерация явно UTF-8 для
кроссплатформенности; HTTP snapshot после уточнения повторно2/2 passed,
изменений wire данных нет. Собственные temporary PostgreSQL/Redis остановлены
после проверок, чужие checkout/сервисы и предыдущие task-ветки сохранены.
PR merge/production deploy не выполнялись.
