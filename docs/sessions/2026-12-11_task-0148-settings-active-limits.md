# TASK-0148 — active app Limits в settings

## Основание и изменение

Работа из отдельного clone `/tmp/ww-task-0148-executor` от main
`ac07874f12196a6f59b9e3f55f0f69d721436e42`; claim опубликован в `a7b7ac0`.
[Задача](../../handoff/tasks/TASK-0148-settings-active-limits.md),
[Issue #107](https://github.com/nmetluk/whois-watcher/issues/107).
Предыдущие и чужие checkout сохранены.

Сначала HTTP regression: при active max3/global100 все шесть signed случаев
(user PATCH/POST и domain PATCH × standalone/mounted public factories)
получили200 вместо400, DTO показывал100. До исправления: 6 failed,
147 deselected. Active Limits переданы через `limits=` до создания app;
противоположный global getter установлен после factory только как контроль
ошибочного источника, не как policy приложения.

Общий `_settings_operation` теперь лениво получает WEBAPP_LIMITS через
request.config_dict и обращается к get_limits только при отсутствии конфига.
Один объект передаётся существующему WebAppSettingsService для всех операций.
Policy/service/JSON/auth/admission не менялись. Product diff: 4 добавленных
строки и замена аргумента конструктора.

## Проверки

Добавлено17 параметризованных HTTP cases; существующая fixture теперь явно
задаёт active Limits вместо маскирующего global-only monkeypatch.

- Настоящие standalone и mounted public factories, signed initData и реальный
  admission middleware с typed admitted-limiter DI, ORM User/UserDomain и
  spec/autospec repository/session boundaries.
- Active3/global100: reject4 без update/toggle/audit; допустимые1 и3;
  GET/response DTO max3. Сохранённое значение7/8 выше нового max остаётся
  честным в GET и не переписывается.
- Active100/global3:4 и100 принимаются, сохраняются и читаются с DTO max100.
- Raising global getter после factory не вызывается ни одной active операцией.
  Отдельный app без WEBAPP_LIMITS подтверждает ленивый global fallback.
- Null/effective inheritance, false/omitted, legacy aliases/toggle, saved EN,
  atomic rejected patch, scoped missing/foreign IDs и отсутствие business
  session/settings reads/writes/audit при401/429/503 сохранены.
- Frozen Python3.12.13 и3.11.15, strict warnings: settings/auth/domain IDs/bulk,
  **205 passed на каждой версии** (15.09s/21.48s).
- Mutation временно возвращает eager `.get(WEBAPP_LIMITS, get_limits())`
  только в settings: оба raising-getter public-factory cases должны упасть;
  mutation восстановлена, эти два cases повторно проходят. Mutation не
  коммитится.
- Ruff, Black, mypy, all-files pre-commit, handoff validation и diff проверяются
  на конечном коде; full code/final-head CI evidence публикуется в PR/Issue.

## Границы и передача

Локальные HTTP tests используют synthetic ORM/autospec и typed admission DI,
а не реальный локальный PostgreSQL/Redis. Настоящие PG/Redis/migrations и весь
backend/frontend lint0/test/build/icon проверяются существующим full CI.
Новых runtime зависимостей/схемы/миграций/workflows/frontend/auth/rate policy,
worker/outbox/queue/locks/assets нет. Production/пользовательские данные,
Telegram/external/load/deploy и мобильный smoke не выполнялись.

Архитектурных вопросов нет. A146-01 остаётся open до приёмки архитектором;
TASK-0149/143/147 и следующие задачи не начаты. Исполнитель не выполняет
merge/done/deploy. После зелёного code CI — submit, отдельный status commit,
проверка полного CI точного конечного SHA и передача архитектору.
