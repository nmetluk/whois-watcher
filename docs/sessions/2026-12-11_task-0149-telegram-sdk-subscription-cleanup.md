# TASK-0149 — owned Telegram SDK subscriptions

## Основание и baseline

[Task](../../handoff/tasks/TASK-0149-telegram-sdk-subscription-cleanup.md),
[Issue109](https://github.com/nmetluk/whois-watcher/issues/109).
Отдельный clone `/tmp/ww-task-0149-executor` от main
`bae84300dfe4f30fae6d81bd15ca85352af1cf0f`; CLI claim/hooks/frozen dependencies,
claim commit `203aa66` опубликован. Старые/чужие checkout сохранены.
[Primary Telegram SDK contract](https://core.telegram.org/bots/webapps#initializing-mini-apps):
onEvent/offEvent и BackButton.onClick/offClick работают с callback identity.
Документация прочитана; Telegram network/probes не выполнялись.

Сначала regression на исходном коде: настоящий App под StrictMode с локальным
SDK double, живыми Set callbacks и реальным frontend fetch/DTO boundary.
Корректные synthetic settings/groups/portfolio ответы, настоящие локали.
Три cases упали именно на lifecycle assertions: themes2 вместо1 после mount;
BackButton1 вместо0 после native back в RU/EN. Это подтверждает соседний
BackButton defect в уже разрешённом scope, не новое расширение задачи.
Ранняя настройка test fixture требовала исправить groups wire shape; итоговый
red-run повторён с корректным groups contract, без unrelated fetch failures.

## Изменение

syncTheme возвращает idempotent disposer; App effect возвращает его React.
Initial apply и themeChanged сохранены. Cleanup деактивирует собственный
callback до offEvent, захватывая исходный SDK instance и точную callback.
Отсутствующий/частичный SDK даёт безопасный cleanup; unsupported on/off methods
не ломают browser fallback. При отсутствии/ошибке offEvent физическое удаление
невозможно: callback остаётся в SDK, но перестаёт менять setter/DOM.

setupBackButton аналогично возвращает disposer в App effect, захватывая
конкретный BackButton instance. Отдельная wrapper callback принадлежит effect:
cleanup снимает только её, деактивирует старые события и скрывает принадлежащую
этому effect кнопку. Show/hide/back callback replacement/stack semantics
сохранены. Чужие handlers и новый global SDK instance не затрагиваются.
Добавлены узкие типы только для затронутых методов; legacy any bridge и
MainButton flows не переписывались.

## Проверки и evidence

Frozen npm ci с прежним lockfile, локальный Node22.24.0/npm10.9.9.
После fix все12 новых cases и380 прежних frontend tests проходят: **392 passed**.

- Настоящий App/StrictMode: ровно1 theme subscription,0 после unmount,
  remount/theme switch и stale callback после cleanup без DOM mutation.
- Actual fetch/DTO/settings/groups + App/native back/add/menu/domain/card/tab,
  RU/EN; повторные переходы, show/hide/unmount и старые события не меняют
  navigation после возврата/смены вкладки.
- React effect harness: setter/back callback replacement, StrictMode cleanup,
  живые Sets/event delivery без stale setter/back calls.
- Исходный SDK/callback identity, foreign handlers, global SDK replacement,
  double cleanup и сохранение receiver при on/off methods.
- Absent/partial/no-off/throwing-off/throwing-on SDK: cleanup безопасен,
  оставшиеся физически callbacks деактивированы; невозможное удаление не
  заявляется выполненным.
- npm run lint (--max-warnings=0), npm test, tsc/build/icon check прошли.
  Rules/severity/full source+test scope не менялись.
- Ruff/Black/mypy/all-files hooks/handoff/links/diff и full current-head
  PostgreSQL/Redis/backend/frontend CI evidence публикуется в PR/Issue.

## Границы и передача

Product diff только SDK bridge и2 effects в App; narrow tests/session/свой
TASK/INDEX. Backend/auth/rate/DTO/schema/migrations/outbox/worker/workflows/VDS/
forks/locks/override/cap/engines/browser target/runtime React/fonts/icons/assets
не менялись. Полный PostgreSQL/Redis выполняется существующим CI; локально
новые PG/Redis сервисы не запускались. Tests — ordinary synthetic/jsdom,
не mobile Telegram smoke и не production/browser renderer проверка.
Production/пользовательские данные/external/load/Telegram network/deploy нет.

Архитектурных вопросов нет. A146-02 open до приёмки/merge архитектором.
Conditional143/147 и следующие задачи не начаты. После green code CI:
non-draft/CLI submit, отдельный status commit, полный final-SHA CI и review.
validated_head_sha остаётся на code head. Самостоятельно merge/done/deploy нет.

## Code CI и submit

[PR110](https://github.com/nmetluk/whois-watcher/pull/110), code SHA
`a9df16411ed697a5bd310cd767b1a8f4b6ea51e1`:
[full CI48668227543](https://github.com/nmetluk/whois-watcher/actions/runs/48668227543)
SUCCESS:2140 backend (352.76s),392 frontend, PG/Redis/migrations,
Ruff/Black/mypy/lint0/types/build/icons. Actual CI Node22.23.5/npm10.9.9.
[Handoff48668227593](https://github.com/nmetluk/whois-watcher/actions/runs/48668227593)
SUCCESS. Все3 required checks exact code SHA зелёные.

PR переведён в ready после code CI; CLI submit проверил code SHA и записал
in_review/PR/session/validated_head_sha. Следующий коммит только status/evidence;
его полный final-head CI проверяется отдельно, повторный submit ради status SHA
не выполняется. Итоговый exact final SHA и ссылки CI публикуются в Issue109/PR
до передачи архитектору, без дополнительного product изменения.

Архитектор также подтвердил зелёный baseline main bae8430: CI48666966110,
2140backend/380frontend, Handoff48666966082, все3checks SUCCESS. Это baseline,
не заменяющий текущий code/final CI.
