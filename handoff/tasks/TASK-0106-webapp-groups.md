---
id: TASK-0106
title: WebApp: управление группами и привязкой доменов
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0105]
branch: task/0106-webapp-groups
owner: codex
session: docs/sessions/2026-12-09_task-0106-webapp-groups.md
pr: https://github.com/nmetluk/whois-watcher/pull/74
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/73
validated_head_sha: dbb7a645d3ba8fd84359153463cdc7a43ee9bf25
merge_commit: f7a0670d374e537e91a1e09fd3744cf795f4a2cc
---

# TASK-0106 — WebApp: управление группами и привязкой доменов

## Цель и контекст

Завершить существующие GroupsScreen/API: создание, переименование, удаление группы и привязка/отвязка доменов. Переиспользовать GroupRepository и ownership guards.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/db/repositories/groups.py; src/bot/webapp/api.py; webapp/src/screens/MoreScreen.tsx; webapp/src/lib/api.ts

Пользователь не изменяет чужую группу/домен. UI отражает ответ сервера и ошибки, счётчики и фильтр обновляются. Удаление группы сохраняет сами домены. Подтверждение удаления и понятное пустое состояние.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.

## Конкретизация контракта архитектором — 2026-12-09

TASK-0104 и TASK-0105 приняты в main: PR #66 / merge `89807bb` и
PR #72 / merge `a424d873525f3ef0cb564137204ca6ed03688a5f`.
Назначение — [Issue #73](https://github.com/nmetluk/whois-watcher/issues/73).
Новый claim из чистого актуального main, ветка `task/0106-webapp-groups`,
один новый PR. Не продолжать ветку настроек TASK-0105.

### Подтверждённое исходное состояние

- `DomainGroup` и `UserDomainGroup`, CRUD/membership/counts репозиторий и
  PostgreSQL-тесты уже существуют; many-to-many, kind client/personal,
  FK cascade удаляет membership, не сам UserDomain. Новую модель не вводить.
- GET/POST/DELETE groups и attach/detach HTTP существуют. PATCH rename
  отсутствует, GroupsScreen — stub, GroupTag показывает числовой id.
- POST create вызывает strip/lower до проверки типов; invalid kind молча
  превращается в client. Malformed/non-object JSON может давать 500.
- attach возвращает False и для существующей связи, и при чужом объекте;
  handler отвечает ok в обоих случаях. detach проверяет только владельца
  группы. На HTTP-границе нельзя подменять отсутствие прав идемпотентностью.
- Repository.update не различает omit и null для color/icon; сброс этих
  nullable полей сейчас невозможен. Невалидное позднее поле не должно
  оставлять более раннее поле изменённым.
- `/portfolio?group=ID` фильтрует уже ограниченную выборку. Группа, домены
  которой находятся за первыми 2×limit общего портфеля, может выглядеть
  пустой; total равен размеру этой выборки, offset местами применяется дважды.

### API и сервис

Сохранить существующие URL/формы ответов, расширить их явными DTO и добавить
PATCH `/groups/{id}`. GET `/groups` возвращает собственные группы с точным
count (включая 0); create/patch возвращают актуальную группу. Поля группы:
id, kind, name, color, icon, count. Не отдавать ORM целиком или чужие данные.

Контракт записи:

- JSON — объект, malformed/non-object/unknown/readonly поля дают 400.
  Create требует name; kind при отсутствии — client, при наличии ровно
  client/personal. Name — строка после trim длиной 1..100, не null/число/bool.
  Color — null или ровно a0..a7; icon — null или строка длиной до 32.
  Не приводить произвольные типы через str/int/bool и не подменять неверный kind.
- PATCH — непустой partial object из name/color/icon; kind immutable в этой
  задаче, как у существующего repository.update. Omit не меняет поле,
  explicit null сбрасывает только nullable color/icon. Сначала валидировать
  весь patch, потом писать: mixed invalid patch не меняет ничего.
- Group/domain IDs — положительные PostgreSQL bigint. JSON group_id —
  настоящий integer, не bool/float/строка; невалидный payload — 400.
  Отсутствующий/чужой объект по валидному ID — 404. Нулевые/слишком большие
  URL IDs не должны попадать в SQL и превращаться в 500; одна политика 404.
- Attach/detach требуют владения ОБОИМИ объектами текущим User.id. Повторный
  attach своей существующей связи успешен с attached=false, повторный detach
  своей отсутствующей связи — с detached=false; foreign/missing всегда 404.
  Сохранить boolean-семантику repository.attach для существующих callers.
- Delete требует владения группой, возвращает подтверждённый результат;
  удаляются только группа и связи. Домены, их кэши и настройки сохраняются.

Handlers тонкие: валидация/бизнес-правила в сервисе, все SQL/ORM-запросы —
repositories. Расширяя GroupRepository, найти все callers/tests, сохранить
контракт bulk/add_to_group. Не ослаблять auth/initData/TTL/CORS; PATCH уже
разрешён для настроенного origin после TASK-0105. Существующие операции
не должны начать принимать чужие ID из-за нового UI.

Групповой фильтр должен выполняться на сервере до LIMIT/OFFSET, в том числе
для домена за первой страницей общего портфеля. Для group-запросов rows и
total вычисляются с одинаковыми user/group/search/filter условиями, offset
применяется один раз; пустая своя группа даёт items=[]/total=0. Чужая или
несуществующая выбранная группа — 404, без утечки membership. Не тащить весь
портфель в браузер/память ради фильтра и не выводить total из текущей страницы.
Это необходимый контракт групп, а не реализация всего TASK-0109: новая
пагинация UI, виртуализация и полная оптимизация остальных экранов вне scope.

### Пользовательский сценарий

Из «Ещё → Группы» открывается настоящий список с именами, типом и count,
loading/error/retry и понятным пустым состоянием. Доступны создание,
переименование и удаление с подтверждением (отмена не делает запрос).
Понятные выбор типа при создании и управление существующими color/icon
не должны показывать несуществующие иконки; использовать существующий
безопасный набор, неизвестный legacy icon отображать штатным fallback.
Не увеличивать/заменять шрифт иконок без необходимости.

В карточке отслеживаемого домена — список его реальных групп и доступное
добавление/снятие membership. Домены Wishlist/отрицательные ID не выдавать
за UserDomain. Группу можно открыть как фильтр портфеля; можно снять фильтр.
После create/rename/delete/attach/detach обновляются счётчики, названия,
membership и активная выборка. Если выбранную группу удалили, сбросить
фильтр с понятным состоянием. Не показывать id вместо доступного имени.

Не полагаться на stale snapshot App/domain или первую страницу из 50 строк;
перечитывать подтверждённое состояние. Pending блокирует повторную запись,
ошибка не показывает успех, сохраняет форму/выбор и даёт повторить. Старый
асинхронный ответ не должен перетирать новую группу/домен/фильтр. Новые и
изменённые UI-тексты — RU/EN locales через сохранённый User.language из
TASK-0105. Нужны accessible labels и работа в мобильной ширине.

### Проверки и обратная передача

- Реальные ORM + spec/autospec; HTTP create→GET→rename→GET, whitelist,
  malformed/non-object JSON, типы/границы/omit/null и invalid mixed patch.
  Проверки запрета чужих group/domain в каждой операции, idempotency,
  отсутствие записей при 400/404; API не маскирует отказ ответом ok.
- Реальный PostgreSQL: commit и новый AsyncSession, rename/reset nullable,
  attach/detach/counts, второй владелец, delete cascade при сохранённых
  UserDomain/его настройках. Сохранить прежние group repository regressions.
- Групповой portfolio filter: принадлежность за первой общей страницей,
  несколько страниц самой группы, точный total, отсутствие double offset,
  поиск/поддержанные фильтры, пустая/чужая группа. Не ограничиваться мокнутым
  списком из одного домена, который не воспроизводит исходный дефект.
- Frontend через настоящие RU/EN: CRUD/error/retry/confirmation/pending,
  membership с reload, имя/count и фильтр после изменений. Минимум один
  App-level сценарий из меню через группы к портфелю и карточке домена.
- Сохранить add/settings/auth/handoff регрессии, VDS CI/frontend tests/build;
  Ruff/Black/mypy, полный PostgreSQL/Redis CI, handoff validate.
- Новый session-отчёт, submit после CI кода, отдельный коммит статуса и
  зелёный CI финального SHA; передать PR архитектору, следующие задачи
  не начинать. Миграций не ожидается, production deploy не поручен.

Новые типы групп, tenancy/RBAC, массовые профили уведомлений, Wishlist,
import/export, новый release/deploy механизм и аудит — отдельные задачи
принятого плана. Если меняется схема/семантика — вопрос архитектору в GitHub
до реализации; production данные для тестов не читать.
