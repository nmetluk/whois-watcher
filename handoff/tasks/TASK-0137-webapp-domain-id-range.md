---
id: TASK-0137
title: WebApp: единая валидация диапазона domain ID
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134, TASK-0135]
branch: task/0137-webapp-domain-id-range
owner: codex
session: docs/sessions/2026-12-10_task-0137-domain-id-range.md
pr: https://github.com/nmetluk/whois-watcher/pull/88
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/87
validated_head_sha: 85648b1e1f87181b473b1b3d3e83297364b5693f
merge_commit: 1d7d6f92c239921f8a47bf3d8e972ebcff4ba693
---

# TASK-0137 — WebApp: единая валидация диапазона domain ID

**Severity:** medium. **Основание:** [F03 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

Legacy GET/DELETE /domain/{id} вызывают int(), но не проверяют bigint
диапазон и обращаются к ORM прямо в handler. В отличие от settings/groups,
ID=9223372036854775808 приводит к asyncpg bind failure и HTTP 500.

Использовать общий valid_id/scoped repository для всех domain ID paths;
контролируемый 400/404 до SQL для невалидного диапазона. Сохранить отсутствие
различий foreign/missing и существующие DTO; raw SQL из handlers убрать.

## Проверки и DoD

GET/DELETE/settings/toggle/groups/bulk: ноль, bigint границы, больше max,
malformed типы и собственный/чужой/missing ID. Ordinary HTTP tests на обоих
entry paths; настоящий PostgreSQL для bind range и committed deletion.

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

Назначение — [Issue #87](https://github.com/nmetluk/whois-watcher/issues/87).

TASK-0135 принят в PR #86: fixed runtime и shared RequestKey — новая baseline.
Это следующее единственное назначение после135, новый clean main/claim,
ветка `task/0137-webapp-domain-id-range`, один новый PR. Не продолжать ветку
зависимостей; locked graph и временный override/TASK-0143 сохранить.

### Входной контракт и scope

Один shared parser/validator для domain ID: URL path после decoding — ASCII
decimal,1..19 знаков и значение1..2^63-1; без знака/float/Unicode-цифр. Проверка
формата/длины до int(), затем общий valid_id; не делать SQL bind заведомо
невалидного ID. Неверный path domain ID →404, как отсутствующий; допустимый
чужой/missing тоже404, без различия существования. У действующих endpoints
сохранить прежние JSON error shape и все корректные response DTO/статусы.
Auth остаётся обязательной; lookup auth user до бизнес-валидации допустим,
но domain/cache SQL на неверном ID не выполняется.

Охватить GET/DELETE domain, GET/POST/PATCH settings, toggle и domain/group
membership routes. Проверить domain_id и нужные вложенные IDs, сохранить
ownership обоих концов связи и unknown/foreign equivalence. Repository guards
get_by_id/update/remove_by_id должны отвергать invalid ID, в том числе bool,
без SQL; типизацию внутренних callers не использовать вместо runtime guard.
Grep всех callers перед изменением сигнатур, внутренние моки spec/autospec.

Для JSON `bulk.ids` сейчас нужна только согласованная domain-ID проверка:
object/list и positive int, без bool/float/string coercion, без молчаливого
пропуска плохих элементов; invalid →400 до business SQL. Остальной полный
bulk action/schema/cap/count/transaction/error redesign остаётся TASK-0136.
Не исправлять processed=0 fallback в этом PR и не объявлять F02 закрытым.
Валидные existing bulk calls сохраняются, чужие valid IDs не дают доступа.

Legacy GET detail/DELETE используют прямой select в handler; перенести domain
lookup/deletion и оставшийся tracked-subdomain membership SQL из этих handlers
в существующие scoped repositories/небольшой service слой. Переиспользовать
get_by_id/remove_by_id/bulk_existing_for_user где подходит; не создавать новый
ORM путь в handler. Сохранить shape/caches/groups/rawWhoisSample/subdomains
и positive real IDs, WHOIS parent vs SSL/DNS/email original routing. Новых
сетевых lookup/схемы/таблиц не вводить. Остальной bulk SQL — следующая0136.

DELETE успешен только после фактического удаления/commit; повторный/чужой/
missing404, error не маскируется ok. FK cascade членства своей записи сохранить,
чужой tracked того же домена, Wishlist и shared WHOIS cache не удалять.
Не менять garbage-collection/queue/notifications semantics в этой задаче.

### Проверки и обратная передача

- Unit/HTTP настоящих factory standalone и mounted root/subapp:0, MAX,
  MAX+1,19/20-digit/длинный обычный invalid ID, non-ASCII digits, отрицательные/
  дробные/sign paths; invalid до domain/cache repo query. Valid own/foreign/
  missing, auth и прежние JSON/DTO. JSON bulk bool/float/строки/invalid IDs,
  разные entries, без DB side effects на отказе; не смешивать F02 count fix.
- PostgreSQL commit→новый AsyncSession: bigint bind больше не даёт500,
  max valid и usual owned lookup/deletion, repeat/foreign/missing, nested
  ownership/FK membership cascade, сохранение чужого tracked/Wishlist/cache.
  Direct repository calls invalid int/bool не выполняют SQL. Fixtures реальные
  ORM или autospec; callbacks/бот callers DomainRepository не теряют контракт.
- Сохранить typed RequestKey без старых строк, first signed strict-warnings
  gates/3.11+3.12 transport/FSM/ARQ regressions и все0104–0110 guards. Текущий
  frozen lock/Node lock/workflows/VDS/icon assets/auth/HMAC/TTL/CORS не менять.
- Ruff/Black/mypy, релевантные unit/integration, полный PostgreSQL/Redis CI,
  frontend tests/build, handoff validate; новый session с доказательством
  исходного500 и результата исправления. Только обычные synthetic локальные
  тесты; production/external/нагрузочные сценарии не поручены.
- Зелёный CI кода →submit→отдельный status commit→все checks конечного SHA→
  архитектурное review. Самостоятельного merge/deploy и следующих задач нет.
