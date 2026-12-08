# Приёмка TASK-0104 и назначение TASK-0105

**Дата:** 2026-12-09 · **Роль:** архитектор · **PR:** #66 · **Issue:** #70.

## Ревью и приёмка

Проверен конечный head `a542b3f527557e5341d20ea2cd72696473053968`.
[Архитекторское review](https://github.com/nmetluk/whois-watcher/pull/66#pullrequestreview-6251344744)
фиксирует принятие изменений. Блокирующих замечаний в scope TASK-0104 нет.

Прочитаны backend/frontend diff, startup ARQ DI, AddStatus, общий import и
тесты. Локально повторены 36 целевых backend HTTP/service-тестов, 16 frontend
тестов (3 файла), TypeScript/Vite build. Проверены auth отказ, missing queue
503 до записи, нормализация, три успешных статуса, duplicate до лимита,
сохранение ввода/error/retry, pending и возврат к обновлённому портфелю.

[Полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48184755669):
**1298 backend + 16 frontend** успешно, lint/types/build;
[handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48184755577)
и [smoke всех трёх VDS](https://github.com/nmetluk/whois-watcher/actions/runs/48184755582)
зелёные. Live check_ci повторён по GitHub. Сверено сохранение STATE/ACTIVE,
handoff CLI/тестов и done/evidence 0132/0133; в CI только добавлены npm tests.
VDS routing, permissions/timeouts и random localhost ports/tmpfs сохранены.

## Merge и завершение

PR #66 слит с --match-head-commit проверенного head.
Merge commit — `89807bbca245b6896a646c1da3c33830ccb43203`.
После обновления main CLI done подтвердил настоящий merge через GitHub и
записал done/merge_commit в TASK-0104. Issue #70 закрывается после публикации
итогового состояния. Миграций и production deploy не было.
Автотесты/старый синтетический browser smoke не объявляются проверкой
настоящего мобильного Telegram или production DB flow.

## Следующее назначение

**TASK-0105 — реальные настройки, профиль и notification settings WebApp**,
[Issue #71](https://github.com/nmetluk/whois-watcher/issues/71).
Каноническая спецификация дополнена реальными полями User/UserDomain,
JSON↔ORM картой, строгими правилами валидации/partial patch, ownership,
override → user default и языковым приоритетом. Новая ветка/PR после claim
чистого актуального main; самостоятельного merge/deploy в назначении нет.

Исходные defects подтверждены чтением: POST settings допускает несуществующий
default_language и не соответствует GET; профиль/счётчики подменены заглушками;
enabled приводится через bool, доменная карточка ограничена четырьмя toggles.
Это scope TASK-0105, не основание задерживать принятую форму добавления.

План/STATE/ACTIVE/TODO обновлены, объём остальных задач не потерян.
Tooling advisories из отчёта исполнителя внесены в scope планового аудита 0129
для актуальной перепроверки; зависимости в этой архитекторской сессии не менялись.
Проверки документов: offline validate, свежий INDEX, Markdown-ссылки и hooks.
