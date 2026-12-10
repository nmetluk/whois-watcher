---
id: TASK-0139
title: WebApp: runtime contract портфеля
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134]
branch: task/0139-webapp-portfolio-runtime-contract
owner: codex
session: docs/sessions/2026-12-10_task-0139-ssl-issuer-review-fix.md
pr: https://github.com/nmetluk/whois-watcher/pull/92
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/91
validated_head_sha: a7f45d46410b7740e049fcaa14b405ee0f3105de
merge_commit: 9c797263b3dd3be283e5b975693388fae6c1bd2e
---

# TASK-0139 — WebApp: runtime contract портфеля

**Severity:** medium. **Основание:** [F05 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

fetchPortfolio возвращает loose JSON; ListScreen использует res.items||[]
и res.total??0. App с HTTP 200 {} показывает empty portfolio без role=alert.
Это скрывает backend/proxy contract failure как отсутствие данных.

Ввести runtime portfolio validator и явные типы tracked/Wishlist DTO,
согласованные с настоящими endpoint responses; проверять items/total/limit/
offset/query и обязательные item поля. Malformed response идёт в error/retry,
не в пустую выборку и не в fake zero counts. Сохранить state/scroll/generation
и отрицательные Wishlist IDs, не требовать несуществующих cache fields.

## Проверки и DoD

App с настоящим fetch boundary: {}, null, неверный items/total/page,
невалидный item и валидный empty; RU/EN/saved language, error/retry,
late/unmount guards, back/page/scroll и counters после mutation. Проверить
канонические DTO с обоих реальных server portfolio modes.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Конкретизация архитектором — 2026-12-10

Единственное новое назначение — [Issue #91](https://github.com/nmetluk/whois-watcher/issues/91).
TASK-0136 принят в PR #90, merge `604ce32f3fe3cea81da92781c1c510c7bbe61a23`.
Clean актуальный main/hooks, новый claim --owner codex и отдельная ветка
`task/0139-webapp-portfolio-runtime-contract`, один новый PR. Не продолжать
ветку bulk. Существующий task не пересоздавать; другие задачи не брать.

### Scope и настоящие producers

Исправить F05 в fetchPortfolio → ListScreen/App. Сейчас request возвращает
any, PortfolioResponse имеет optional total и произвольные поля, а
res.items||[]/res.total??0 скрывают malformed200 как пустой портфель.
Нужны явные типы запроса/страницы/дискриминированных tracked/Wishlist items
и runtime reader из unknown на настоящей fetch boundary, до page correction,
изменения domains/total, навигации и onLoaded/scroll callbacks.
Не скрывать malformed посредством casts/defaults/отбрасывания плохих items.
Одно неверное обязательное поле отклоняет весь ответ как invalid_response.
Дополнительные неизвестные поля могут игнорироваться для совместимости.

Перед реализацией прочитать api.portfolio/_wishlist_operation,
services.webapp_portfolio.portfolio_page/_shape_domain, wishlist_dto и
PortfolioQuery. Они, а не упрощённые mocks/design fixtures, задают wire DTO.
Ограничиться portfolio fetch и необходимыми callers/types/fixtures; не
переписывать все endpoints/detail/statistics или весь frontend any/lint.
Общие detail/statistics типы можно сохранить отдельно от строгой страницы.

### Page/query контракт без смены wire API

- items обязателен и является массивом; total/offset — обязательные
  nonnegative safe integers, limit — обязательный safe integer1..200.
  Не приводить строки/bool/null к числам. items.length не превышает limit
  и total, ID в странице не повторяются. Некорректные page values — ошибка.
- limit/offset должны соответствовать отправленному запросу с текущими
  defaults; filter/sort/q там, где их возвращает сервер, — поддержанным
  значениям и нормализованному запросу. Типизированные параметры сохраняют
  текущие filter/sort/query/group/page возможности. Нормализация по
  PortfolioQuery: q.strip, default filter=all/sort=expiry/limit50/offset0.
  Не менять semantics Wishlist sorting, group filter или bot /list.
- Обычный tracked /portfolio и /portfolio?filter=wish с group возвращают
  filter/sort/q: их отсутствие/неверный тип/несовпадение — invalid_response.
  В существующем /portfolio?filter=wish БЕЗ group эти три echo-поля отсутствуют:
  _wishlist_operation/service.list возвращает только items/total/limit/offset.
  Это явно поддержанный legacy вариант только для такого запроса; не
  применять общий missing-fields fallback к tracked. Если echo-поля есть,
  валидировать их. Внутреннюю query metadata для legacy ветки можно взять
  из типизированного запроса, честно отличая её от server echo. Не менять
  wire response и не требовать несуществующего echoed group/query object.
- Валидные empty total0 и empty page при offset>=total допустимы: сохранить
  существующую коррекцию страницы после удаления последней записи. Ошибка
  контракта не должна запускать её с выдуманным total0. Не переопределять
  total по длине items и не требовать, чтобы total равнялся длине страницы.

### Item контракт и допустимое отсутствие cache

Проверить реальные обязательные поля, на которых основаны отображение,
сортировка/счётчики и навигация: safe integer id, непустые name/unicode,
isWishlist/noData boolean, nullable signed integer daysLeft, health0..100,
nonnegative integer subCount, groups как positive safe IDs, flags string[],
registrar string|null и четыре notify bool (expiry/ns/registrar/status).
Стоимость/даты/вложенные DTO — по фактическим producers, не подставлять
ложные zero/false/empty вместо отсутствующих обязательных полей. Допустимые
nullable значения сохранять буквально. JS unsafe numeric IDs отвергать,
не округлять/коэрсить в чужой ID; переработка server bigint wire type сюда
не входит. Не запускать PSL/WHOIS/DNS validation в браузере.

Tracked item имеет positive id и isWishlist=false, registrarHost и
существующие ssl/dns/email fields. Отсутствие cache представлено null;
не требовать SSL/DNS/email записи или WHOIS expiry для валидного noData.
Если вложенный объект присутствует, проверить его обязательные используемые
поля/типы/массивы по _shape_domain, без пересчёта health/WHOIS semantics.

Wishlist item имеет negative safe id, isWishlist=true, registrableDomain,
isSubdomain, isRegistered nullable boolean и lookupError boolean из
wishlist_dto. Сохранить unknown null (DENIC/ambiguous cache); не превращать
его в false/free. В Wishlist нет registrarHost, cache fields могут быть
null, groups пустой массив. Не навязывать этому DTO дополнительные поля
tracked. В tracked mode нельзя принять Wishlist item и наоборот.

Даты tracked сейчас display DD.MM.YYYY (lastCheck также legacy строка),
Wishlist — ISO timestamp/null. Сверить настоящие значения, не требовать
единого ISO-only формата и не расширять задачу миграцией date wire contract.
Wishlist отрицательные ID по-прежнему не открывают tracked detail/settings/
groups; независимость membership от note сохраняется.

### Error/retry/state и проверки

Malformed object/null/array/non-JSON200, wrong page/query/item/nested types
попадают в существующий локализованный portfolio error с role=alert/retry,
без empty/no-matches, fake count0 и автоматического reset query/page/group.
Предыдущие данные/total не заменять на успешную пустую страницу; можно скрыть
их существующим error state. Retry с теми же параметрами восстанавливает
валидный результат. Не показывать raw invalid_response вместо RU/EN текста.
Сохранить saved User.language, request generation/unmount guards, back/scroll,
переходы dashboard/group/Wishlist и обновление после мутаций. Старый/поздний
malformed ответ не должен перезаписать более новый успешный результат.

- Reader/fetch-boundary tests с настоящими Response bytes/JSON, не только
  mock fetchPortfolio: {}, null, non-object/non-JSON, missing/wrong items,
  total/limit/offset и query echo, invalid/unsafe/duplicate IDs и неверный
  discriminator, неправильные обязательные/null/nested fields.
- Валидные tracked с/без cache, IDN, Wishlist с unknown registration,
  empty total0, normal/past-last page, group и legacy wish metadata branch.
  Отдельно wrong/missing tracked echo не должен пройти по legacy исключению.
- Реальные синтетические producer fixtures из _shape_domain/wishlist_dto
  и обоих portfolio HTTP paths должны проходить frontend reader. Добавить
  простую воспроизводимую сверку fixture с настоящим backend producer/HTTP
  response, чтобы ручной упрощённый JSON не скрыл drift. Достаточен bounded
  pytest/HTTP + общий JSON fixture/frontend test; новую инфраструктуру не
  вводить. Существующие PostgreSQL portfolio tests сохранить.
- App-level RU/EN с реальными locales/fetch boundary: malformed200 видимая
  ошибка без empty/count0, retry→valid, valid empty, query/filter/sort/group/
  page/back/scroll и counters после add/remove; late malformed/success/
  unmount, корректировка устаревшей страницы только после valid response.
- Сохранить0104–0110/bulk actual-count/active-cap/auth/ID/RequestKey/transport/
  FSM/ARQ/DENIC/CSV guards. Python/Node locks/override/TASK-0143, workflows/
  VDS/tmpfs/random ports/schema/icon assets/HMAC/TTL/CORS не менять.
  Rate limiting0142, DB↔queue0138, import perf0140, lint0141 и dev0144 отдельно.
- Только обычные synthetic локальные tests. Production данные/внешние/
  нагрузочные сценарии/schema/migrations/deploy не поручены. Ruff/Black/mypy,
  frontend tests/build, полный PostgreSQL/Redis CI, handoff validation.
  Новый session с исходным malformed200 repro/исправлением/границами; code
  CI → submit → отдельный status commit → CI конечного SHA → review.
  Самостоятельного merge/deploy и следующих задач нет.


## Возврат после архитектурного ревью — 2026-12-10

Существующий [PR #92](https://github.com/nmetluk/whois-watcher/pull/92),
head `2254756077cc5e7b629a900b8668c4d0da8993ca`, пока не принят:
[P2 и P3](https://github.com/nmetluk/whois-watcher/pull/92#pullrequestreview-6279825642).
[Отчёт архитектора](../../docs/sessions/2026-12-10_architect-review-task-0139.md).

### P2 — valid SSL issuer отклоняется вместе со всем портфелем

readSsl требует nonempty(o.issuer), проверяющий trim. Но настоящий
ssl.client._attr_str сохраняет строковые X.509 атрибуты буквально,
_shape_domain выбирает issuer_cn or issuer_o or "Unknown". Обычный
синтетический DER из existing _generate_self_signed(common_name=" ",
issuer_org="Test CA") проходит _parse_x509, has_certificate=True,
issuer_cn=" ". Реальный SSLCache→_shape_domain выдаёт ssl.issuer=" ".
На полном DTO reader даёт invalid_response; замена только issuer на
Test CA принимает ту же страницу. Мониторинг намеренно читает любые
сертификаты, включая self-signed/неверный CN (CERT_NONE, ADR030).

- Привести reader к настоящему string wire contract: сохранить строковое
  содержимое issuer буквально, не вводить trim-nonempty content policy
  для X.509 атрибута. Missing/null/wrong type по-прежнему отвергать.
  Требование nonempty name/unicode и остальные field guards сохранить.
- Не менять SSL parser/cache/business normalization или backend wire API
  ради frontend reader. Это точечная совместимость nested DTO.
- Добавить обычный real parser→ORM/producer→общий HTTP fixture→frontend
  fetch-reader regression с whitespace issuer и позитивным контролем.
  До исправления valid producer DTO должен падать именно из-за issuer;
  после исправления приниматься целиком. Сохранить проверки missing/null/
  wrong-type issuer, cache null/date/grade/query/state guards. Проверки
  offline/synthetic, без реального TLS подключения/production/нагрузки.

### P3 — unrelated query mismatch маскирует четыре negative cases

В test requires Wishlist-specific fields/sign and rejects mode mixing
цикл удаляет registrableDomain/isSubdomain/isRegistered/lookupError, но
portfolioWire() задаёт filter=all при query.filter=wish. Reader падает на
query echo до item fields. Даже intact valid item с тем же envelope уже
вызывает invalid_response. Это пробел regression evidence; source guards
этих четырёх полей сейчас присутствуют.

- Сначала создать валидный wish envelope, например
  portfolioWire([validWish],1,{filter:'wish'}), и проверить, что он принимается.
  Затем независимо удалять каждое обязательное поле при неизменных valid
  page/query/mode. Query/mode mismatch tests оставить отдельно.
- Проверить чувствительность negatives: временное снятие соответствующего
  item guard должно делать соответствующий case красным по отсутствию
  ожидаемой ошибки. Не маскировать guard другим malformed полем; мутации
  восстановить и не публиковать. Остальные строгие reader guards не ослаблять.

Продолжать ту же ветку/PR/claim: обычный merge свежего main, CLI status
in_review → claimed, исправления и новый session. Полный зелёный code CI →
submit → отдельный status commit → CI его SHA → повторное review. Нового
claim/PR не создавать. Остальной scope/locks/override/auth/bulk/VDS/schema/
assets сохраняются. TASK-0142/следующие задачи, merge и deploy не назначены.
