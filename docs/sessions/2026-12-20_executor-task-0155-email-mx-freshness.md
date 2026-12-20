# TASK-0155 — свежесть MX

Исполнитель codex. Clean clone main e043605f2421fb5fdea6960e3ffbd64222fe468d,
frozen Python3.12 environment, hooks installed. Claim9706fcb опубликован в
ветке task/0155-email-mx-freshness. Scope — Issue133/task;0156 отдельно после
приёмки. Production/пользовательские данные/Telegram network не использовались;
финальная назначенная DNS-матрица подменяет resolver boundary (оговорка о раннем запуске ниже).

## Исходное наблюдение

whois._send_whois_card проверяет только email_cache is None, deep callback
только next_check_at, check_email_deep читает mx_records без возраста,
calculate_next_email_check при SPF+DMARC возвращает7days. Due repository
учитывает только сохранённый next_check_at. Граница принята строгой24h.

Первый компонент: общий UTC predicate,7tests passed (Python3.12):0,
24h−1us,24h,24h+1us,7days,future,unknown/naive/timezone equivalence.
В первом коммите057e4f4 predicate ещё не был интегрирован; это был исходный checkpoint, не сдача.

## Выбранное направление

Использовать существующий basic worker/resolver и repository для refresh,
исходное время успешного MX snapshot; attempt/next/deep fetched не заменяют его.
Описать provenance в existing JSONB dane под отдельным versioned ключом
(все найденные readers используют отдельные known fields), включая source
observed_at,domain и MX host+priority. Старые deep без provenance пересобрать;
проверять own10min и исходные24h/совпадение актуального набора.
SQL migration не предполагается; до реализации проверить все callers.
Для concurrency требуется проверка владения existing Redis lease после
scoped cache row lock перед принятием результата, token-safe unlock; diff
вычислять по актуальной locked строке. Это отдельное пересечение для будущего
merge с ordering fence PR132, не перенос всей незавершённой истории в main.
Планировщик: daily success, override старого weekly с сохранением failure
backoff и bounded batch/dedup. Реальные PG/ARQ и bot paths ещё предстоят.
Доставку нового deep snapshot после commit не объявлять исправленной:0156.

## Сохранение PR132

При смене окружения прежний /tmp/ww-task-0111-executor недоступен. Remote
757fd218d882a0a51e5485a006e9dd0b6ecd84ac/draft PR132 не изменялся/не отменялся.
Создан отдельный preserved worktree от этой ветки с двумя восстановленными
незапушенными изменениями: R11107 positive due score/exact expected Redis
close warning и SOURCE reference из accepted job151573447817. Resume notes
содержат proof12PG/Redis/HTTP passed обеPython и8ADR047receipt cases. TARGET
observations старые намеренно: нужен actual target и возврат ci_restore order.
Не сигналить старые PID/ports из прежней среды: ownership сейчас не подтверждён.


## Реализация (рабочая редакция, ещё не сдача)

Общий predicate допускает 0≤age<24h; ровно24h, future/naive/unknown
не допускаются. Источник basic требует last_successful_check_at=fetched_at,
реального массива MX (пустой массив — успех), без evidence последнего сбоя.
WHOIS /check/text используют общий _send_whois_card: explicit basic refresh
после выхода из исходной DB transaction, до форматирования. Resolver settings
передаются прежнему worker/client. Неподписанный домен не становится подпиской.
Ошибка даёт настоящий RU/EN fresh-MX-unavailable, не старые узлы/«нет MX».
Компактный ответ сохраняет сортировку и показывает MX priority перед host.

Deep worker перед DANE получает такой же подтверждённый basic snapshot;
перед записью повторно проверяет его под row lock. Если за время сбора источник
истёк или актуальный набор сменился, результат не объявляется текущим.
В existing email_deep_cache.dane JSONB добавлен закрытый mx_source_v1:
version=1, domain, aware observed_at и records[{host,priority}]. Новых колонок,
DDL, default/backfill нет. Все found dane readers проверены: formatter читает
host_tlsa отдельно; metadata-only не изображает отрицательный TLSA результат.
Старый report без versioned origin не переиспользуется. Callback проверяет
own10min И source24h И текущий MX set+priority. Basic сохраняет original FQDN,
кнопка deep — прежнего registrable parent.

