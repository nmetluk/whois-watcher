# TASK-0104 — возобновление WebApp add-domain

Исполнитель: Codex. Основание: [Issue #70](https://github.com/nmetluk/whois-watcher/issues/70),
канонический task-файл и ACTIVE в main `703897997f23cf5dae7e6e4c22d6b9b0f00fdecd`.
Продолжен существующий [PR #66](https://github.com/nmetluk/whois-watcher/pull/66)
и ветка `task/0104-webapp-add-domain`, без нового claim/PR и без force push.
Предыдущий отчёт от 2026-12-08 сохранён как история.

## Интеграция main

Чистый clone; обязательные hooks установлены на Python 3.12. Обычный merge
origin/main — `65d3c77`. Конфликты STATE и TASK-0104 разрешены каноническими
версиями main, INDEX пересобран CLI. Доработка обозначена через
`status TASK-0104 claimed`.

Сохранены STATE/ACTIVE, задачи 0132/0133 done с merge evidence, новый handoff
CLI и 82 его регрессии, план и все задачи 0104…0131. VDS runs-on, переключатель,
permissions/timeouts, random localhost ports и tmpfs PostgreSQL/Redis сохранены.
WebApp CI запускает npm test и build. OAuth credential с недостаточным workflow
scope не использовался для публикации: уже настроенный SSH-доступ к GitHub
проверен, обычный push существующей task-ветки прошёл без изменения секретов
и без удаления frontend tests.

## Проверка и исправления в scope

Проверен существующий end-to-end контракт добавления: auth текущего
пользователя, нормализация IDN/поддоменов, лимиты, added/added_pending/
already_tracked; при холодном кэше настоящий DomainService/WhoisFacade
получает ArqRedis из startup DI и ставит check_domain по registrable parent.
Отсутствие пула даёт 503 до записи. API возвращает нормализованный домен,
frontend проверяет форму ответа, сохраняет ввод при ошибке, не отправляет
дубликат во время pending и не навигирует после ухода с незавершённой формы.

Найден и исправлен дефект: DomainService проверял лимит раньше наличия
домена в портфеле; при достигнутом лимите повторное добавление сохранённого
домена возвращало limit_reached. Теперь существующий домен даёт
already_tracked без вставки/очереди, а лимит применяется к новым записям.
Это же правило проверено через backend import, использующий общий сервис.
Новые mocks — spec/autospec; старый limit-тест уточнён с явным отсутствием
домена, чтобы default AsyncMock не имитировал найденную запись.

Добавлены два интеграционных frontend-теста настоящих App/AddScreen/ListScreen:
из списка и меню пользователь отправляет домен, возвращается на активную
вкладку портфеля, API списка вызывается заново и новый домен отображается.
Фикстура портфеля включает unicode по реальному backend-контракту. Настоящие
RU/EN локали также проверяются сохранёнными renderer-тестами формы.

## Проверки и ограничения

- 36 целевых backend HTTP/service-тестов и 1274 unit-теста проходят.
- 16 frontend-тестов (3 файла), TypeScript/Vite build проходят.
- Ruff/Black src/tests, mypy src (165 файлов) и handoff validate (130 задач)
  проходят. Полный PostgreSQL/Redis прогон выполняет CI текущего PR head.
- Проверка npm audit --omit=dev: 0 runtime advisories. Полный npm ci сообщает
  18 advisories в установленном tooling/dependency graph; версии/lockfile в
  этой сессии не менялись. Обновление зависимостей — вне этого инкремента.
- Реальный мобильный Telegram и production DB flow в этой сессии не запускались;
  проверка владельцем остаётся отдельной от HTTP/jsdom-тестов. Старый browser
  smoke с синтетическим API сохранён в прежнем отчёте, повторным production
  smoke его не объявляем.

Миграций и production deploy нет. Настройки, группы, Wishlist, UI импорта и
следующие фичи не реализовывались. Архитектурных вопросов по текущему scope нет.
После полного зелёного CI — submit с этим новым отчётом и проверка CI отдельного
финального коммита статуса. Merge остаётся за архитектором.

## Повторная сдача

На `cc19f29e3813c33983267c3b8e38ce48a756a959` прошли
[полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48184035690)
(**1298 backend-тестов**, frontend tests/build, линтеры и типы),
[handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48184035735)
и [smoke всех трёх VDS](https://github.com/nmetluk/whois-watcher/actions/runs/48184035495).
Новый submit проверил настоящий PR/HEAD и все checks, записал ссылку на этот
отчёт, validated_head_sha и in_review в TASK-0104; INDEX обновлён тем же CLI.
После отдельного коммита статуса проверяется CI конечного SHA без повторного
submit ради обновления SHA-свидетельства. PR #66 остаётся на ревью, без merge.
