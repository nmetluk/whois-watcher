# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0136 — фактические bulk counts и атомарность](tasks/TASK-0136-webapp-bulk-actual-count.md)**,
[Issue #89](https://github.com/nmetluk/whois-watcher/issues/89).
TASK-0137 принят. TASK-0136 возвращена после review в существующий
[PR #90](https://github.com/nmetluk/whois-watcher/pull/90), ветка
`task/0136-webapp-bulk-actual-count`. Новый claim/ветку/PR не создавать;
интегрировать актуальный main обычным merge, перейти in_review → claimed
через CLI. Предыдущие ветки и чужие checkout сохранить.

Исправить один P2: bulk handler игнорирует Limits, переданный public app
factory, и читает global get_limits(). При active cap1/global200 запрос
из двух ID получает200 и открывает business session вместо413. Использовать
WEBAPP_LIMITS через request.config_dict; HTTP regressions обоих направлений
различия active/global cap на standalone/mounted entry forms, без business
session/audit при413. Полный review и требования — в TASK-0136 и
[review](https://github.com/nmetluk/whois-watcher/pull/90#pullrequestreview-6278470511).
TASK-0139 и следующие задачи пока не назначаются.

POST /bulk получает строгий payload/action/ID/group контракт, raw cap200,
dedup и явный empty no-op. Processed считает фактические scoped изменения,
без zero fallback/foreign leaks; batch repository queries, одна business
transaction и rollback/контролируемый отказ при DB error. Success audit после
commit, typed bulk helper/response validation без нового экрана. Полный scope/
statuses/тесты — в task, этот абзац их не заменяет. Сохранить single group
attach/detach semantics и caches/Wishlist/foreign/FK invariants.

Lock/override/RequestKey/ID и все0104–0110/auth/transport/FSM/ARQ guards
сохраняются. Только обычные synthetic локальные tests. Production/schema/
миграции/deploy/workflows/VDS/Node lock/auth policy не меняются.
Новый session + submit + CI конечного SHA на review. Самостоятельного merge/
deploy и следующих задач нет.

## Очередь после текущей приёмки

Предварительно: 0139→0142→0138→0140→0141→0144, каждое назначение отдельно.
TASK-0143 — снятие metadata exception по условиям upstream; не скрывать.
F01/F03 закрыты в коде main; F02/F04–F08 остаются open. TASK-0144 отдельно
сохраняет Python dev-only advisories, решения F04/F08 в TASK-0138/0142.
Старый план 19 рекомендаций/TASK-0111…0131 и общий audit0129 сохранены.
Fix-then-go не означает production-ready: release/backup gate остаётся,
production текущими merge не обновлялся.

## Завершено

- TASK-0137: [PR #88](https://github.com/nmetluk/whois-watcher/pull/88), merge
  `1d7d6f92c239921f8a47bf3d8e972ebcff4ba693`. F03 закрыт в коде main:
  ID parser/guards, scoped detail/delete, committed deletion/ownership.
  Exact-head CI1891 backend +146 frontend зелёный. F02 bulk count не менялся.

- TASK-0135: [PR #86](https://github.com/nmetluk/whois-watcher/pull/86), merge
  `f6ea519cbd4538fa77df93556ea10bee298a61a8`. F01 устранён в main runtime:
  audit0known records, совместимость/RequestKey gate приняты. Exact-head
  CI1865 backend +146 frontend зелёный. Metadata exception остаётся явным,
  TASK-0143 open; dev-only residuals — TASK-0144, production не обновлялся.

- TASK-0134: [PR #84](https://github.com/nmetluk/whois-watcher/pull/84), merge
  `4de7754767fcf2b60b68be77e601daa3e30b180b`. Аудит принят как fix-then-go:
  F01 high, F02–F05/F08 medium, F06/F07 low; findings ещё не исправлены.
  1857 backend +146 frontend exact-head CI зелёные; product tree не менялся.

- TASK-0110: [PR #82](https://github.com/nmetluk/whois-watcher/pull/82), merge
  `582f824f95bb5a290d76e678baf94961e8cbe259`. Агрегаты/статистика и read
  сценарии приняты; 1857 backend + 146 frontend, пять PostgreSQL tests зелёные.

- TASK-0109: [PR #80](https://github.com/nmetluk/whois-watcher/pull/80), merge
  `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`. Пагинация/поиск приняты;
  1757 backend + 114 frontend, PostgreSQL health/50k/parent routing зелёные.

- TASK-0108: [PR #78](https://github.com/nmetluk/whois-watcher/pull/78), merge
  `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`. CSV P2 исправлен и принят;
  1695 backend + 107 frontend, пять PostgreSQL separator regressions зелёные.
- TASK-0107: [PR #76](https://github.com/nmetluk/whois-watcher/pull/76), merge
  `5d0edf3394829ea38702716f8612cfe9ab92918f`. Оба P2 исправлены и приняты;
  1601 backend + 94 frontend, PostgreSQL DENIC/rollback/cleanup зелёные.
- TASK-0106: [PR #74](https://github.com/nmetluk/whois-watcher/pull/74), merge
  `f7a0670d374e537e91a1e09fd3744cf795f4a2cc`. Группы приняты;
  1512 backend + 78 frontend, PostgreSQL ownership/cascade/filter зелёные.
- TASK-0105: [PR #72](https://github.com/nmetluk/whois-watcher/pull/72), merge
  `a424d873525f3ef0cb564137204ca6ed03688a5f`. Настройки приняты;
  1443 backend + 64 frontend в CI, PostgreSQL round-trip/ownership зелёные.
- TASK-0104: [PR #66](https://github.com/nmetluk/whois-watcher/pull/66), merge
  `89807bbca245b6896a646c1da3c33830ccb43203`. Добавление домена принято;
  1298 backend + 16 frontend в CI, три VDS smoke зелёные.
- TASK-0133: [PR #69](https://github.com/nmetluk/whois-watcher/pull/69), merge
  `99afc37fc8014e8bdbc937d2f75e5d17472ac2b6`. Проверяемый handoff принят.
- Все done подтверждены новым CLI через GitHub. Production этими merge
  не обновлялся; настоящий мобильный Telegram smoke не заявляется.

## Архитектору

Принять TASK-0136 по фактическим committed counts/rollback/ownership и
payload/cap/client contracts на точном CI. Затем следующее отдельное
назначение. Не терять TASK-0143/0144; перед TASK-0138 конкретный ADR/schema
остаётся на review. После полного service-core/release — общий TASK-0129.