Успех scheduler теперь daily даже с SPF+DMARC. Repository включает сохранённые
weekly rows по age успешного MX, сохраняя active/unmuted EXISTS, limit500 и
failure backoff. Стабильный ARQ jobId привязан к domain/next/success generation;
два тика до исполнения не создают два задания. Локальный реальный Redis это
подтверждает. Existing worker guard60s получил unique nonce, compare-delete;
принятие success/failure под cache row lock проверяет ownership, diff строится
из актуальной locked строки. Потерявший lease worker не пишет/не уведомляет и
не удаляет заменивший lock. Это не новый durable delivery protocol и не
история; будущий merge PR132 должен совместить nonce check с ADR051 acceptance
fence, не убрать ни одну проверку. Mixed old/new writers не обещаются.

Read-only freshness mapper помечает expired weekly email stale, неизвестный
MX source unknown; чтение не делает DNS/enqueue. Последние известные даты
сохраняются. Delivery нового deep report после commit по-прежнему отдельная
0156: здесь не заявлено, что этот дефект исправлен.

## Проверки и ограничения текущей редакции

Frozen Python3.12.13 и3.11.15, локальный собственный PostgreSQL16.14(Homebrew),
собранный из официального source Redis7.4.7. Services — случайные loopback
порты51334/51335, отдельная ww0155 DB/queue keys, synthetic domains/users.
Redis source SHA256 c97e57b0df330a9e091cacff012bebe763c275398cf36ff44cdba876814b595b.
Это не production и не PG16.16 restore proof. Docker daemon локально недоступен;
native/release/browser/restore proof должен дать неизменный CI.

Реальные PG tests используют commit→новый AsyncSession; DNS подменяется
только Resolver boundary настоящими dnspython MX/TXT/TLSA rdata, basic/deep
collectors и DANE остаются настоящими. Bot I/O — spec/autospec; t() настоящий.
Есть /whois RU/EN и no-subscription/unknown/future/24h−1us/exact24h/7days,
original-subdomain и callback parent, original23h58→+3min при own10min TTL,
смена MX/legacy report/fresh positive, source change/expiry во время collector,
empty vs resolver failure, weekly due/daily next/bounded selection/backoff,
реальный Redis duplicate job/nonce replacement/cancellation.

In-memory mutations (исходники не менялись): callback legacy next_check-only
даёт intended expired_source failure + свежий positive pass; снятие source-age
проверки даёт intended 23h58→+3min failure + changed-set positive pass; снятие
nonce ownership даёт intended overwrite-newest failure на реальном PG/Redis.
Strict warnings не подавлялись. Предварительный запуск mutation до collection
дал PytestAssertRewriteWarning и НЕ считается proof; подтверждённый запуск
патчит после collection. Earlier invalid legacy fixture был отвергнут настоящим
CHECK (ok без success); fixture исправлена на code/attempt=NULL, constraints
не менялись.

Для воспроизведения выставить CI=1, POSTGRES_HOST=127.0.0.1,
POSTGRES_PORT/REDIS_PORT собственных сервисов, POSTGRES_USER/POSTGRES_DB своей
пустой dev-БД и синтетический POSTGRES_PASSWORD. Затем в frozen окружении
(полная используемая сопутствующая матрица перечислена выше):

```text
uv run --frozen --python 3.12 pytest tests/integration/test_email_mx_freshness.py tests/unit/test_email_mx_freshness.py tests/unit/test_email_mx_source.py -m "not integration"
```

Сопутствующие unit files и весь tests/unit запускались отдельно с той же
изоляцией; --no-showlocals использован в локальном выводе, strict warnings
не менялись. Existing CI сохраняет штатные flags/полный scope.

