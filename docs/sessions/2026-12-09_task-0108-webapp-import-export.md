# TASK-0108 — импорт файлов и экспорт CSV

Новая чистая копия от main `d269bdc3bd02058ab2247a0849fcb0c817d07932`,
hooks, claim owner codex. Ветка `task/0108-webapp-import-export`, Issue #77.
Предыдущие checkout сохранены. Схема и production не менялись.

## Реализация

POST /import принимает ровно один multipart file либо legacy JSON с ровно
одним строковым text/content. Типы/aliases/unknown/malformed/unsupported
отвергаются. Чтение file ограниченными chunks, по реальным bytes, без доверия
filename/Content-Length. Limits.webapp_import_max_bytes default 5 MiB, env;
record cap — max_domains_per_download отдельно от портфельной квоты.
На byte/record overflow — 413 до БД/очереди, без тихого усечения.
Root factory и subapp имеют транспортный cap с ограниченным envelope,
включая худшее JSON escaping; импорт сам проверяет размер декодированного
содержимого. Nginx/production конфиг не менялся.

Общий csv_io разбирает TXT/CSV comma/semicolon/tab, header aliases,
UTF-8/BOM/cp1251, CRLF/quotes и logical multiline records. Первая колонка —
единственный импортируемый источник доменов; notes/служебные колонки не
становятся доменами. Comments пропускаются вне quoted records. Malformed/
binary/empty — контролируемый отказ; IDN/URL/PSL и корректный eTLD+1 через
существующие helpers. Batch cap учитывает также invalid и file duplicates.
Legacy /download сохраняет explicit truncation preview, отвергает parse error;
CPU parsing этого общего пути также вынесен в asyncio.to_thread.

Сервис вызывает существующий DomainService и явно считает added,
added_pending, already_tracked, limit_reached, invalid, duplicates_in_file.
Total равен сумме категорий, legacy imported — сумма трёх success statuses.
Ошибки содержат ограниченные примеры first-column/position/code, не notes.
Missing queue — 503 без записи. Неожиданные DB/queue exceptions выходят из
get_session для rollback всего batch и становятся 503 import_failed без
str(exc)/SQL/успешных counters. Нормальные invalid/limit дают частичный итог.
Ответ — после commit. Ранее сохранённые notes/flags/overrides/groups и
независимый Wishlist не перезаписываются. Live WHOIS не запускается.

GET /export аутентифицирован общим middleware, возвращает реальные CSV bytes
с BOM, text/csv UTF-8, no-store и безопасным domains_YYYY-MM-DD.csv attachment.
Content-Disposition exposed только при прежнем разрешённом CORS origin.
Общий generate_user_csv читает весь tracked-портфель пользователя без page/
batch limit, renderer типизирован UserDomain/WhoisCache без getattr-fallback.
Пустой портфель — header-only. Сохранены 8 колонок, Unicode IDN/собственная
note; contacts/raw WHOIS/чужие notes не экспортируются. Формулы нейтрализованы
во всех untrusted текстовых ячейках (включая whitespace/control prefixes),
quoted CSV сохраняет commas/quotes/newlines; numeric days_left остаётся числом.
Тот же renderer защищает /csv и callback; CPU render — через to_thread.

ImportScreen заменяет stub: File selection, filename/byte size/ограничения,
explicit submit, pending, честный summary, error/retry с сохранением File,
generation guard от старого ответа после смены файла. Export использует тот
же initData header, читает реальные Blob bytes/безопасный filename и передаёт
браузеру download. Ошибка URL/click/download API не показывает success.
Фраза результата означает передачу браузеру, не гарантию сохранения на диске.
Новые тексты RU/EN используют сохранённый язык. Портфель/профиль перечитываются
при возвращении. Preview/undo/group assignment и фоновые batch не начинались.

## Проверки

