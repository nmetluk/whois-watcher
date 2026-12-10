# TASK-0139 — возврат после review: SSL issuer и Wishlist regression evidence

Дата: 2026-12-10. Исполнитель: Codex. Та же ветка
`task/0139-webapp-portfolio-runtime-contract`, [PR #92](https://github.com/nmetluk/whois-watcher/pull/92).
[Review P2/P3](https://github.com/nmetluk/whois-watcher/pull/92#pullrequestreview-6279825642).
Исходный reviewed head: `2254756077cc5e7b629a900b8668c4d0da8993ca`.
Main `305805951ab499bcae1681b7eeda19a22ff0a7d5` интегрирован обычным merge
`880cf4f`; CLI status перевёл существующую задачу in_review → claimed.
Новых claim/ветки/PR нет; прежние и чужие checkout сохранены.

## P2: совместимость настоящего X.509 issuer

В shared producer fixture добавлен `ssl_whitespace`. Существующий offline
`_generate_self_signed(common_name=" ", issuer_org="Test CA")` создаёт DER,
настоящий `_parse_x509` возвращает has_certificate=True/issuer_cn=" ". Его
поля переносятся в настоящий SSLCache; реальные producer и standalone/mounted
public HTTP factories возвращают полную portfolio page. Session/repository
границы autospec, identity middleware synthetic; backend API/parser/cache
не изменены. Фиксированная дата сертификата делает DTO snapshot воспроизводимым,
случайные ключи/подпись в snapshot не попадают. Сетевого TLS запроса нет.

До исправления reader новый fetch test сначала успешно прочитал ту же страницу
с единственной заменой issuer на Test CA, затем упал invalid_response на issuer=" ".
Canonical fetch case также упал; результат: 2 failed/106 passed. Оба stack traces
указали nonempty→readSsl, а не envelope/query/другие поля.

Reader теперь использует str для issuer: сохраняет содержимое строки буквально.
Nonempty name/unicode и остальные guards сохранены. Отдельные fetch cases
отвергают missing/null/number/boolean/object issuer. После исправления все
108 reader tests проходят, включая реальную parser→ORM→HTTP fixture цепочку.
Backend normalization/SSL CERT_NONE/self-signed semantics не изменены.

## P3: независимые missing-field guards

Четыре отдельные cases используют валидный wish envelope и query.filter=wish.
В каждом сначала positive control с intact item принимается целиком; затем
удаляется только registrableDomain/isSubdomain/isRegistered/lookupError.
Query/mode mismatch checks сохранены отдельно. В исходном reader guards были;
исправлено доказательство их работы, новых source guards не требовалось.

Mutation sensitivity проверена по одному guard за запуск. Для выбранного поля
временно разрешалось только undefined: registrableDomain→example.com,
isSubdomain→false, isRegistered→null, lookupError→false, остальные значения
проверялись исходной функцией. Команда для каждого case:

```text
npm --prefix webapp test -- --run src/lib/portfolio-contract.test.ts -t "rejects missing Wishlist field FIELD"
```

Каждый из четырёх запусков завершился exit1 именно на `expected [Function] to
throw an error`: invalid_response отсутствовал после обхода соответствующего
guard. Positive control при мутации оставался валидным. После каждого запуска
исходный файл восстановлен, дополнительно finally; все четыре мутации убиты,
в опубликованном source их нет. После восстановления весь reader suite зелёный.

## Проверки и границы

- Frontend: 277 tests/18 files, build/tsc/icon check зелёные; прежние266 сохранены.
- Ruff/Black, mypy180 source modules и handoff validate141 задач зелёные.
- Frozen Python3.11: два canonical standalone/mounted producer tests и реальные
  transport/FSM/ARQ regressions — 6 passed. Fresh-process signed strict-warnings
  gates: 2 passed отдельно на3.11 и3.12.
- Полный frozen Python3.12 PostgreSQL/Redis suite: 1926 passed (101.77s).
  Опубликованный code/final CI фиксируется после push и submit.

Регенерация и проверки:

```text
uv run --frozen python -m tests.unit.test_portfolio_wire_fixtures --write
uv run --frozen pytest tests/unit/test_portfolio_wire_fixtures.py -q
npm --prefix webapp test
npm --prefix webapp run build
uv run --frozen ruff check src tests
uv run --frozen black --check src tests
uv run --frozen mypy src
uv run --frozen pytest -q
python3 scripts/handoff.py validate
```

Python3.11.15/3.12.13, собственные временные PostgreSQL16/Redis7 на случайных
localhost ports, только synthetic данные. Production/external/load/Telegram
и реальные TLS проверки не выполнялись. Frozen locks/override/TASK-0143,
auth/HMAC/TTL/CORS/RequestKey/bulk/ID/VDS/workflows/schema/icon assets сохранены.
Не выполнялись merge PR/deploy/следующие задачи. Открытых вопросов нет.

## Опубликованный code CI и повторный submit

Code head `a7f45d46410b7740e049fcaa14b405ee0f3105de`:
[полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48548089750)
success — 1926 backend tests (234.49s), 277 frontend tests/build, lint/types;
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48548089752) success.
CLI submit повторно проверил PR/session/все checks именно этого head,
записал in_review и validated_head_sha. Следующий отдельный status commit
проверяется полным CI; его SHA/checks передаются в PR/сессию архитектора,
без повторного submit ради коммита статуса.

Собственные temporary PostgreSQL/Redis остановлены после проверок. Hooks
коммита исправлений прошли, мутаций в опубликованном source нет.
