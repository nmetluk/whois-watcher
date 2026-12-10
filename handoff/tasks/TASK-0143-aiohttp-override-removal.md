---
id: TASK-0143
title: Remove temporary aiohttp override after upstream compatibility
status: open
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0135]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-10
---

# TASK-0143 — Снять временный aiohttp override после upstream compatibility

## Основание и статус

Open follow-up, постановка явно разрешена архитектором в TASK-0135.
Не назначена к исполнению и не claim в текущем PR. Зависимость TASK-0135;
пересмотреть при следующем dependency refresh и перед будущим release.

Решения: [resolver](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580174098),
[RequestKey adaptation](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580459104).
Baseline aiogram[redis]3.22.0 требует aiohttp>=3.9,<3.13 и Redis<5.3;
ARQ0.28.0 требует Redis<6. Исправленный transport в TASK-0135 допускается
через единственный явный root override aiohttp>=3.14.5,<3.15. Более новый
aiogram, допускающий aiohttp3.14, требует Redis>=6.2: опубликованный graph
с сохранённым extra сейчас не разрешается. Это известное metadata исключение,
не upstream-supported graph. Все другие constraints должны соблюдаться.

## Условие снятия

1. Заново проверить первичные advisories/release metadata и существующий lock.
   Найти опубликованный совместимый aiogram/ARQ/Redis/aiohttp graph с теми же
   security fixes или более новыми. Не понижать aiohttp в affected ranges.
2. Убрать только override и ненужные временные framework pins после успешного
   обычного resolver; frozen install и dependency metadata checker должны
   проходить без исключений. Не скрывать mismatches и не править installed
   metadata/wheels. Redis major/ARQ migration требует отдельного решения
   архитектора до реализации; задача сама его не разрешает.
3. Повторить gates TASK-0135 на Python3.11/3.12: localhost настоящий
   AiohttpSession/Bot/getMe/sendMessage/малый file multipart/errors/close,
   inbound webhook/root/subapp/DI, первые signed requests/401/settings/language
   со strict warnings в свежем процессе, реальный RedisStorage/FSM/TTL/isolation
   и ARQ pool/Job/None/worker/result/shutdown. Сохранить общие RequestKey
   экземпляры и все принятые auth/CORS/TTL/upload/PSL/DNS/X509/CSV guards.
4. Runtime/dev/build triage, полный PostgreSQL/Redis CI, frontend tests/build,
   Ruff/Black/mypy/handoff. Session, один task/branch/PR, submit и CI конечного
   статуса, архитектурное review. До этого metadata exception остаётся явным.

Production/deploy, exploitation/load/external probes, новые схемы или API
policy не поручены. TASK-0135 не claim и не реализует эту follow-up задачу.
