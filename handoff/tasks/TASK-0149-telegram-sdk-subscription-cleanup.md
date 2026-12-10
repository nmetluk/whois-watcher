---
id: TASK-0149
title: Telegram SDK: cleanup theme и BackButton subscriptions
status: open
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0141, TASK-0146]
branch: ""
owner: ""
session: ""
pr: ""
created: 2026-12-11
---

# TASK-0149 — lifecycle подписок Telegram SDK

## Основание и статус

Создана после приёмки audit TASK-0146 / PR #106, merge
`b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`.
[A146-02 low](../audits/AUDIT-2026-12-11-webapp-remediation.md#a146-02--theme-listener-переживает-react-cleanup-low)
подтверждён архитектором: настоящий App StrictMode с локальным SDK double
оставляет2 theme callbacks после mount вместо1 и2 после unmount вместо0.
**Open/unassigned, claim/реализация пока не назначены.** Сначала приёмка0148;
архитектор публикует отдельное назначение/Issue. Это не новый подтверждённый
BackButton finding: его lifecycle проверяется рядом при будущем исправлении.

## Цель и scope будущего назначения

- syncTheme в webapp/src/lib/telegram.ts возвращает cleanup, снимающий именно
  зарегистрированный themeChanged callback через SDK offEvent. App effect
  возвращает этот cleanup; initial apply и themeChanged продолжают работать.
- Проверить setupBackButton/back effect: по официальному SDK onClick/offClick
  составляют пару. Подписка/видимость принадлежат конкретному effect; при
  замене callback/show/cleanup/unmount снимается прежний callback, не чужие
  обработчики. Если source и ordinary regression подтверждают аналогичную
  утечку, исправить её в этой же lifecycle задаче. Не менять навигацию/stack.
- Optional/недоступный SDK и optional off methods не ломают browser fallback;
  безопасный cleanup можно вызвать повторно. Узкие типы поддерживаемых
  методов допустимы, полная миграция legacy any bridge не нужна. MainButton
  продуктом не используется; не добавлять новые native button flows.

## Проверки

Настоящий App, StrictMode, Set callbacks с identity tracking, on/offEvent и
BackButton on/offClick doubles без Telegram network. После mount одна актуальная
подписка, после unmount ни одной; remount/theme switch/setter delivery по одному,
после cleanup событий старому setter/callback нет. Навигация domain/back/tab,
show/hide, callback replacement, отсутствие/частичный SDK и повторный cleanup.
Не ограничиваться числом вызовов mock: проверить живой Set и event delivery.
Сначала regression A146-02, затем зелёный; все прежние380+ frontend tests,
lint0/full scope/rules/tsc/build/icon/state/late/unmount/pending/query/File/scroll/
manual retry guards сохраняются. Реальный mobile smoke без выполнения не заявлять.
Официальный контракт: https://core.telegram.org/bots/webapps#initializing-mini-apps .

## Границы и ожидаемая сдача

Одна будущая ветка `task/0149-telegram-sdk-subscription-cleanup`, один PR, свой
session/task/INDEX. Frontend SDK bridge/effect и meaningful tests; runtime
React/fonts/icons/lockfiles/engines/browser target/DTO/auth/rate/backend/schema/
миграции/outbox/workflows/VDS/forks policy не менять. Production/deploy/external/
нагрузочные/Telegram-network проверки не назначены. Не смешивать с product theme
redesign или устранением всех legacy any. Conditional143/147 остаются отдельно.

После назначения: clean current main/hooks/frozen dependencies/CLI claim,
полные frontend gates + backend/PG/Redis current-head CI → CLI submit → status
commit → final-SHA CI → review; не self-merge/done/deploy/следующая задача.
A146-02 open до приёмки/merge. Общий0129/план19рекомендаций и future verified
backup gate сохранены. Сейчас исполнителю поручена только0148.
