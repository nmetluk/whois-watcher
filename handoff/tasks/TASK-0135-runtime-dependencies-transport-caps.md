---
id: TASK-0135
title: Runtime dependencies: security refresh и transport review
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

# TASK-0135 — Runtime dependencies: security refresh и transport review

**Severity:** high. **Основание:** [F01 в аудите](../audits/AUDIT-2026-12-10-webapp-0104-0110.md).

## Контекст и scope

Обновить совместимый Python runtime lock после triage текущих advisories;
защитить штатные transport limits, сохранив auth/CORS/TTL. uv.lock фиксирует
уязвимый aiohttp 3.12.15; первичные GHSA-6mq8-rvhq-8wgg и
GHSA-24c4-3p7v-29cm применимы к серверу и BodyPartReader.read_chunk.
Это подтверждённое version/call-path evidence; exploitation не проверялся.

Scope: pyproject/uv.lock, startup aiohttp и bounded upload при необходимости,
соответствующие regression tests. Проверить все runtime advisory packages
из audit отдельно от dev/build graph; не обновлять лишь aiohttp до первого
исторического patched version. Сохранить матрицу advisory/affected/fixed/
reachable/unresolved и объяснить игнорируемые записи. Node tooling graph
также triage, если включается в security refresh; не считать static dist
Vite dev-server. Не выполнять нагрузочные/эксплуатационные демонстрации.

## Проверки и DoD

Обычные auth/root/subapp/upload/parser tests с небольшими synthetic данными;
совместимость aiogram/whoisit/X509/DNS; актуальный pip-audit и npm audit с
разделением runtime/build/dev. Advisory applicability подтверждать первичными
ссылками и кодом. Полный PostgreSQL/Redis CI, тесты/formats/types/build.

- Зелёные Ruff/Black/mypy, релевантные backend/frontend tests/build и полный
  PostgreSQL/Redis CI точного head; handoff validate и отдельный session.
- Сохранены принятые 0104–0110/auth/ownership/PSL/CSV контракты.
- Один task/branch/PR; claim только после назначения архитектором и свежего
  main. Новые задачи остаются open, аудит их не реализует.
- Миграция сейчас не назначена. Если решение требует схемы — сначала ADR/
  согласование, затем миграция от актуального head и PostgreSQL round-trip.
- Production/deploy не входит; любые будущие deploy/migration требуют свежего
  проверенного ручного бекапа. Секреты/production данные в git не включать.