Финальные counts/exact code CI будут добавлены после завершения проверок.
Baseline057e4f4: Handoff50645430604 success; CI50645430712 остальные four jobs
success, Release156274842037 ещё выполнялся при этой записи; его не отменять.


Промежуточный итог актуального набора:215passed +1 live-domain integration
case deselected на frozen3.12.13(11.75s) и3.11.15(9.91s).
Это43 настоящих PG/Redis/bot cases плюс172 сопутствующих unit cases;
не native/mobile/production proof. Mypy src обеPython clean; Ruff/Black/hooks
и handoff validation153tasks clean. Final local unit suite:2812passed,35 Linux-only skips/1 live integration deselected,
149.35s на3.12.13. Реальный mobile smoke не выполнялся. Full current-code CI ещё
предстоит; claimed/draft сохраняются.


### Уточнение границ локального запуска

В раннем запуске двух старых unit files без marker exclusion был по ошибке
захвачен существующий integration-marked google.com smoke. Этот запуск не
учитывается как контролируемое synthetic DNS доказательство задания; новых
live probes не добавлялось. Последующие и все финальные локальные команды
используют -m "not integration", сохраняя реальные arq/PG cases (их marker arq).
Существующий live smoke не удалён/не ослаблен; полный штатный CI остаётся
неизменным. Измерения215/2812 выше относятся именно к указанным финальным
срезам с исключением этого одного case.

Product/source commit6049a47 сформирован локально после hooks. Следующий
локальный docs/evidence commit сохраняет тот же product code: обе версии
HEAD^/HEAD репетиции содержат полную реализацию0155. Dependency locks,
workflow/resource policy, auth/schema/assets не менялись (git diff проверен).
Этот evidence checkpoint не submit; statusclaimed/PRdraft сохраняются.


### Дополнительные normal-entry controls перед публикацией

Новый actual-subscription case: два конкурентных manual/scheduled вызова и
последующее identical observation дают ровно один реальный ARQ notice
(user_id, original domain, mx_changed), не просто mock count. Expired-lease
case теперь также имеет active subscriber: новый committed snapshot/time
и replacement nonce сохраняются, старый worker не ставит notice. Delayed
owned test tasks имеют finally cancel+join даже при падающем negative control.
Successful empty/failed resolver и DKIM selector-set semantics не менялись.

Отдельный positive current basic snapshot с НОВЫМ временем, но тем же MX set,
не продлевает source старого deep report. Это изолирует именно original-source
24h, а не только текущую stale basic строку; проверено pure reader и настоящим
callback RU/EN (own report age3min). Все created email/deep/DNS/SSL cache rows
fixture удаляет только по своим exact generated domains, queue — по своим IDs.
Actual scheduler job infos подтверждают function=check_email_intel и args.

Итоговая расширенная матрица219cases (46PG/Redis/bot +173unit), 1 existing
live integration smoke deselected. Python3.11.15:219passed/9.82s;
Python3.12.13:219passed/11.72s. До локализации новых helpers ниже product src не менялся
после6049a47; full unit2812 выше относится к этому product code до добавления
одного pure regression, который включён в219. Full CI обязан проверить всё
актуальное дерево. Никаких warning filters/skip новых cases/resources changes.


### Финальная локализация новых helpers / exact pre-push checks

Проверенный новый import edge: размещение pure policy в email_intel package
загружало deep_client через существующий eager __init__ уже при import
EmailIntelCacheRepository. Actual fresh process дал specific
email_collectors_eagerly_loaded. Исправлен только введённый здесь edge:
pure policy теперь src/utils/mx_freshness.py, origin read-model —
src/services/mx_source.py. Existing email_intel.__init__ не переделан;
это не global import cleanup и не доказательство причины исторических native
отказов. Fresh-process regression с -W error проверяет repository import без
почтовых collectors. Shared report TTL используется writer+reader, остаётся600s.
JSON fields/version/24h/source rules не менялись.

