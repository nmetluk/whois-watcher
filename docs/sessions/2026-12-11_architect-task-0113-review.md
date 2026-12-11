# TASK-0113 — первый implementation review, доработка в PR112

Дата:2026-12-11 (Europe/Moscow). Роль:архитектор. Issue111 / PR112.
Reviewed head `9179aba60d898111dbfa424b38d0c1bdb8bc240c`, validated code
`abb45493a3f5700072eafa43061ba0575a49c6ea`.
[Review/inline findings](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291360426).
PR возвращён root в draft, не merged/done. Task остаётся той же0113;
исполнитель переводит in_review→claimed CLI и исправляет в той же branch/PR.

## Проверенное и ограничения

Прочитаны design/gate/implementation session,5cols migration/model constraints,
workers/repos/first-failure/typed partial provenance/receipt, conservative mapper,
query/top5/own-intent/DTO/UI/bot/formatter consumers и новые PG/tests evidence.
[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48687226942)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48687227088)
подтверждены API/логами: все3checks SUCCESS,2218backend (437.94s)/406frontend/
PG/Redis/migrations/Ruff/Black/mypy/lint0/types/build/icons,
actualNode22.23.5/npm10.9.9. Это не отсутствие пропущенных regressions.

Независимо reviewer frozen3.12:99targeted freshness/webapp/wire/followup tests
passed (13.44s), Node26 lint0/406frontend tests/build/icon прошли, validate146/
diff чистые. Full local PG/Redis reviewer не повторял. Temporary expected
checks использовали synthetic ORM/autospec/public HTTP producer/real locales/
реальный handler и frontend fetch reader, без сетевых application probes.
Временные файлы удалены finally; product diff отсутствует. Production/mobile
Telegram/нагрузочных/exploit проверок не было.

## R113-01 — P2, часы устройства отклоняют валидный HTTP payload

Source: webapp/src/lib/freshness.ts:15–16. Reference используется Date.now()
браузера, а даты и state принадлежат server mapper. Реальный public HTTP producer
из tests/unit/test_portfolio_wire_fixtures.http_samples дал available WHOIS
при реальном ORM cache: last_result_code=ok,fail_count=0,last_error=None,
fetched_at=last_successful_fetch_at=producer.NOW. Остальные envelope/targets/
DTO/cases unchanged, response получен настоящим aiohttp API handler.

Этот же immutable tracked response прошёл настоящий fetchPortfolio при
Date.now=lastAttempt+60s. Только изменение phone clock на lastAttempt-60s дало
Error invalid_response в observation:15; expected promise resolve regression
упала именно на этом. Нет missing-field/query/target mismatch, positive control
проходит. Ошибка затрагивает portfolio/detail/top5 consumers, не только подпись.

Разрешён narrow contract amendment: required FreshnessV1.asOf = aware ISO UTC
server evaluation instant, тот же now, который использован mapper. Не новая
DB column/observation timestamp. Reader проверяет temporal coherence с asOf,
не Date.now; asOf сам не сравнивается с часами клиента. Сохранить строгие
finite/ISO/null/relative/state guards и server future→unknown; malformed available
attempt after asOf всё ещё rejected, unknown сохраняет contradictory dates.
Обновить unreleased version1 design/ADR/producers/shared fixtures/readers и
actual fetch/App tests ±phone clock/большой skew. Absent whole block legacy
fallback не ломать. Просто удалить future guard без reference не исправление.

## R113-02 — P2, новая freshness превышает sendMessage budget

Source: src/bot/handlers/whois.py:230–255. Новый блок appended ко всему body,
один message.answer без budgeting/splitting. Официальный
[sendMessage contract](https://core.telegram.org/bots/api#sendmessage) ограничивает
text4096chars после entities parsing; raw HTML length не этот критерий.

Bounded synthetic fixture, real formatters/t() и actual _send_whois_card с
spec/autospec service/repositories/Message, без Telegram network:

- domain example.com; UTC NOW2026-12-11T12:00Z, success/attempt10:00Z,
  next2026-12-12T12:00Z, user Europe/Berlin; flags tracking true/unmuted.
- 13 WHOIS NS: ns{i}.primary.regional.infrastructure.example.net, i0…12;
 13DNS NS: ns{i}.secondary.regional.infrastructure.example.net, mismatch.
  **Cache.name_servers совпадают с WhoisData.name_servers**, иначе этот path
  не выполняет registry-NS line и не проверяет нужный размер.
- 6 valid EPP:client/server TransferProhibited,UpdateProhibited,DeleteProhibited.
 Registrar='Synthetic Registrar '+('International '*9), registrant org=
 'Synthetic Domain Holding '+('Regional '*12)+'Company Ltd.', countryUS;
 SSL issuer='Synthetic Certificate Authority '+('International '*8), cert60days.
- DNS A192.0.2.1/2, AAAA2001:db8::1/2;3MX mx{i}.mail.delivery.infrastructure.example.net,
 priority10+i; SPF fail/DMARC reject. Все строки в schema bounds; no large load.
- Four rows codeok/no failure/coherent success+attempt, real localized formatter.

Parsed text count через stdlib HTMLParser(convert_charrefs=True): старые
payload blocks без freshness3105; после addition actual handler отправил один
body4105parsed/4295raw. Expected every message<=4096 regression упала на[4105].
Control12NS:3952parsed/4129raw, должен оставаться доступен (не reject raw length).
При контрольной настройке sender fixture сначала не содержала cached NS:
меньший размер не считался evidence; повтор с согласованным cache доказал
нужный exact sender assertion, не постороннюю ошибку.

Narrow bounded composition/compact or safe semantic/HTML split разрешён.
Сохранить полезный payload/freshness/escaping/кнопки и существующий full-details
access, без raw slicing/молчаливой потери/false success. Tests real sender RUEN/
IDN, valid HTML/every outbound bound/boundaries/controlled send failure.
Не новая Telegram API/queue/delivery architecture или guarantee.

## R113-03 — P3, bot/API расходятся при global DNS off

Source: src/services/freshness_format.py:45–55 и bot caller. Formatter учитывает
subscription.track_dns/is_muted, но не Settings.dns_enabled. При actual Settings
false и own tracking true/unmuted WebApp mapper schedule=disabled; bot real t()
для тех же cache rows выводит scheduled. Два RUEN expected tests упали именно
на отсутствие disabled label, positive WebApp schedule assertion passed.

Передать фактический settings context/typed flag, не менять policy/checks/jobs.
Проверить реальный bot entry path, global off/on + tracking/mute/WHOIS unaffected,
не только mock helper call. Это остаётся scope freshness parity.

## Продолжение

Все3fixes — та же0113/branch/PR112, ordinary main merge/CLI status+board, новый
review-fix session с сохранением старых reports. Schema **ровно5approved columns**,
asOf только DTO. Accepted design048 остаётся с этим review addendum; прочие
scheduler/notice/ADR047/auth/rate/queries/privacy/locks/workflows guards сохраняются.
Meaningful red→green positive-controlled regressions, full code CI→ready/submit→
status commit→final-SHA CI→повторное review, не self-merge/done/deploy/next task.
Conditional143/147/общий0129/план19сохранены. Production/миграции не выполнялись.
