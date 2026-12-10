---
id: TASK-0138
title: WebApp: согласовать DB и queue commit boundary
status: open
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0134]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0138 — WebApp: согласовать DB и queue commit boundary

**Severity:** medium. **Основание:** [F04 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

DomainService и WebAppWishlistService ставят check_domain в Redis до
выхода get_session(), который коммитит после yield. В import из двух записей
первый enqueue успешен, второй падает: DB rollback происходит, уже состоявшийся
Redis side effect не отменяется. Рабочая гонка/ложная доставка не доказаны.

Сначала согласовать с архитектором гарантию DB↔queue/recovery (ADR при новой
схеме). TASK-0107 исключал новый outbox; аудит не назначает его молча.
Простой перенос enqueue после commit без recovery нарушает прежний rollback
контракт при queue failure. Решение должно охватить add/import/Wishlist и
повторный запуск, сохраняя canonical parent, idempotency и обычный ARQ None.

## Проверки и DoD

Реальные PostgreSQL+Redis: enqueue/commit ordering, DB commit failure,
queue failure после первого успешного enqueue, retry/dedup и recovery
согласованного механизма. Обычные deterministic regression tests; worker
не должен зависеть от незакоммиченных rows. Сверить всех callers.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.


## Архитектурное решение по гарантии — 2026-12-10

F04 принят как порядок вызовов до commit и потенциальный DB↔queue gap по коду.
Обычный mock enqueue=None означает допустимую дедупликацию ARQ; он не доказывает
созданную Redis job. Реальные race/crash/recovery должны проверяться отдельно.
Это уточнение доказательства не устраняет проблему общей atomicity двух систем.

Целевая гарантия — **durable intent + eventual at-least-once**, без обещания
exactly-once между PostgreSQL и Redis. Намерение check_domain фиксируется в той
же DB транзакции, что add/import/Wishlist; публикация только после commit,
с идемпотентной идентичностью и восстановлением после restart/Redis failure.
При DB rollback нет committed intent и publisher не публикует его. Внешние
задания не должны требовать незакоммиченные rows. Все callers DomainService/
Wishlist и canonical registrable parent должны быть перечислены в ADR.

Для реализации разрешено **спроектировать transactional outbox** отдельным
ADR внутри этой задачи; конкретная таблица/state/dedup/leases/retention,
publisher/cron/startup recovery и migration рассматриваются архитектором
в Issue/PR до реализации первой миграции. Это не history/events TASK-0111:
не хранить WHOIS snapshots/контакты/notes, не объединять subsystem redesign.
Прежний запрет outbox в scope TASK-0107 этим разрешением на проектирование
не распространяется на TASK-0138. Действующая схема/код сейчас не меняются.

API контракт меняется явно при реализации: после durable commit Redis
unavailable у publisher не означает rollback или «ничего не добавлено»;
сохранённый домен подтверждён как pending, intent будет повторён. DB/validation
failure сохраняет atomic import rollback. Misconfigured missing queue/required
DI — отказ до business write. Честно описать состояния/ответы UI и бота,
совместимость added/added_pending/already_tracked и Wishlist, не отправлять
ложный 503 после уже сохранённого добавления. Не переносить enqueue после
commit без durable recovery и не использовать удаление уже принятых jobs
как распределённый rollback. Stable job ID не заменяет DB intent/recovery.

Обычные deterministic PostgreSQL+Redis tests: реальная принятая Job и
отдельно None/dedup, commit failure, rollback batch, queue failure, restart
publisher, crash между publish/mark, повторная доставка/consumer idempotency.
Использовать управляемые barriers/короткие таймауты вместо timing races.
Новые production миграции/деплой не поручены. TASK-0138 пока open и не
назначен; сначала TASK-0135 и предыдущие решения очереди из ACTIVE/STATE.
