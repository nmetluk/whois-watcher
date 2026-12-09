# TASK-0107 — независимый Wishlist WebApp

Новая чистая копия от main `99cfe32`, hooks и claim owner codex.
Ветка `task/0107-webapp-wishlist`, Issue #75. Предыдущие checkout сохранены.

## Реализация

POST /wishlist теперь сохраняет отдельную Wishlist-подписку. Строгий объект
{domain:string}, нормализация URL/IDN/trailing dot через существующие helpers,
валидация IP/email/PSL и полученного registrable-родителя. Некорректный PSL
результат (например, неизвестный суффикс, не дающий валидного eTLD+1) не
превращается в cache/queue key. В Wishlist остаётся исходный FQDN; кэш и
check_domain используют родителя. Duplicate проверяется до отдельной Wishlist
квоты и подтверждается без очереди; UPSERT-конфликт также идемпотентен.
201 added после commit, 200 already_wishlist, 409 limit_reached.

Новая подписка всегда ensure-ит кэш родителя без перезаписи тёплых полей и
enqueue check_domain через существующую ARQ DI, включая warm cache. Missing
DI — 503 до insert/cache; runtime enqueue exception выходит из get_session
для rollback обеих новых записей, затем становится 503 queue_unavailable.
None от enqueue — допустимая ARQ-дедупликация. Live WHOIS в HTTP не запускается.
Удаление нормализовано, scoped по auth User.id, идемпотентно; read/delete не
требуют queue. UserDomain/группы/flags/overrides/чужие Wishlist не меняются.

GET /wishlist и portfolio?filter=wish используют общий явный DTO с реальными
WHOIS-полями, исходным FQDN, Unicode, eTLD+1 и subdomain-флагом. Placeholder
и ошибка не становятся свободным доменом. Регистрация показывается как
известный snapshot только при наличии данных; контакты/notes/user_id не
возвращаются. Личная UserDomain.note больше не определяет Wishlist.
Limit default50/1..200, offset>=0, строгие параметры; count из repository,
порядок added_at DESC, id DESC. UI даёт переход к страницам за 200 строк.

Cleanup сохраняет кэш, на который ссылается Wishlist.registrable_domain или
tracked UserDomain.registrable_domain (fallback domain для старых null),
включая wishlist-only, tracked-only, mixed и подписки поддоменов любых owners.
Убираются только orphan WHOIS-записи. Очередь уведомлений получает sub.domain,
а не родителя события: exists/mark_notified теперь адресуют исходную запись.
Registered→free-only guard и failed-fetch/first-fetch поведение сохранены.
Sender удаляет ровно подписку после успешной отправки; ошибка/blocked user
не удаляют её. Реальные RU/EN шаблоны поддомена объясняют регистрацию родителя.
Новых схем, delivery/outbox/history механизмов нет.

WishlistScreen заменяет stub: read/add/remove, confirmation/cancel,
loading/error/retry/pending, сохранённый ввод при ошибке, отдельные результаты
added/duplicate/limit/queue/auth. Список перечитывается после записи, профиль
обновляется при возвращении в MoreScreen. RU/EN через сохранённый язык.
Portfolio Wishlist согласован с общим DTO; отрицательный id ведёт в Wishlist,
не вызывает tracked detail/settings/groups. Generation guards отбрасывают
ответы старой страницы/размонтированного экрана.

## Проверки

- HTTP ORM/autospec: полный lifecycle, malformed/non-object/unknown/readonly,
  типы, IDN/URL/PSL, duplicate до квоты ниже/на/выше, warm cache/parent queue,
  missing/runtime-failed queue и rollback, None enqueue, UPSERT conflict,
  второй owner, pagination, auth и честный DTO unknown/placeholder/error.
- PostgreSQL tests: HTTP commit+новый AsyncSession, независимость tracked/
  wishlist/groups/flags, warm cache, queue rollback без subscription/cache,
  параллельный UPSERT, удаление только своего, 205 строк с одинаковым added_at,
  три страницы и точный total; cleanup parent references + due scheduler.
- Lifecycle: настоящий _handle_success registered→free guard, first fetch,
  placeholder/no expiry/failed lookup; parent+subdomain identity, real RU/EN,
  sender exact removal после успешной отправки и сохранение при failed/blocked.
- Frontend: реальные RU/EN, persistence/reload, confirmation/cancel,
  error/retry/pending/duplicate/limit/queue/auth, >200 paging, stale response;
  App menu→Wishlist→add→profile reload→portfolio wish→remove, без tracked API
  по отрицательному id. Принятые add/settings/groups/handoff сохранены.
- Локально 92 frontend tests, TypeScript/Vite/icon budget, Ruff/Black/mypy
  (169 source files) проходят. Полный PostgreSQL/Redis CI проверяется в PR.
  Полный unit-прогон повторяется после исправления тестового awaitable-мока
  Redis.set; 64 целевых HTTP/lifecycle теста уже проходят.

Workflow/VDS routing/tmpfs/random service ports, lockfiles, шрифт и набор
иконок, auth/initData/TTL/CORS не менялись. Production данные не читались;
merge/deploy не выполнялись. Реальный mobile Telegram smoke остаётся владельцу.
Вопросов по схеме нет, следующие фичи не начинались.

## Проверенный результат и передача

Полный локальный unit run завершился: **1550 passed**.
CI кода `29ef405e845b9c19c7727881c9035ab5f779db35` зелёный:
[CI 48204962895](https://github.com/nmetluk/whois-watcher/actions/runs/48204962895),
[Handoff 48204963003](https://github.com/nmetluk/whois-watcher/actions/runs/48204963003).
Фактические логи: **1579 backend tests passed**, **92 frontend tests passed**,
оба новых PostgreSQL integration tests выполнены и прошли. Build/icon check,
Ruff/Black/mypy и handoff зелёные; workflow не менялся.

В IAB на 390×844 проверены menu→Wishlist, отказ queue с сохранённым вводом,
added поддомена с объяснением родителя, count=1, cancel delete и подтверждённое
удаление с count=0. Временный localhost fixture — только синтетические ORM
данные, без внешнего WHOIS/production/Telegram; SQL/auth проверены отдельными
тестами. Шрифт в IAB по-прежнему отображает часть старых header icon ligatures
текстом (как в 0105/0106); assets не менялись, budget/build проходят.

![Wishlist после добавления](assets/task0107-wishlist.jpg)

`submit TASK-0107 --pr https://github.com/nmetluk/whois-watcher/pull/76
--session docs/sessions/2026-12-09_task-0107-webapp-wishlist.md` успешно перевёл
задачу в in_review и записал validated_head_sha проверенного кода выше.
Статус и результат публикуются отдельным коммитом; полный CI его SHA
проверяется отдельно перед передачей архитектору. Submit ради коммита статуса
не повторяется. Самостоятельного merge/deploy нет.