- Реальные ORM, csv.reader round-trip, delimiters/encodings/quotes/multiline/
  comments/header/IDN/PSL, binary/malformed/empty/record limits; формулы в
  domain/registrar/status/note, control prefixes, отрицательные numeric days.
- HTTP через production root factory + настоящий subapp: multipart и строгий
  JSON, файл >1 MiB, byte boundaries, record boundaries, отдельные AddStatus,
  missing queue/неожиданный DB/queue rollback, auth/CORS, реальные CSV bytes,
  header-only и 205 строк только своего владельца. Старые add/imported тесты
  не ослаблены; /csv callback и /download regressions сохранены.
- PostgreSQL test: commit+новые AsyncSession, независимость Wishlist/groups/
  notes/flags/overrides, второй owner, batch rollback, экспорт 205 строк,
  реимпорт на квоте как already_tracked без новых jobs/потери доменов и notes.
- 107 frontend tests проходят, включая настоящие File/FormData/response bytes,
  auth/filename, RU/EN statuses, error/retry/pending/late selection, platform
  refusal. App-level путь меню→File→multipart→summary→CSV bytes.
- TypeScript/Vite/icon budget, Ruff/Black/mypy (171 source files), handoff
  validate (130 задач) проходят. Полный unit/SQL/Redis CI проверяется перед submit.

Реальный мобильный Telegram smoke не заявлен и остаётся владельцу. Browser/
renderer smoke не равен сохранению файла на устройстве. Production данные не
читались, deploy/merge не выполнялись. Workflow/VDS routing/tmpfs/random ports,
lockfiles, icon assets, auth/TTL/origins и другие задачи не менялись.

## Проверенный результат и передача — продолжение 2026-12-10

После дополнительной проверки chunked multipart добавлен контроль фактического
transport byte count и envelope, а не только Content-Length. Целевые HTTP
тесты: 25 passed, включая upload без Content-Length и точные границы; общий
parser/download/HTTP regression набор до этих двух cases: 74 passed.
Первый локальный полный unit run выявил ошибку spec тестового Message.answer
(неверно учтён self); bound spec исправлен, этот test и целевой набор прошли.
Production-код для исправления мока не менялся.

Код `6267eb09f739ce1110850024ef3aa9081704572d` прошёл полный CI:
[CI 48213165939](https://github.com/nmetluk/whois-watcher/actions/runs/48213165939),
[Handoff 48213166061](https://github.com/nmetluk/whois-watcher/actions/runs/48213166061).
Фактические логи: **1664 backend tests passed**, **107 frontend tests passed**.
PostgreSQL import/export committed owner/rollback/round-trip test выполнен и
прошёл. Старые add/settings/groups/Wishlist/auth/handoff, DENIC unknown,
51/52 callbacks и /csv/download regressions сохранены. Ruff/Black/mypy/build
и icon budget зелёные; workflow не менялся.

В IAB на ширине 390 px подтверждены переход More→Import/export, layout,
file control, ограничения и export action. Вызов file chooser прервался;
восстановленная UI по-прежнему не показывала выбранного файла. Поэтому
browser upload/import/download success не заявляется. File→multipart→summary
и authenticated response bytes→Blob/download, а также platform-refusal,
проверены HTTP/renderer/App-level tests выше. Это не реальная мобильная
проверка Telegram и не гарантия записи файла на устройство. Существующий
IAB icon ligature fallback в header остаётся прежним; font assets не менялись.
Снимок — только экран локального synthetic fixture, не результат импорта:

![Экран импорта и экспорта, layout-only smoke](assets/task0108-ui-layout.jpg)

Актуальный main повторно fetch-проверен: `d269bdc`, назначение не изменилось.
Submit TASK-0108 с PR #78 и этим session выполнен успешно; статус in_review,
validated_head_sha — проверенный код выше. Статус и evidence публикуются
отдельным коммитом; полный CI его SHA проверяется перед передачей архитектору.
Submit ради SHA коммита статуса повторно не вызывается. Merge/deploy не было.
