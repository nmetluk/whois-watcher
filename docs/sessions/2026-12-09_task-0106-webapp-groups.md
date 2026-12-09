# TASK-0106 — реальные группы и membership WebApp

База: main `47afe77a57c40d1623a9d5942ca73ec86669799b`, Issue #73.
Новая чистая копия, hooks, claim owner codex; ветка
`task/0106-webapp-groups`. Чужие checkout не изменялись.

## Результат

Группы имеют явный DTO id/kind/name/color/icon/count. GET/POST/DELETE сохранены,
добавлен PATCH. Сервис проверяет payload целиком перед записью. Name trim
1..100, kind client/personal, color null/a0..a7, icon null/строка до 32;
unknown/readonly/non-object/malformed JSON отвергаются. PATCH непустой,
kind immutable, omit сохраняет поле, null сбрасывает nullable color/icon.
Shared validation защищает и прямой repository.update от частичной ORM-мутации.

Membership проверяет владение обоими объектами по User.id. Foreign/missing
дают 404 до записи; valid repeated attach/detach успешны с false. Boolean
семантика GroupRepository.attach и bulk/add_to_group сохранена. URL IDs
проверяются до SQL на положительный bigint, JSON group_id не coercible.
Удаление группы удаляет только группу/membership; домен, кэш и настройки
сохраняются. Схема и миграции не менялись.

Для group-запросов portfolio membership/search/filter находятся в SQL до
LIMIT/OFFSET, count использует тот же base query, offset применяется один раз.
Проверяется владение выбранной группой; пустая своя группа даёт total=0,
foreign/missing — 404. crit/soon/problem/expired/nodata/silent/wish не
фильтруют уже ограниченную страницу группы; wish+group пуст, поскольку
Wishlist не является UserDomain. Поиск поддерживает имя и регистратора.
Новая UI-пагинация/виртуализация и весь TASK-0109 не реализовывались.

GroupsScreen показывает реальные имена, типы и counts, CRUD/rename, nullable
reset, подтверждение удаления, loading/error/retry/pending. Unknown legacy
icon сохраняется при редактировании, отображается безопасным label fallback;
выбор ограничен существующим набором иконок. GroupTag больше не печатает ID.
Карточка положительного tracked UserDomain перечитывает membership, даёт
attach/detach и переход к фильтру. Wishlist не получает эти controls.
После изменений перечитывается подтверждённое состояние и counts; ListScreen
заново получает portfolio/groups. Удалённая выбранная группа сбрасывает
фильтр с сообщением. Generation guards защищают от поздних ответов старой
выборки, карточки и membership. Pending блокирует повторные записи;
ошибка сохраняет форму/выбор без ложного успеха. Новые/изменённые экраны
используют RU/EN и сохранённый User.language из TASK-0105.

## Проверки

- HTTP с настоящими ORM и autospec repositories: CRUD→GET, поля/типы/границы,
  atomic reject, omit/null, malformed JSON, bigint/ownership, idempotency,
  отказ без вызова write; regression прямого repository.update.
- PostgreSQL tests: commit + новый AsyncSession, rename/reset, counts,
  ownership обоих объектов, attach/detach, каскад при сохранённых UserDomain,
  notification overrides и WhoisCache. Исходные group repository tests сохранены.
- PostgreSQL+HTTP filter regression: 120 общих доменов перед 13 членами группы,
  три страницы по 5, точный total=13, без double offset, поиск имени/регистратора,
  поддержанные фильтры с положительными/пустыми результатами и foreign group.
- Frontend: реальные RU/EN, CRUD/reload, error/retry, confirmation/cancel,
  pending, legacy fallback, nullable reset, membership persistence/counts,
  поздний filter response и 404 reset. App-level путь через меню/группы/
  портфель/карточку и detach; add/settings regressions сохранены.
- Локально: 78 frontend tests, TypeScript/Vite build и icon budget проходят;
  полный unit-прогон до последних дополнительных групповых cases: 1475 passed,
  затем все 65 group HTTP/repository cases проходят отдельно.
- Ruff/Black/mypy (168 source files), handoff validate (130 задач) проходят.
  Полный PostgreSQL/Redis CI и конечный SHA будут проверены перед передачей.

## Локальный UI-smoke и ограничения

В IAB на ширине 390×844 проверены создание личной группы с цветом,
перечитывание списка, attach в карточке, count=1 и переход к group-filter,
где отображаются имя группы и домен. Временный localhost fixture содержит
только синтетические данные; это проверка UI, не production/auth/БД.
HTTP/SQL-контракты проверяются отдельными тестами выше.

![Созданная группа](assets/task0106-groups.jpg)
![Фильтр после membership](assets/task0106-group-filter.jpg)

IAB, как и в отчёте 0105, показывает часть icon ligatures текстом; в том числе
существующий header/tabbar. Шрифты/manifest не менялись, icon budget/build
проходят. Реальный mobile Telegram smoke остаётся владельцу; его результат
не заявляется. Production-данные не читались, deploy/merge не выполнялись.

Workflows, VDS routing, PostgreSQL/Redis random localhost ports + tmpfs,
frontend CI, lockfiles, auth/initData/TTL/CORS, задачи других исполнителей
не менялись. Новых вопросов по схеме/семантике нет.

## Первый полный CI и исправление

CI `48198920443`: 1509 passed, один PostgreSQL HTTP filter-test упал на
реальном `WhoisCache.status`: generic SQLAlchemy ARRAY не имеет comparator
`.overlap`. Исправлено явным PostgreSQL boolean operator `&&` в group problem
и существующем critical branch того же repository query. Добавлена локальная
регрессия построения обоих SQL-запросов с реальной ORM-колонкой. Тесты не
ослаблялись; полный CI повторяется после исправления.

## Проверенный код и submit

Полный CI кода `dbb7a645d3ba8fd84359153463cdc7a43ee9bf25` зелёный:
[CI 48199673338](https://github.com/nmetluk/whois-watcher/actions/runs/48199673338),
[Handoff 48199673287](https://github.com/nmetluk/whois-watcher/actions/runs/48199673287).
Фактические логи: **1512 backend tests passed**, **78 frontend tests passed**,
оба новых PostgreSQL integration tests выполнены и прошли. Build/icon check,
Ruff/Black/mypy и существующие add/settings/auth/handoff regressions зелёные.

`submit TASK-0106 --pr https://github.com/nmetluk/whois-watcher/pull/74
--session docs/sessions/2026-12-09_task-0106-webapp-groups.md` выполнен успешно:
статус in_review, validated_head_sha указывает проверенный код выше.
Статус и этот результат публикуются отдельным коммитом; полный CI его SHA
проверяется отдельно, затем ссылки передаются архитектору через PR/чат.
Submit ради SHA коммита статуса повторно не вызывается.
