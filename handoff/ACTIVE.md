# Текущее назначение

**Обновлено: 2026-12-10.** Архитектор ведёт постановку/review/merge,
исполнитель и аудитор работают отдельно. GitHub — источник правды.

## Аудитору отдельной свежей сессии

Назначена **[TASK-0134 — аудит WebApp 0104–0110](tasks/TASK-0134-audit-webapp-0104-0110.md)**,
[Issue #83](https://github.com/nmetluk/whois-watcher/issues/83).
Основание — обязательный отдельный аудит после крупного раздела в AGENTS.md.
TASK-0104–0110 приняты в main; новая сессия отличается от автора реализации.
Предыдущая аудиторская сессия прервалась с системным флагом возможного
киберриска. Владелец поручил новый запуск; границы уточнены в task.
Claim уже опубликован (`50399fc`): продолжить существующую ветку
`task/0134-audit-webapp-0104-0110` в собственном clone, без повторного claim.
Интегрировать актуальный main обычным merge, один audit-only PR (ещё не открыт).
Черновики сохранить и перепроверить, старые экспериментальные scripts не запускать.

Проверить security/ownership/auth/privacy, architecture/async/anti-drift,
SQL/large portfolio, реальные contracts/UX/tests, dependencies/supply chain,
cross-platform/docs/CI. Ссылки на код/обычные regression tests и точный audited SHA обязательны.
Отчёт — handoff/audits, каждый подтверждённый finding — open task или связь
с существующим. Реализацию fixes не начинать. Полный scope/DoD — в task.
Следующие фичи (включая TASK-0111) и общий аудит TASK-0129 пока не назначены;
весь принятый план сохранён. История old/new, freshness и ICS не объявляются
реализованными. Не читать production данные, не менять код продукта,
workflows/lockfiles/schema/auth/CORS/TTL и секреты, не выполнять deploy.

Scope продолжения — review своего кода, обычные локальные тесты и сверка
advisories/lockfiles. Демонстрации эксплуатации/истощения ресурсов и внешние
проверки не поручены. Полный текст и пути сохранённых drafts — в task.
Результат — audit + session + submit + CI финального SHA на review.
Самостоятельного merge/deploy нет. Архитектор определит очередь по аудиту.
Сессии автора TASK-0110 новое исполнение сейчас не поручено.

## Завершено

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

Принять audit PR TASK-0134 по evidence и текущему SHA/CI. Затем назначить
исправления подтверждённых блокеров или продолжение принятого плана.
После полного service-core/release остаётся отдельный TASK-0129 с его
собственными зависимостями. Не терять оставшиеся рекомендации.
