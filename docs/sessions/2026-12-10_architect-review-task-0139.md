# Ревью TASK-0139 — SSL issuer и negative Wishlist fixture

Дата:2026-12-10. Роль:архитектор. PR #92 / Issue #91.
Проверен final head `2254756077cc5e7b629a900b8668c4d0da8993ca`,
validated code `e825efa23bd9833f030512eebfe6f695b01adf23`.
[Review с inline evidence](https://github.com/nmetluk/whois-watcher/pull/92#pullrequestreview-6279825642).
PR не принят, merge не выполнялся: один P2 и сопутствующий P3 к tests.

Прочитаны весь product diff, producer/HTTP fixtures, reader и App/fetch tests,
изменения прежних mocked pages и session. Основной путь unknown→reader до
state/page/scroll callbacks, typed union DTO, legacy wish echo exception,
сохранение прежнего state при ошибке и generation guards соответствуют задаче.
Прежние frontend assertions не удалены; partial fixtures заменены полными.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48544175702)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48544175590)
подтверждены checks/логами:1926 backend,266 frontend, PostgreSQL/Redis,
Ruff/Black/mypy/build success. Локально независимо прошли2 canonical HTTP
producer snapshot tests, все266 frontend tests и build. Полный PostgreSQL/
Redis run/реальный Telegram/production архитектором не повторялись.

## P2 — unsupported trim-nonempty policy для SSL issuer

Использован существующий helper tests.unit.test_ssl_client._generate_self_signed
с common_name=" " и issuer_org="Test CA". Это обычная генерация небольшого
локального тестового DER, без сети. Настоящий _parse_x509 возвращает
has_certificate=True, issuer_cn=" ", issuer_o="Test CA". _attr_str не
обрезает содержимое атрибута; SSLCache хранит его буквально.

Настоящий _shape_domain с real ORM WHOIS/domain/SSL values и фиксированным
временем выдаёт полный tracked item с ssl.issuer=" ". Сформирован обычный
page envelope; новый TypeScript reader выполнен в Node после transpile
настоящих portfolio/portfolio-contract через project TypeScript:

| Единственное отличие DTO | Результат readPortfolio |
|---|---|
| ssl.issuer=" " | invalid_response |
| ssl.issuer="Test CA" | принята страница, один item |

Содержимое остальных полей одинаково. Для whitespace issuer HTTP/PG путь
отдельно не запускался; это parser→ORM→producer→reader repro. HTTP fixture/
frontend regression запрошен на исправление. Мониторинг намеренно читает
любые сертификаты (CERT_NONE), включая self-signed/неверный CN. Одна такая
запись не должна ломать весь портфель из-за новой frontend content policy.

Нужно соответствие string wire contract без trim-nonempty issuer, со строгим
отказом missing/null/wrong type и сохранением буквального значения. SSL
parser/cache/backend normalization/API не менять. Требование непустых
name/unicode и прочие guards сохраняются.

## P3 — четыре missing-field tests проверяют другую ошибку

В missing Wishlist field loop portfolioWire() создаёт filter=all, а reader
получает query wish. Контроль с полностью целым valid Wishlist item:
filter=all envelope уже бросает invalid_response; filter=wish принимается.
По source порядок query checks предшествует item map. Поэтому удалённое
поле не является причиной отказа этих cases. Source guards присутствуют;
приём отсутствующих полей в текущем коде не заявляется.

Нужны valid wish envelope/positive control и независимые missing-field
cases для registrableDomain/isSubdomain/isRegistered/lookupError. При
временном снятии конкретного guard соответствующий case должен краснеть
по отсутствию ожидаемого отказа. Мутации не публиковать, unrelated query/
mode mismatch tests оставить отдельно.

Review/task/STATE/ACTIVE фиксируют продолжение того же PR/ветки, CLI
in_review → claimed, обычный merge main, новый session, code CI → submit →
status commit → CI конечного SHA → повторное review. Нового claim/PR и
назначения TASK-0142 нет. F05 остаётся open. App source архитектором не
менялся; locks/override/auth/bulk/VDS/schema/assets и очередь сохранены.
Production deploy/миграций/данных/внешних/нагрузочных проверок не было.
