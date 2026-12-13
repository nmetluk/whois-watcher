# AUDIT-2026-12-13 — WebApp, выпуск и восстановление

**Назначение:**TASK-0129 / [Issue119](https://github.com/nmetluk/whois-watcher/issues/119).
**Аудитор:**Codex, сессия независима от реализаций0114/0127/0128.
**Проверенный origin/main:**`865df343553dc145fdf1f490ead4719ca2d85486`, собственный fetch.
Чистый clone `/tmp/ww-task-0129-auditor`, claim `d2bfe02`, ветка
`task/0129-audit-service-core`. Прежние и чужие рабочие копии сохранены.
Вердикт относится к этому исходному коду, а не к фактическому production.

## Решение: FIX-THEN-GO перед выпуском

Два medium/P2 замечания требуют отдельных исправлений до выпуска: drift
source admission относительно новых обязательных CI gates и противоречивые
операционные инструкции. Дополнительно два low/P3: установленный, по reviewed
paths неиспользуемый orjson с актуальными security disclosures и tracked-query
карточки, который растёт со всем CT-кэшем вместо100отображаемых имён. Нет подтверждённых
cross-user writes, повреждения backup или активной orjson exploitability в
приложении; это не утверждение об отсутствии всех возможных дефектов.

Большая часть проверенного core работает: реальные API/PG/Redis/браузерные
сценарии, scoped ownership, bounded reads, durable intent/freshness и обычные
контрактные тесты проходят. Это основание продолжать проверку выпуска после
fixes, но не закрывать этап зелёным audit verdict сейчас. Архитектор назначает
исправления отдельно; этот PR не меняет product/schema/workflows/locks и не
создаёт новые tasks/Issue.

Реальные телефоны, production adoption/deploy, actual endpoint/server SSH
admission и включение default-off restore остаются отдельными разрешениями.
Свежий ручной verified pg_dump перед любым будущим production изменением
обязателен. TASK-0065/0143/0147 и остальной принятый план не считаются выполненными.

## Findings: приоритет, свидетельство и направление

### A129-01 — source admission не учитывает новые обязательные проверки (medium/P2)

**Путь:**[gates.py](https://github.com/nmetluk/whois-watcher/blob/865df343553dc145fdf1f490ead4719ca2d85486/scripts/release_lib/gates.py),
`CORE_CHECKS`/`SourceGate.shipping`; callers — Engine.begin/resume/rollback и
drill_authorization. Массив содержит backend/WebApp build/handoff/Release contract.
Новые `Restore drill contract` и `WebApp browser scenarios` из текущего ci.yml
не рассматриваются. Design §2.1 требует all required checks success for S;
handoff submit проверяет остальные checks, но shipping — другой lifecycle gate.

**Функциональная проверка:**изолированный SourceGate, валидный synthetic SHA,
autospec api, merged-main metadata, четыре старых checks success и оба новых
checks failure на том же SHA. `shipping()` возвращает успешно. Expected-behavior
test с pytest.raises(ReleaseError, match='source_checks') падает именно
`DID NOT RAISE`. Ни сеть, ни target, ни release apply/restore в тесте не запускаются.
Existing test_shipping_uses_latest_each_required_check строит позитивный набор
из того же CORE_CHECKS и потому не проверяет полноту политики относительно YAML.

**Подтверждённое влияние:**этот gate не отклоняет source только из-за провала
новых проверок; artifact rehearsal и manual backup при этом остаются отдельными
обязательными проверками. Не показан небезопасный live deployment и не доказано,
что конкретный failed E2E/restore означает негодность всех artifact bytes.
Проблема — неполная автоматическая проверка заявленного precondition выпуска.

**Направление:**согласовать явный полный набор shipping checks с текущим CI,
включить Restore/browser или явно изменить нормативный policy с обоснованием.
Проверять latest/exact-source/app identity, pagination и missing/pending/failed/
cancelled cases. Добавить независимый контроль полноты, который не генерирует
ожидание из той же константы. Не ослаблять artifact rehearsal/source distinction
и не создавать circular self-approval для CI synthetic path.

### A129-02 — устаревшие deploy/rollback рецепты противоречат ADR049 (medium/P2)

**Путь:**[deployment.md:689](https://github.com/nmetluk/whois-watcher/blob/865df343553dc145fdf1f490ead4719ca2d85486/docs/deployment.md#L689),
разделы «Обновление»/«Ручной режим»/rollback; scripts/deploy.sh и §Paired release
control в конце того же документа. Начальный update раздел обещает, что одна
команда без аргументов pull/build/migrate/up выполнит выпуск. Wrapper уже только
делегирует release.py. Обычный вызов CLI без operation заканчивается argparse
error2 до каких-либо действий; обещанного workflow больше нет.

Рядом по-прежнему предложены непосредственные compose build/up/migration и
rollback через checkout/build, с комментарием downgrade -1. Поздний §1000
называет прежние команды исторической установкой и предписывает managed paired
release, immutable bundle, stop BOTH writers, ownership/readback, отдельный
manual backup и compatible app/static rollback без DB downgrade. Ранний раздел
не маркирован как неприменимый update/rollback и выглядит самостоятельной
актуальной инструкцией. Верхнее общее правило ручного backup не устраняет
противоречие lifecycle/совместимости/остановки writers.

**Влияние:**подтверждены неверная инструкция вызова и наличие взаимоисключающих
операционных путей. Следование старому ручному рецепту *может* обойти новый
порядок cutover и schema compatibility; потеря данных этим аудитом не
воспроизводилась. Устаревшие команды не исполнялись. Это не новый bypass в
wrapper: wrapper как раз не выполняет старую отдельную выкладку.

**Направление:**оставить один однозначный update/recovery путь; историческую
bootstrap-инструкцию вынести/пометить в месте копирования, удалить старый
rollback/downgrade рецепт для managed release. Проверить help/examples и ссылки
документации, явно разделить ещё не разрешённую adoption и normal update.

### A129-03 — unused runtime orjson сохраняет security debt (low/P3)

**Путь:**pyproject.toml прямой dependency `orjson>=3.9,<4.0`, uv.lock3.11.9.
Fresh pip-audit экспортов на3.11/3.12 даёт60runtime/92full packages и3raw records
в одном пакете, не0. IDs/aliases/источники — в
[inventory](../../docs/sessions/2026-12-13_task-0129-inventory.json).

**Первичные данные:**[CERT VU691395](https://kb.cert.org/vuls/id/691395) и
[исследовательский disclosure](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/)
описывают серьёзные ошибки serializer/decoder, затрагивающие в том числе3.11.x,
без исправленного upstream release на дату источников. Это package-level риск,
не демонстрация эксплуатации Whois Watcher. Никаких специальных payloads,
воспроизведения memory corruption или collision experiments не выполнялось.

**Разделение feed/primary:**GitHub GHSA API для трёх aliases возвращает
unreviewed/severity unknown/пустой machine vulnerabilities; feed не даёт fixed
versions. Feed/GHSA приписывает compact serializer CVE-2026-120506, а CERT
относит compact к120505, NumPy — к120506. Не переименовываем записи и не выдаём
3feed records за полный список независимых flaws/инцидентов. Первичные сообщения
серьёзнее и шире, чем один aggregate scanner count.

**Применимость/влияние:**rg по src/scripts и Python installed packages не нашёл
orjson imports/callers; `uv tree --frozen --invert --package orjson` показывает
только root. Reviewed API/auth/Sentry/ARQ serialization не переключён на orjson.
Подтверждено включение vulnerable dependency в runtime image; reachable
untrusted-data call не установлен, поэтому application priority low, не
скопированный critical/RCE verdict. Статический поиск не доказывает невозможность
всех динамических/C-extension imports в любой будущей конфигурации.

**Направление:**отдельно подтвердить отсутствие использования и удалить
ненужный dependency с frozen/compatibility/regression gates; если использование
обнаружится — выбрать поддерживаемый safe serializer по контракту. Не предлагать
blind version bump как fix и не добавлять новый fork/shim/override в этом аудите.

### A129-04 — detail ограничивает ответ после необязательного полного tracked-query (low/P3)

**Пути:**src/bot/webapp/api.py:domain_detail, src/db/repositories/domains.py:
DomainRepository.bulk_existing_for_user, src/subdomains/parser.py и
src/tasks/check_subdomains.py. Карточка возвращает sub_names[:100], но перед этим
передаёт весь sub_names в user-scoped IN-query. Parser/cache producer не ограничивает
число сохранённых имён этим display cap. Это зависит от размера общего CT-кэша,
а не только от числа личных подписок пользователя.

**Обычная проверка:**101синтетическое valid имя проходит настоящий parser; direct
handler с autospec repositories возвращает100строк, но вызов tracked получает101.
Настоящий repository statement компилируется asyncpg dialect в102bind parameters
(имена плюс user_id). Expected bound assertion len(requested)==100 падает именно
на101. Сеть и БД не вызываются; большой fixture/нагрузка/driver-limit experiment
не выполнялись. Полный минимальный повтор — ниже.

**Влияние:**подтверждены лишние SQL bind inputs для невидимых строк и рост
statement по всему CT-кэшу при ограниченном100элементами ответе. Возможный отказ
при очень больших кэшах/лимитах драйвера — inference, не воспроизведённый500 или
измеренный production latency. Scoped user predicate сохраняется; утечки
принадлежности между пользователями не показано. Поэтому low/P3.

**Направление:**определить bounded displayed subset до tracked lookup и проверять
tracked только для него; по необходимости отдельно ограничить чтение большого
JSON-кэша, сохранив total count/порядок и shared parent/original semantics.
Regression должна независимо сравнивать101+cached names с<=100query inputs,
возвращаемыми строками и верными user-scoped tracked flags. Product fix здесь нет.

## WebApp, первый экран и владение данными

Повторены18 настоящих browser journeys RU/EN: built dist → script SDK request →
test SDK response → ready() → signed API → real PostgreSQL/Redis → render.
Отдельные negative controls удаляют реальный SDK tag или compiled ready call
и обнаруживают потерю конкретного guard; отсутствие tag дополнительно даёт401.
Это сильнее прежнего addInitScript-only smoke, но SDK body всё ещё synthetic.

Через обычные UI действия проверены add/duplicate/reload/card, false domain
preferences/user timezone/hour/language, CSV File503→manual retry, committed
counters, group attach/filter/detach, independent Wishlist и foreign/forged/
expired identities без extra writes. Fixture command channel — owned stdin/stdout,
не production HTTP bypass; network guard запрещает egress, OfflineBot не вызывает
Telegram. First portfolio response должен быть200, а не замаскированным demo/empty.

**Визуальная проверка:**собственные screenshots390×844 просмотрены. Видны
поиск/фильтры/сортировка, честный empty state, add CTA и tab bar, иконки и шрифты;
горизонтального document overflow в этой проверке нет.
[RU](assets/task-0129/initial-ru.png) · [EN](assets/task-0129/initial-en.png).

![Built WebApp — synthetic RU initial screen](assets/task-0129/initial-ru.png)

Это macOS Chromium touch/mobile emulation и test bridge. Не проверены реальные
Android/iPhone WebView/Telegram SDK, safe areas, keyboard/viewport resize,
нативные back/file/download/clipboard, accessibility review и dark theme visual
матрица. Пустой initial screenshot не доказывает мобильную usability50k rows;
SQL и UI functional evidence указаны отдельно. Mobile release gate остаётся открытым.

Ownership прослежен через auth→scoped repository, exact IDs и user predicates
для detail/settings/groups/bulk/import/reads. IDs проверяются до SQL, bool не
становится ID. FK/cascade и actual-returning counts покрыты committed PG tests.
Global cache shared по registrable parent, subscription/original identities
раздельны; SSL/DNS/email original routing сохраняется. Обновления A146-01/02
проверены текущими settings Limits/SDK cleanup tests, старые findings не остаются
открытыми автоматически.

Error/manual retry/draft/File/query/scroll/page/generation/StrictMode и late
unmount completion покрыты текущими417frontend tests. DTO/producer fixtures и
RU/EN real t() ветки действительно рендерятся. Legacy endpoints и будущие history/
read-state/ICS/undo функции не объявляются реализованными этим аудитом.

## ADR047–048: целостность и честность результата

T-C-I пишутся в одной caller-owned transaction; publisher не видит uncommitted
intent. Epoch/token/lease и SQL receipt делают completion результатом cache+
actual WHOIS attempt, а не Job/None/kept result. Реальные ARQ tests отличают
source cancellation, confirmed rollback, unknown COMMIT и post-commit publisher
failure. Download serial initial head/future slot/cursor/freeze, per-original
identity, parent mutex nonce и restore/cascade/retention guards сохранены.
Transient followups/fanout не названы durable Telegram delivery/exactly-once.

Freshness048 хранит subsystem-specific nullable result/attempt, различает unknown/
failed/stale и не изобретает timestamp для historical data. Detail reads readonly; bounded subdomain lookup имеет исключение A129-04:
чтение карточки не делает live DNS/WHOIS и не меняет clocks.
Release compatibility/taint/reset очищает только утверждённые metadata, сохраняя
snapshots; restore сравнивает эти поля как данные, не лечит их автоматически.
Это ограниченный source/test review, не production crash/recovery certificate.

## Выпуск ADR049

Прослежены source archive/frozen locks/build-once paired bundle и независимые
payload/final/runtime identities; OCI graph/config/layers/readback/platform/source
проверяются отдельно от running role readiness. Index/retained assets, hashes,
bounded current-live-index проверка и exact image/PID/start/nonce/schema/role
heartbeats покрыты tests. Нет implicit production SHA/adoption/tag fallback.

Manual backup receipt связывает plan/run/source DB cluster/name/head/previous
release, size/hash/TOC/actual completed helper; свежесть<=3600s повторяется под
lock/перед переходами. Renewal не заменяет original pre-migration snapshot.
TOC — читаемость архива, не restore proof и не нулевой RPO.

Persistent fd exclusion дополняет durable journal/child identity: reviewed
takeover заново читает run/current/children, late/stale controller не получает
права по одному PID/age. Cutover: gate→stop bot и BOTH actual ARQ cron/consumers→
named migration→writers/bot/static→paired smoke→gate open. Lost acknowledgement
не превращается в automatic replay. Compatible app/static rollback не делает
DB downgrade. Readonly recover не исполняет actions. Обычные unit controls на
новых process boundaries прошли; actual Linux/OCI/cgroup execution требует CI,
локальный macOS не сертифицирует эти механизмы.

## Backup и независимое восстановление ADR050

**Default-off ordinary path:**BackupProducer создаёт один dump, проверяет actual
exit/size/nonempty streamed TOC и публикует final атомарно без overwrite. Metadata
enrichment условен и не запускает второй dump. Выключенный/недоступный drill не
должен отменять ordinary archive; keep36 — одна смешанная legacy/new collection.
Private mode/inode/no-symlink/confirmed child markers и no-partial eligibility
прослежены; cancellation не пишет ложный успешный Redis status. Моки executor
в ordinary tests autospec, сам FS/store/task/status настоящий. Actual pidfd/PG
child tests на macOS честно skipped, а не названы backup execution proof.

**Enriched path:**экспортированный read-only repeatable-read snapshot удерживается
до dump+oracle; один snapshot_id передаётся pg_dump, catalog проверяется до/после.
18 relations, explicit serializer context, ordered binary COPY row JSON,
bounded byte/row/field budgets и per-archive HMAC, FK/ownership/sequences/047/048
включены в сравнение. Manifest публикуется последним; FD pin/hash переживает
нормальную rotation unlink и не делает mutable/legacy archive eligible.

**Restore:**один новый собственный PG16.16/C/linux-amd64 container, Unix socket,
network none/zero ports/no source DSN/app jobs/reused volume. Actual image graph,
resource CID/daemon/image/nonce/caps отдельно от source identity. Archive restore
--single-transaction/exit-on-error и NEW-connection catalog/full-data oracle,
другой cluster identity, invariants/sequences обязательны до DATA_VERIFIED.
VERIFIED только после подтверждённой cleanup/terminal receipt. Unknown create/
wait/cleanup сохраняет journal/evidence и блокирует повтор, не угадывает owner.

Ops last dispatch/agent attempt/last verified различаются; Redis telemetry не
source of truth. Failed/unknown/stale/unavailable/disabled и real RU/EN alert
форматирование покрыты tests. Контрактные caps (64MiB archive/128MiB source и
combined oracle limits) дают ограниченный supported profile, не произвольный
production size/RPO/RTO. Offsite/encryption/PITR/global roles/ACL не доказаны
restore receipt и остаются отдельными задачами/operational gates.

## Производительность и большой портфель

На собственном PostgreSQL16.14 повторены штатные tests50k с одним INSERT SELECT,
без50k сетевых запросов/нагрузочного теста:

| Сценарий | Подтверждённый результат |
|---|---|
| Portfolio health sort, offset25000 |total50000/items50;8SQL, в том числе1own-intent batch; LIMIT/OFFSET до shaping|
| Statistics/top risks |global50000/expiring7=50000/top5;7SQL,1own-intent batch|
| Calendar offset25000 |global heat/count50000/agenda50;ещё3SQL; ORM identity map<=10|
| Pytest call duration |portfolio0.81s;statistics+calendar0.89s;включает seed/assertions, не endpoint p95|

Order/count/filter/date/health predicates, NULL/UTC/IDN/literal query, parent/original
routes и >page-size regressions проходят. Import bounded chunks сохраняет quota/
input order/actual IDs/whole-batch rollback. Bounded query count не доказывает
O(1) SQL cost: sort/count/offset всё ещё обрабатывают owned rows. Production
EXPLAIN/distribution/latency/throughput/concurrent-user SLA не измерялись.

## Зависимости и границы доступа

[Свежий machine inventory](../../docs/sessions/2026-12-13_task-0129-inventory.json):
exact versions, scopes, IDs/aliases, первичные metadata, lock/export hashes.
Python60runtime/92full на3.11/3.12:3raw records/orjson, см.A129-03. npm248metadata
total/full и omit-dev0known; runtime5lock entries (+root) не смешаны с build graph.
Scanner0 не означает отсутствие unknown risks; OS packages/isolated hooks и
build-system не покрыты project dependency exports.

aiogram3.22→aiohttp3.14.5 остаётся единственным ожидаемым metadata mismatch
наобоих interpreters; это не upstream-supported graph. Strict transport/auth
и frozen controls проходят. TASK-0143 не исполнялась. Pytest9.1.1/cap<9.2 с
AnyIO4.14.2 сохранён; upstream issue1271 описывает strict startup incompatibility,
но новое upstream исправление само по себе не разрешает менять graph здесь.
TASK-0147 остаётся отдельной. Никаких suppressions/relock/security downgrade.

**SSH:**Dockerfile фиксирует Bookworm openssh-client1:9.2p1-2+deb12u10.
Fresh [Debian60002](https://security-tracker.debian.org/tracker/CVE-2026-60002)
по-прежнему vulnerable; [OpenSSH10.4](https://www.openssh.org/txt/release-10.4)
описывает client rekey memory-lifetime fix. Pin/StrictHostKeyChecking/UpdateHostKeys
не исправляют malicious *initially authenticated* server path. Это явно принятый
G1-R01 residual, не новый доказанный инцидент и не патч u10. G1-R02 negotiation
остаток сохраняется: [Debian14145](https://security-tracker.debian.org/tracker/CVE-2020-14145)
unimportant/unfixed, отсутствие TOFU и фиксированный key algorithm сужают
применимость, не обещают нулевого fingerprinting. Другие client prerequisites
проверены по closed argv:Compression=no/no mux/forwarding/local exec/config
injection; actual server package/key/policy admission ещё не выполнен владельцем.
Package graph не объявлен security-clean. Никакого SSH/network PoC.

**Browser:**host Node22 (локально22.24.0/npm10.9.9), driver/test1.66.0, local
Chromium160.0.8195.19. Registry manifest/config hashes официального pinned
`mcr.microsoft.com/playwright:v1.66.0-noble@sha256:53d5d5e3cd8179ce4918b00797931f5bc2c4ea4963349bef423e6d43628308e9`
перепроверены; image history содержит Node build ARG26.15.0. Это metadata
наблюдение, не локальный execute этого image. Node22 остаётся host test driver,
Node image не подменяет его. Official docs требуют matching driver/browser
versions и закрытый server endpoint. Current controller:pwuser/read-only driver
mount/cpu1/mem1GiB/pids256/private IPC/loopback+secret path/expose loopback,
exact CID/profile cleanup и cancellation guards. Эти controls проверяются в CI;
macOS native browser run — отдельный способ запуска, не image proof.

## ARQ970 / Redis / повторяемость CI

Actual registry:backup660s, drill960s, unrelated jobs60s. ARQ0.28 derives
in_progress_timeout_s=max registered timeout+10, поэтому970s **для всех** jobs.
Это влияет на время обнаружения потерянного worker/занятого job ID, но не меняет
execution timeout60s или SQL receipt/lease120s047. Existing actual Redis tests
проверяют TTL/normal finish/controlled loss без970sleep, fake completion или
удаления чужих ключей. Linux own-worker-loss case skipped локально и нужен в CI.
Не заявляется70s/global lookup recovery SLA. Это принятая coupling, не устранённая
этим аудитом availability неопределённость.

Перечитаны логи [worker48897322007](https://github.com/nmetluk/whois-watcher/actions/runs/48897322007/job/150391415559),
[scheduler49049031874 attempt1](https://github.com/nmetluk/whois-watcher/actions/runs/49049031874/attempts/1)
и [success49042703319](https://github.com/nmetluk/whois-watcher/actions/runs/49042703319/job/150852662018).
Два выхода — redis.exceptions.TimeoutError при открытии соединения из ARQ
heartbeat/run_cron, не assertion о повреждённых WHOIS/backup данных. На той же
runner-github3 Release прошёл25tests/2972.88s; scheduler run тоже прошёл повтор25/
2532.49s. Выборка не доказывает причину, «сломанный runner», ресурсный предел,
починку сети или возможность безопасно скрыть сбой retry policy.

Отдельно [BuildKit download attempt](https://github.com/nmetluk/whois-watcher/actions/runs/49055848465/attempts/1)
вернул49283072 из94665900bytes за180.003s, stage=read/category=timeout. Это
bootstrap download до builder/application assertions, не failure восстановления
данных. Bounds/checksum/named extraction и диагностика реально покрыты tests;
не продлевались и не обходились в аудите. Queue wait, downloads, actual native
work и cleanup имеют разные clocks. Native Release historical42–50min не
endpoint latency; CI hard60/work55 — не гарантированные5min cleanup reserve.
Restore hard30/work25 и меньшие операционные лимиты отдельны.

Исторические `db6a20c` и `253d75f` cancellation cleanup UNKNOWN, а также первый
chart observation на`1893bb4`, остаются **UNKNOWN** из опубликованных журналов.
Новый успешный запуск не доказывает задним числом cleanup/ownership/исход старого
run. Не проводилось сканирования/удаления historical resources или production
reconciliation. Unknown outcomes не переименованы в test success.

YAML/CI reviewed:contents:read/persist-credentials:false, fork-hosted fallback,
VDS smoke routing/timeouts/random localhost ports/tmpfs, no broad prune.
Read-only GitHub policy API сейчас вернул approval_policy=all_external_contributors.
Это проверка одной настройки, не аудит всей безопасности VDS/runner filesystem/
секретов. Routing YAML не security boundary, persistent self-hosted residual
остаётся. Exact-head новый CI и отдельный status-head CI обязательны перед сдачей;
предыдущие зелёные PR114/116/118 использованы как исходный material, не как новый
test result.

## Испытания и ограничения этой сессии

| Проверка | Результат |
|---|---|
| Python3.12.13 frozen unit |2660passed/35Linux skips;184.12s|
| Local PG16.14/Redis7.4.7 integration |202passed/4Linux skips;31.73s|
| Separate release/restore native modules on macOS |27skipped;не runtime proof|
| Python3.11.15 fresh -W error selected transport/auth/release/restore controls |105passed;9.88s|
| Node22.24.0 frozen strict install/lint0/Vitest/build/icons |417passed;25files;build/lint success|
| Playwright1.66 local native Chromium |18passed RU/EN;28.6s;test bridge,real API/PG/Redis|
| Browser ownership unit controls |passed|
| 50k ordinary SQL regression controls |2passed;3.09s;query counts выше|
| Ruff/Black --check/mypy |passed;433formatted/217typed files|
| Pre-commit --all-files / handoff / diff |проверяются до commit;только audit/docs metadata|
| Additional expected source policy regression |1failed DID NOT RAISE, A129-01;полный код ниже|

Первый E2E запуск корректно остановился на dedicated_test_database_only; второй
не имел применённой схемы из-за пропущенных мною synthetic required Settings при
alembic. Исправлен только запуск:создана отдельная ww_e2e_audit129 и переданы
BOT/WEBHOOK synthetic env для migration. Третий полный прогон18passed. Fixture/
production code и guards не менялись; эти два отказа не product findings.

Docker daemon локально недоступен. Не устанавливались ОС пакеты/daemon/VDS и
не объявлен выполненным Linux OCI/pidfd/cgroup restore/release здесь. Полный
CI текущего audit head, CLI submit, отдельный status commit и его полный CI
фиксируются ссылками в session/PR/Issue119 после завершения. Subsequent product
SHA не покрывается автоматически. Реальные Windows/phone/production/SSH endpoint/
offsite/restore drill operator admission остаются limitations, не зелёными
галочками. Fixes/следующие задачи/deploy/self-merge/done не выполняются.

## Повторение A129-01 без side effects

Запустить как временный pytest module с тем же frozen env. Он ожидает необходимое
поведение и падает на audited source; mocks только metadata API с autospec.

```python
from unittest.mock import create_autospec
import pytest
from scripts.release_lib.gates import CORE_CHECKS, SourceGate
from scripts.release_lib.contracts import ReleaseError

def test_source_requires_restore_and_browser_success():
    gate = SourceGate()
    source = 'a' * 40
    checks = [dict(id=i+1, name=name, head_sha=source,
                   app={'slug': 'github-actions'}, status='completed',
                   conclusion='success') for i, name in enumerate(CORE_CHECKS)]
    checks += [dict(id=100+i, name=name, head_sha=source,
                    app={'slug': 'github-actions'}, status='completed',
                    conclusion='failure') for i, name in enumerate(
                        ('Restore drill contract', 'WebApp browser scenarios'))]
    gate.api = create_autospec(gate.api, side_effect=[
        {'status': 'ahead'},
        [{'merged_at': 'recorded', 'base': {'ref': 'main'}}],
        {'check_runs': checks},
    ])
    with pytest.raises(ReleaseError, match='source_checks'):
        gate.shipping(source)
```

## Повторение A129-04 без сети и БД

Временный Python module из корня clone, frozen env и PYTHONPATH=.; нужны только
синтетические required Settings BOT_TOKEN=123:TEST,
WEBHOOK_BASE_URL=https://local.example, WEBHOOK_SECRET=synthetic,
POSTGRES_PASSWORD=synthetic для import существующих test helpers. Никакой сервис
не запускается. Ожидаемый bound assertion падает; вход101/выход100/SQL102.

```python
import asyncio, json
from contextlib import asynccontextmanager
from unittest.mock import create_autospec, patch
from aiohttp.test_utils import make_mocked_request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.engine import Result, ScalarResult
from sqlalchemy.dialects.postgresql.asyncpg import dialect
from src.bot.webapp import api
from src.bot.webapp.dependencies import WEBAPP_USER
from src.db.models import SubdomainEnumCache
from src.db.repositories import (
    DomainRepository,
    WhoisCacheRepository,
    SubdomainEnumCacheRepository,
)
from src.db.repositories.webapp_portfolio import WebAppPortfolioRepository
from src.subdomains.parser import parse_crtsh_response
from tests.unit.test_webapp_settings import make_domain, make_user


async def main():
    names = parse_crtsh_response(
        "example.com", [{"name_value": f"s{i:03}.example.com"} for i in range(101)]
    )
    assert len(names) == 101
    sql = create_autospec(AsyncSession, instance=True)
    result = create_autospec(Result, instance=True)
    scalars = create_autospec(ScalarResult, instance=True)
    scalars.all.return_value = []
    result.scalars.return_value = scalars
    sql.execute.return_value = result

    @asynccontextmanager
    async def session():
        yield sql

    domains = create_autospec(DomainRepository, instance=True)
    domains.get_by_id.return_value = make_domain()
    domains.bulk_existing_for_user.return_value = {names[0]}
    whois = create_autospec(WhoisCacheRepository, instance=True)
    whois.get.return_value = None
    sub = create_autospec(SubdomainEnumCacheRepository, instance=True)
    sub.get.return_value = SubdomainEnumCache(
        registrable_domain="example.com", subdomains=names
    )
    portfolio = create_autospec(WebAppPortfolioRepository, instance=True)
    portfolio.pending_tracked.return_value = set()
    request = make_mocked_request("GET", "/domain/23", match_info={"domain_id": "23"})
    request[WEBAPP_USER] = make_user()
    with patch.object(
        api, "get_session", create_autospec(api.get_session, side_effect=session)
    ), patch.object(
        api, "DomainRepository", create_autospec(DomainRepository, return_value=domains)
    ), patch.object(
        api,
        "WhoisCacheRepository",
        create_autospec(WhoisCacheRepository, return_value=whois),
    ), patch.object(
        api,
        "SubdomainEnumCacheRepository",
        create_autospec(SubdomainEnumCacheRepository, return_value=sub),
    ), patch.object(
        api,
        "WebAppPortfolioRepository",
        create_autospec(WebAppPortfolioRepository, return_value=portfolio),
    ), patch.object(
        api,
        "_batch_caches",
        create_autospec(api._batch_caches, return_value=({}, {}, {}, {})),
    ), patch.object(
        api, "_batch_groups", create_autospec(api._batch_groups, return_value={})
    ):
        response = await api.domain_detail(request)
    body = json.loads(response.text)
    assert response.status == 200 and len(body["subdomains"]) == 100
    assert body["subdomains"][0]["tracked"] is True
    requested = domains.bulk_existing_for_user.await_args.args[1]
    await DomainRepository(sql).bulk_existing_for_user(17, requested)
    compiled = sql.execute.await_args.args[0].compile(
        dialect=dialect(), compile_kwargs={"render_postcompile": True}
    )
    print(
        json.dumps(
            {
                "cached": len(names),
                "returned": len(body["subdomains"]),
                "requested_tracked": len(requested),
                "bind_parameters": len(compiled.params),
                "owner": domains.bulk_existing_for_user.await_args.args[0],
            }
        )
    )
    assert (
        len(requested) == 100
    ), "tracked query should be limited to the 100 displayed names"


asyncio.run(main())
```