Точная финальная матрица:220passed/1existing-live-smoke deselected:
Python3.12.13 12.46s; Python3.11.15 10.13s. Это46PG/Redis/bot cases +174unit.
Full local unit после нового import edge:2814passed,35Linux-only skipped,
1existing-live-smoke deselected,148.98s. Mypy src обеPython clean,
Ruff/Black/handoff153tasks clean. Runtime/dependency/workflow/schema/API/auth
не расширены; после локализации проверяется полный unchanged CI.

Baseline057e4f4 завершён: все6checks SUCCESS, CI50645430712 и
Handoff50645430604; Release job156274842037 —25passed/2729.44s,
завершён2026-12-20T16:37:23Z. Run не отменялся. Это baseline, не verification
внедрения0155. Теперь можно публиковать code/evidence вместе и проверять новый SHA.


Pre-push product checkpoint: f857f8433758c810159543763334792468f8e7a7. Следующий commit меняет только этот
отчёт; HEAD^/HEAD имеют byte-identical src/scripts/workflows/locks/schema,
обе genuine snapshots содержат актуальные helpers/nonce/source guards.
Additional in-memory mutant снял ТОЛЬКО original observed_at age condition:
new_basic_confirmation case дал intended failure, changed-set positive прошёл
(1failed/1passed). Это не подавление warnings/не опубликованная mutation.
Baseline completed до push; новый CI должен проверять именно новый SHA.


## Code CI ad759ab — deterministic existing-double adaptation

