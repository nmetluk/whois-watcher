# Приёмка TASK-0105 и назначение TASK-0106

**Дата:** 2026-12-09 · **Роль:** архитектор · **PR:** #72 · **Issue:** #71.

## Ревью и приёмка

Проверен конечный head `f1e568229f79d42ffc4ca179f03d2692d6c53a9f`.
[Архитекторское review](https://github.com/nmetluk/whois-watcher/pull/72#pullrequestreview-6252004340)
фиксирует принятие изменений. Блокирующих замечаний в scope TASK-0105 нет.

Прочитаны backend/frontend diff, auth, repositories, validators/DTO и тесты.
Проверены явные whitelist против настоящих ORM, строгая валидация до записи,
partial patch/false/null, override → User-default, ownership чтения/изменения,
совместимость legacy toggle, фактическое перечитывание User после update.
Подписанный язык используется только при создании пользователя; сохранённый
User.language имеет приоритет. UI загружает реальные профиль/счётчики,
сохраняет ввод при ошибке, блокирует повторную запись и подтверждает успех GET.
Расширение WebAppAuthResult сверено со всеми callers — именованные аргументы.

Независимо повторены локально **149 settings/auth backend-тестов**,
**64 frontend-теста** (6 файлов), icon budget и TypeScript/Vite build.
[Полный CI финального SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48194673356)
подтверждён по GitHub и логам: **1443 backend-теста**, в том числе реальный
PostgreSQL round-trip с новым AsyncSession и ownership, Ruff/Black/mypy
(166 source-файлов), frontend tests/build.
[Handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48194673211)
также зелёный. Сохранены VDS routing, workflow и add/handoff регрессии.
Локальный прогон PostgreSQL повторно не заявляется; он подтверждён CI.

## Merge и завершение

PR #72 слит с --match-head-commit проверенного head.
Merge commit — `a424d873525f3ef0cb564137204ca6ed03688a5f`.
После fetch/fast-forward main `scripts/handoff.py done TASK-0105` подтвердил
настоящий merge через GitHub и записал done/merge_commit, пересобрал INDEX.
Issue #71 закрывается после публикации итогового состояния.
Миграций и production deploy не было. Синтетический smoke исполнителя не
объявляется проверкой настоящего Android/iPhone Telegram или production flow.

## Следующее назначение

**TASK-0106 — WebApp: группы и привязка доменов**,
[Issue #73](https://github.com/nmetluk/whois-watcher/issues/73).
Спецификация дополнена после чтения GroupRepository, моделей, существующих
API/portfolio и UI. Подтверждены stub GroupsScreen, отсутствие rename API,
смешение False при идемпотентности и чужом объекте, невозможность nullable
reset и фильтрация группы после ограниченной общей страницы.

Контракт фиксирует строгие DTO/partial patch, 404 для чужой группы/домена,
проверку обоих владельцев, сохранение доменов при удалении группы, настоящий
membership/count/filter UI и групповой запрос до LIMIT/OFFSET. Нужны
HTTP/autospec/ORM, PostgreSQL round-trip/ownership и App-level frontend тесты
с реальными локалями. Новая ветка/PR после claim актуального main; merge,
production deploy и другие фичи в назначение исполнителю не входят.

Зависимости TASK-0106 — принятые TASK-0104 и TASK-0105. STATE/ACTIVE/TODO/план
синхронизированы; оставшиеся рекомендации и плановый аудит 0129 сохранены.
Документальные проверки: handoff validate/INDEX, локальные Markdown-ссылки
изменённых документов, git diff --check и hooks при коммите.
