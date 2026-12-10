---
id: TASK-0149
title: Telegram SDK: cleanup theme и BackButton subscriptions
status: done
milestone: webapp-audit-followup
adr: ""
area: code
depends_on: [TASK-0141, TASK-0146, TASK-0148]
branch: task/0149-telegram-sdk-subscription-cleanup
owner: codex
session: docs/sessions/2026-12-11_task-0149-telegram-sdk-subscription-cleanup.md
pr: https://github.com/nmetluk/whois-watcher/pull/110
created: 2026-12-11
issue: https://github.com/nmetluk/whois-watcher/issues/109
validated_head_sha: a9df16411ed697a5bd310cd767b1a8f4b6ea51e1
merge_commit: 410f2ec9fd2a7e4a63bc8d41ae88f74fa897730f
---

# TASK-0149 — lifecycle подписок Telegram SDK

## Основание и статус

Создана после приёмки audit TASK-0146 / PR #106, merge
`b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`.
[A146-02 low](../audits/AUDIT-2026-12-11-webapp-remediation.md#a146-02--theme-listener-переживает-react-cleanup-low)
подтверждён архитектором: настоящий App StrictMode с локальным SDK double
оставляет2 theme callbacks после mount вместо1 и2 после unmount вместо0.
2026-12-11 назначена после приёмки TASK-0148 / PR #108, merge
`105dcc454fd00c8f8707e88ecaba50e2adaccc27`: [Issue #109](https://github.com/nmetluk/whois-watcher/issues/109).
Единственное назначение — эта задача. Clean отдельная копия от свежего main,
frozen dependencies/hooks/CLI claim --owner codex; одна ветка/PR по контракту.
Прежние/чужие checkout сохранить, другие задачи не брать. Это не новый
подтверждённый BackButton finding: его lifecycle проверяется рядом в этой задаче.

## Цель и разрешённый scope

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
  методов допустимы, полная миграция legacy any bridge не нужна. Disposer
  захватывает тот SDK instance и callback, на которых подписка была создана;
  замена global Telegram не должна снимать чужие handlers с нового instance.
  При доступном off-method физически снимается своя подписка; при частичном
  SDK без off-method cleanup не бросает исключение и деактивирует собственный
  callback, не заявляя невозможное физическое удаление. Обычные события после
  cleanup не меняют DOM/state/navigation. MainButton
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

Одна ветка `task/0149-telegram-sdk-subscription-cleanup`, один PR, свой
session/task/INDEX. Frontend SDK bridge/effect и meaningful tests; runtime
React/fonts/icons/lockfiles/engines/browser target/DTO/auth/rate/backend/schema/
миграции/outbox/workflows/VDS/forks policy не менять. Production/deploy/external/
нагрузочные/Telegram-network проверки не назначены. Не смешивать с product theme
redesign или устранением всех legacy any. Conditional143/147 остаются отдельно.

Clean current main/hooks/frozen dependencies/CLI claim,
полные frontend gates + backend/PG/Redis current-head CI → CLI submit → status
commit → final-SHA CI → review; не self-merge/done/deploy/следующая задача.
A146-02 open до приёмки/merge. Общий0129/план19рекомендаций и future verified
backup gate сохранены. Сейчас исполнителю поручена только0149; A146-01 закрыт
в коде main через0148. A146-02 остаётся open до приёмки этой задачи. Существенный
новый дефект/расширение scope сначала точным вопросом с evidence в Issue109.