[Backend156299450501](https://github.com/nmetluk/whois-watcher/actions/runs/50653281541/job/156299450501):
1failed/3111passed/27skipped,770.17s. Единственный failure — existing
PG ADR048 lifecycle case email_intel, await Redis.get получил MagicMock.
set/delete/eval уже были awaitable doubles, get до nonce guard не использовался.
Новая узкая test-only адаптация: AsyncMock(spec=Redis.get), exact domain key
и token фактического preceding worker SET. Все прежние success/failure/recovery/
cancel/rollback asserts сохранены, src/таймеры/ресурсы не меняются.

Исправленный срез4 ADR048 real-PG lifecycle cases (Redis boundary spec-double)
+46 новых real PG/Redis/bot cases:50passed на3.12.13(7.16s) и3.11.15(7.79s).
Новые46cases уже прошли и в первом Linux backend job; source failure не найден.
Restore/WebApp build/browser/Handoff наad759ab SUCCESS; текущий Release
156299450374 оставлен завершаться. Old failed backend не перезапускается без
исправления. После Release — publish test/session commit и full CI нового SHA,
затем обычные submit/status/final CI. Claimed/draft, validated_head_sha отсутствует.
Локальные ownPG/Redis кратко перезапущены для этого воспроизведения; исторические
и чужие ресурсы не тронуты.


## UTC elapsed-day SQL correction before next code CI

В дополнительном real-PG check найдено различие Python UTC elapsed24h и
PostgreSQL timestamptz ± interval(days=1) при DST session timezone. SQL clock
управляется только в test boundary, timezone устанавливается SET LOCAL в своей
transaction. Anchor2026-10-25T01:30Z, UTC/Europe-Berlin и age24h−1us/exact24h/+1us:
до исправления2failed/4passed (Berlin exact/+1us delayed), после6passed.
Нормализованы вычисляемые WHERE/ORDER BY timestamps в UTC до interval arithmetic;
stored dates/backoff/limit500/clock/config/schema/resources не менялись.
Это соблюдение исходного UTC24h контракта, не новая семантика/clock override.

Final combined current-tree230passed/1existing-live-smoke deselected:
Python3.12.13 14.37s, Python3.11.15 11.15s. Это56real-PG cases (52MX SQL/Redis/bot,
включая6SQL-only DST, и4existing lifecycle с Redis boundary double) +174unit.
Mypy src обеPython clean; прежний full unit2814 наad759ab сохраняется как
предыдущий measured full slice; SQL predicate покрыт новой реальной матрицей,
полный CI нового SHA обязателен. Runtime/dependency/workflow policy неизменны.
Issue evidence: https://github.com/nmetluk/whois-watcher/issues/133#issuecomment-7891388153 .
Current Releasead759ab всё ещё выполнялся при этой записи; push пока отложен.


UTC product checkpoint 923d51c139827ac2867f15adb00e2870962256b2; следующий docs commit сохраняет одинаковые
src/scripts/locks/workflows/schema в HEAD^/HEAD. Обе paired candidates содержат
SQL UTC correction и актуальный nonce double.230cases обеPython и все hooks
проверены до публикации; code CI следующего SHA ещё обязателен.


Currentad759ab Release завершён штатно2026-12-20T17:43:56Z:
[156299450374](https://github.com/nmetluk/whois-watcher/actions/runs/50653281541/job/156299450374)
SUCCESS,25passed/2846.43s. OverallCI FAILURE только из-за вышеописанного Redis
GET double. Run не отменён, исход сохранён. Теперь publish проверенных local
commits и полный CI нового SHA. Обе HEAD^/HEAD имеют byte-identical product
source с UTC SQL correction; statusclaimed/PRdraft/без validated_head_sha.


## Полный code CI и штатный submit

Проверенный code head: `fac6f152fd92a693f20946b9114f5bfc39fbb493`.
[CI50658966325](https://github.com/nmetluk/whois-watcher/actions/runs/50658966325)
и [Handoff50658966332](https://github.com/nmetluk/whois-watcher/actions/runs/50658966332):
все шесть check-runs точного SHA завершены SUCCESS.
Backend3118passed/27skipped,641.56s; WebApp build/browser и Restore SUCCESS.

Первый Release156317239638 завершился FAILURE:22passed/1failed,1604.03s,
`synthetic_actor_failed:probe_protocol`, runner-github2-whois-watcher.
Стадия verify_artifact→rollback_after_lost_static_ack→actor(interrupted),
child74 вместо ожидаемого lost-static-ack72. Причина protocol rejection
не различима; не доказаны MX regression, нехватка CPU или dependency timeout.
Cold chart actual job37188ms, PNG/photo valid; controller acknowledgement132999ms
(не успевало в120s, успело в согласованные135s). Контроллер завершил cleanup,
четыре pidfd-bound descendant exits подтверждены. Исторические UNKNOWN отдельно.
[Полный исход](https://github.com/nmetluk/whois-watcher/issues/133#issuecomment-7892111556).

После completed workflow выполнен один rerun только failed job на SAME SHA,
без source/resource/deadline/policy изменений.
[Release156329818664](https://github.com/nmetluk/whois-watcher/actions/runs/50658966325/job/156329818664)
SUCCESS:25passed/2804.08s. Job18:26:11Z→19:14:03Z, controller exit19:13:55.450Z,
четыре pidfd-bound descendant exits подтверждены. Cold chart valid_bound,
expected send/PNG; controller acknowledgement129796ms при135s (позже120s),
loop_closed122304ms; ARQ job и прежние60s/resources сохранены. Этот успешный
повтор не устанавливает причину предыдущего отказа. Сетевые EOF gh watch
сверялись по API, не трактовались как исход job и не создавали новых runs.

После чистого дерева и exact-head six-success: PR135 переведён ready,
штатный handoff submit перевёл TASK-0155 в in_review и сохранил
validated_head_sha=fac6f152fd92a693f20946b9114f5bfc39fbb493.
Этот отдельный status/evidence commit не меняет product/scripts/workflows/locks/
schema. Его полный final-SHA CI ещё должен завершиться; submit для status SHA
не повторяется. Конечный результат публикуется в Issue133 без бесконечных
дополнительных docs commits. Merge/done/production/TASK-0156 не выполняются.
