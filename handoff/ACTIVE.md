# Текущее назначение

**Обновлено: 2026-12-09.** Архитектор ведёт постановку/review/merge,
исполнитель работает отдельно. GitHub — источник правды.

## Исполнителю

Назначена **[TASK-0107 — независимый Wishlist](tasks/TASK-0107-webapp-wishlist.md)**,
[Issue #75](https://github.com/nmetluk/whois-watcher/issues/75).
Начать с чистого актуального main через новый claim; ожидаемая ветка
`task/0107-webapp-wishlist`, один новый PR. TASK-0104–0106 — done.

Задача: настоящий Wishlist read/add/remove вместо audit-only успеха и stub.
В task описаны строгая нормализация IDN/PSL, независимость UserDomain,
duplicate до квоты, ARQ/кэш eTLD+1, честные DTO/total/paging и RU/EN UI.
Включены узкие интеграционные исправления: cleanup сохраняет wishlist-only
и tracked-поддоменные кэши, доставка использует точный sub.domain и не
принимает first-fetch/ошибку за освобождение. Полный контракт — в task.
Сохранить принятые add/settings/groups/auth/handoff и VDS CI.

Вопросы — Issue/PR, результат — session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Другие задачи не начинать.

## Завершено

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

Принять TASK-0107 по исходным критериям и текущему SHA/CI. Затем по
[принятому плану](../PLAN_service_development.md) — TASK-0108 и дальнейшие задачи;
после service-core отдельный аудит TASK-0129. Не терять оставшиеся рекомендации.
