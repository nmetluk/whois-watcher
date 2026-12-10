---
id: TASK-0147
title: Remove pytest <9.2 AnyIO compatibility cap
status: open
milestone: webapp-audit-followup
adr: ""
area: infra
depends_on: [TASK-0144]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0147 — conditional pytest/AnyIO compatibility cap cleanup

## Основание и статус

TASK-0144 принял patched pytest9.1.1 с bound<9.2, сохранив runtime AnyIO4.14.2.
[Upstream issue1271](https://github.com/agronholm/anyio/issues/1271) и ordinary
strict startup показали private CallSpec2 import warning при9.2. Suppressions,
plugin disable или runtime graph upgrade в dev task не применялись. Это
compatibility debt, не unresolved pytest tmpdir security record: выбранная
9.1.1 выше security floor9.0.3. Источники/evidence в session0144.

Task сейчас **open/unassigned/conditional**, claim/fixes не назначены. Текущее
назначение —145, затем audit146. Эта задача не блокирует audit146 и не означает
разрешение автоматического runtime dependency update. Known aiohttp143 отдельно.

## При будущем назначении

Fresh primary AnyIO/pytest releases/metadata и resolver proof совместимой
поддерживаемой пары, сохраняющей Python3.11/3.12/strict warnings/plugin autoload.
Если actual runtime уже совместим, не менять его без необходимости. Если нужны
AnyIO/shared runtime pins/typing dependencies, сначала конкретный bounded plan
и архитекторский gate до изменения этого graph; не silent workaround override.

После назначения — одна ветка task/0147-pytest-anyio-compatibility-cap/один PR,
снять/расширить cap только после frozen/metadata/first signed strict-warnings/
полного PG+Redis suites на3.11/3.12/transport/FSM/ARQ/outbox/import/auth/rate/
ownership/handoff и current frontend lint0/test/build/CI. Security inventories
и known143 mismatch отражать честно, новых ошибок/ignores не скрывать.

Не отключать warnings/plugins/tests и не повышать Python minimum/менять product
или schema ради снятия cap. Primary/source/ordinary bounded synthetic tests,
без production/внешних/нагрузочных/Telegram-network probes/PoC/deploy.
Session/before-after matrix/PR/Issue/code+status final CI→review, не self-merge/
done и не следующие задачи. Все факты/решения — в GitHub.
