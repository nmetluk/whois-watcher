---
id: TASK-0136
title: WebApp bulk: фактический count и строгий payload
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134, TASK-0137]
branch: task/0136-webapp-bulk-actual-count
owner: codex
session: docs/sessions/2026-12-10_task-0136-active-bulk-limits.md
pr: https://github.com/nmetluk/whois-watcher/pull/90
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/89
validated_head_sha: 2bcbaff512d4ebca65b78c200884fac6e7001f56
merge_commit: 604ce32f3fe3cea81da92781c1c510c7bbe61a23
---

# TASK-0136 — WebApp bulk: фактический count и строгий payload

**Severity:** medium. **Основание:** [F02 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

В api.bulk_actions выражение getattr(res, "rowcount", len(ids)) or len(ids)
заменяет ноль удалений длиной входа. На двух отсутствующих для владельца ID
получается processed=2 при фактическом нуле, ownership при этом сохранён.

Перенести bulk SQL в scoped repository; возвращать фактическое число
удалённых строк без fallback. Валидировать object/action/list/positive bigint,
строки/bool/float/duplicates/пустой список по явному контракту; определить
конфигурируемый batch cap. Malformed JSON и неверный тип должны давать
контролируемый отказ до SQL. Не возвращать str(DB exception) в errors;
ошибка транзакции не маскируется success. Сохранить действующий bulk UI.

## Проверки и DoD

HTTP+PostgreSQL: missing/foreign/repeated/mixed/duplicates, ноль удалений,
фактический результат после commit в новом AsyncSession; ownership обоих
концов add_to_group, invalid payload и controlled errors. Проверить оба
entry paths root/subapp; внутренние моки только spec/autospec.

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

Назначение — [Issue #89](https://github.com/nmetluk/whois-watcher/issues/89).

TASK-0137 принят в PR #88; strict ID parser/guards — новая baseline.
Это следующее единственное назначение: clean актуальный main/hooks/claim,
ветка `task/0136-webapp-bulk-actual-count`, один новый PR. Не продолжать ветку
0137, зависимости/runtime/override/RequestKey не переделывать.

### Явный bulk request/response контракт

Authenticated POST /bulk, JSON object, две поддержанные операции:

| action | Разрешённые поля |
|---|---|
| delete | action, ids |
| add_to_group | action, ids, group_id |

Action — строка; strip как в прежнем endpoint допустим, затем только эти
два значения. None/bool/number/object/empty/unknown —400invalid_action,
без raw action в ответе. Malformed JSON/non-object/unknown/read-only/extra
fields —400invalid_payload. Missing/non-list/невалидный элемент ids —
400invalid_ids; каждый ID строго positive bigint int через shared valid_id,
без bool/float/string coercion/молчаливого пропуска. Invalid group_id —
400invalid_group_id; для delete group_id считается лишним полем.

Добавить Limits.webapp_bulk_max_ids, default200, положительный env override.
Сначала ограничить длину исходного массива (включая дубли), затем deduplicate
с сохранением порядка. Больше cap —413batch_too_large до business query/write.
Дубликаты разрешены, один и тот же ID не увеличивает processed повторно.
Empty ids[] сохраняет совместимый явный no-op:200processed0/errors[].
Для add_to_group даже пустой список требует собственного target group;
foreign/missing target — одинаковый404not_found. Auth lookup допустим до
validation, но invalid payload/cap не выполняет domain/group business SQL.

Успех только после commit: прежний envelope
{ok:true,action:canonical_action,processed:int,errors:[]}.
Processed — фактически изменённые строки: для delete удалённые свои UserDomain,
для add_to_group только новые связи (уже существующая связь =0).
False/0/None от драйвера не подменять длиной запроса; лучше RETURNING/count
реальных results без getattr fallback. Missing/foreign valid domain IDs
одинаково не затрагиваются и не дают поэлементных сведений; mixed выборка
меняет собственное подмножество и считает только его. Все domains чужого
владельца —success processed0, повтор delete/attach —0.

### Repository/service и атомарность

Thin handler → validated bulk service → scoped repository operations.
В api не остаётся SQL/ORM bulk DELETE; переиспользовать repositories/общий
ID guard. Существующие одиночные GroupRepository.attach/detach и их True/False
semantics не менять. У target group и каждого изменяемого domain проверяется
владелец; user только из auth, не из body. FK/cascade/schema неизменны.

Batch queries вместо per-id attach/get loops: scoped DELETE RETURNING для
delete; batch insert связей с ownership predicates и ON CONFLICT DO NOTHING
для attach (либо эквивалентные bounded операции). Не требовать загрузки всего
портфеля/всех групп. Query count не растёт на каждый domain в пределах batch;
обычные query-count tests без fragile timing threshold. Фактический результат
подтверждается новым AsyncSession после commit.

Одна бизнес-транзакция на request. Unexpected DB/flush/commit error выходит
из session/откатывает весь batch и превращается в503bulk_failed вне transaction,
без ok/processed/partial success/str(exc)/SQL/params. Не catch-all per element
и не коммитить удачную часть после ошибки. CancelledError не подавлять.
Ожидаемые non-owned/missing IDs — scoped zero matches, не DB exceptions.
Ownership target group проверять также для empty/no-matching batch.

Audit — best-effort по существующему helper **после успешного commit**, с
реальными action/count/requested и без чувствительных payloads. Ошибка audit
не отменяет подтверждённое изменение/не делает ложный business failure;
при business failure success audit не записывается. Не вводить DB↔Redis/
outbox/queue изменения: в этой операции фоновая очередь не нужна.

### Frontend/callers и проверки

Сверить всех bulkAction/callback callers. Сохранить helper/envelope/правильные
валидные payloads и actual0; добавить точные types/response validation там,
где bulk helper читает результат. Extra не может молча переписать action/ids.
Malformed200 не выдавать за success, controlled400/413/404/503 доходят до
существующего error/retry path. Не создавать новый bulk-screen/фичу ради
теста неиспользуемого helper. Затронутые пользовательские тексты — RU/EN,
не изменять portfolio runtime validator TASK-0139 в этом PR.

- HTTP/ORM/autospec: оба entry forms, все payload/types/unknown fields,
  action trim/unknown, ID guards/max, group types, raw cap до dedup, empty
  no-op, duplicate/mixed/foreign/missing/repeat и реальные processed0/1/N.
- PostgreSQL commit→новый AsyncSession: actual delete/attach/ON CONFLICT,
  FK membership cascade, сохранность других users/groups/Wishlist/WHOIS cache,
  чужой/missing target404 и отсутствие mutation. Обычная конкурентная повторная
  attach не создаёт дубликаты/не считает их дважды.
- Injected mid-operation/flush/commit failure после изменения даёт rollback
  всего batch/503 без SQL leakage/false audit. Repository tests и HTTP могут
  использовать управляемые test hooks/autospec, не ослаблять настоящую БД.
  Query-count для малого и большего обычного batch, не per-record SQL.
- Минимальный frontend fetch-boundary bulk helper test с реальными bytes/JSON:
  валидные actions/payload/0, malformed success и errors; прежние tests/build.
- Сохранить все0104–0110/auth/RequestKey/ID/transport/FSM/ARQ/DENIC/CSV guards,
  frozen Python/Node lock/override/TASK-0143, workflows/VDS/schema/icon assets/
  HMAC/TTL/CORS. Только обычные synthetic локальные tests; production,
  внешние/нагрузочные сценарии, миграции и deploy не поручены.
- Ruff/Black/mypy, unit/integration PostgreSQL/Redis CI, frontend tests/build,
  handoff validate. Новый session с исходным processed2/actual0 и исправлением,
  submit после зелёного code CI, отдельный status commit, checks его SHA,
  PR архитектору. Самостоятельного merge/deploy и следующих задач нет.

## Возврат после архитектурного ревью — 2026-12-10

Существующий [PR #90](https://github.com/nmetluk/whois-watcher/pull/90),
head `9b70eadbd7d73ad4399339fdfa0bded96735eb9b`, не принят:
[один P2](https://github.com/nmetluk/whois-watcher/pull/90#pullrequestreview-6278470511).
Отчёт: [architect review](../../docs/sessions/2026-12-10_architect-review-task-0136.md).

create_webapp_app(settings=..., limits=Limits(webapp_bulk_max_ids=1))
сохраняет active Limits в WEBAPP_LIMITS, но bulk_actions использует global
get_limits(). Независимый HTTP repro на standalone и mounted factories:
global cap200, active cap1, POST delete с ids[1,2] →200/processed0 и business
session; требуется413batch_too_large до business query/write. Обратное
различие caps также не должно ошибочно отклонять допустимый batch.

- Читать active Limits через request.config_dict/WEBAPP_LIMITS по общему
  механизму; global fallback только при отсутствии app config.
- HTTP regressions обоих направлений различия active/global cap на обоих
  entry forms, с Limits, переданным именно public factory limits=, и
  проверкой отсутствия business session/audit при413. Обычные env/default,
  raw cap до dedup, empty/actual count/rollback/ownership guards сохранить.
  Нынешний cap test подменяет global getter после создания app и маскирует
  дефект; fixture должна задавать настоящий active app Limits. При изменении
  request fixture не заменять эту проверку неограниченным MagicMock.
- Продолжать ту же ветку/PR, не создавать новый claim/PR: интегрировать main
  обычным merge, CLI status in_review → claimed, исправление и новый session,
  полный зелёный code CI → submit → отдельный status commit → CI его SHA.
  Повторное review архитектором; самостоятельного merge/deploy нет.
- Остальной scope неизменен. TASK-0139 и дальнейшие задачи не назначены.
