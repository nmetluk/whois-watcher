---
id: TASK-0108
title: WebApp: реальный импорт и экспорт портфеля
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104, TASK-0105, TASK-0106, TASK-0107]
branch: task/0108-webapp-import-export
owner: codex
session: docs/sessions/2026-12-10_task-0108-csv-framing-review.md
pr: https://github.com/nmetluk/whois-watcher/pull/78
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/77
validated_head_sha: fdec877938659fe5ea6beedd7ef672882c87c7b7
merge_commit: e91241e1c0da1ba0a5d7a5ffcfc6700e59365328
---

# TASK-0108 — WebApp: реальный импорт и экспорт портфеля

## Цель и контекст

Подключить файл TXT/CSV и реальную выгрузку к существующим csv_io/DomainService; убрать toast об экспорте без файла. Дать итог добавленных, существующих и ошибочных строк.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/services/csv_io.py; src/services/domains.py; src/bot/webapp/api.py; webapp/src/screens/MoreScreen.tsx

Ограничены размер файла/число строк; все AddStatus считаются правильно; UI не сообщает об успехе до ответа. CSV безопасен при открытии таблицами, содержит только данные текущего пользователя. Расширенный preview/undo — 124.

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

TASK-0104–0107 приняты в main; последняя приёмка — PR #76, merge
`5d0edf3394829ea38702716f8612cfe9ab92918f`.
Назначение — [Issue #77](https://github.com/nmetluk/whois-watcher/issues/77).
Новый claim из чистого актуального main, ветка `task/0108-webapp-import-export`,
один новый PR. Не продолжать предыдущую ветку Wishlist.

### Подтверждённое исходное состояние

- POST /import уже вызывает parse_domain_file и DomainService.add_for_user
  через ARQ DI. Не писать импорт заново и не вызывать Telegram handlers из API.
  Но text/content приводятся к строке, нет явного file upload/предела байтов,
  parsed limit берётся из полной квоты пользователя вместо размера batch.
- imported объединяет added/added_pending/already_tracked; это legacy
  обработанные успешные записи, а не число новых. Исключения ловятся внутри
  общей транзакции с возвратом str(exc), что может оставить failed transaction
  и выдать внутренние ошибки вместо честного результата.
- ImportScreen — stub. Экспорт HTTP/скачивание в WebApp не подключены;
  generate_user_csv и команда /csv уже существуют. CSV_HEADER — 8 колонок:
  domain, expires_at, days_left, registrar, status, notifications, added_at, note.
- _row_for использует getattr на ORM и не защищает текстовые ячейки от формул.
  Парсер обрабатывает CSV по физическим строкам, что не подходит quoted
  multiline ячейкам; semicolon/tab detection не согласован с csv.reader.
  В docs/deployment nginx example допускает 10M, aiohttp default body cap —
  отдельная граница, которую нужно проверить на настоящем root/subapp пути.

### Файл, parser и ограничения

POST /import принимает multipart/form-data с одним полем file (TXT/CSV bytes).
Сохранить legacy application/json с ровно одним из text/content, только
строкой; два aliases сразу, missing/non-object/unknown/readonly поля,
неверные типы и malformed JSON — 400. Не приводить None/числа/объекты в str.
Unsupported content type — контролируемый отказ, а не 500.

Byte cap — новый конфиг Limits.webapp_import_max_bytes, default 5 MiB,
переопределяемый env. Лимит записей batch — существующий
max_domains_per_download, отдельно от max_domains_per_user. На превышение
байтов или записей — 413 до записей в БД/очередь, без тихого усечения.
Считать реальное содержимое, не доверять filename/Content-Length/расширению;
читать multipart ограниченными chunks. Транспортный cap root/subapp должен
пропускать разрешённый файл с ограниченным multipart/JSON overhead. Проверить
файл >1 MiB и границы, не только standalone subapp. Production конфиг не менять.

Переиспользовать/доработать csv_io: TXT по строкам, CSV с первой колонкой
домена и существующими header aliases; comma/semicolon/tab, quotes, BOM,
CRLF, quoted multiline, IDN/URL/trailing dot, comments/blank lines. Сохранять
UTF-8/BOM и существующую cp1251 совместимость; reject binary/malformed CSV
с понятной ошибкой. Multiline note не должна становиться новым доменом.
Остальные CSV-колонки на этом этапе не импортировать. Нормализация/PSL и
валидация существующие; не ставить check_domain по невалидному родителю.
Пустой/не содержащий ни одной записи файл — понятный 400 без ложного успеха.
Чистые тяжёлые parse/render выносить из event loop; I/O остаётся async.

### Сохранение и summary

Thin handler → service → repositories/DomainService; весь файл и лимиты
проверены до записи. Существующая WEBAPP_ARQ_REDIS используется через DI;
missing queue — 503 без записи. Live WHOIS в HTTP не запускать, eTLD+1 для
кэша/очереди, существующие add statuses/duplicate-before-limit сохраняются.

Ответ разделяет как минимум added, added_pending, already_tracked,
limit_reached, invalid и duplicates_in_file, с отдельным invalid-count и
ограниченными примерами ошибок (позиция/домен/code). Счётчики согласованы
между собой; повтор в файле не становится ещё одной новой записью.
Все AddStatus обработаны явно, включая сохранённый added_pending.
Legacy imported сохраняет смысл суммы трёх success statuses, существующие
API-потребители/регрессии не ломаются; UI показывает новые и существующие
отдельно, не подписывает imported как «новых доменов».

Нормальные invalid/limit statuses дают частичный полезный итог. Неожиданная
ошибка БД/очереди выходит из transaction, вызывает rollback всего batch и
контролируемый общий отказ без успешных счётчиков; не продолжать работу с
failed transaction и не раскрывать str(exc)/SQL/stacktrace. Успешный ответ
отправлять после commit. Сохранённые прежде домены/flags/overrides/groups/
notes и Wishlist не перезаписываются импортом; retry идемпотентен.
Preview/undo/batch persistence, назначение групп и профилей — TASK-0124.

### Экспорт

Добавить authenticated GET /export: настоящий CSV attachment текущего User.id
через общий generate_user_csv/его renderer. Content-Type text/csv UTF-8,
UTF-8 BOM, Content-Disposition с безопасным ASCII filename
domains_YYYY-MM-DD.csv, Cache-Control:no-store. Для разрешённого CORS origin
при необходимости expose Content-Disposition, не ослаблять auth/TTL/origins.
initData не помещать в URL, публичные ссылки/токены/новое хранилище не вводить.

Только tracked-портфель текущего владельца, все его строки, без ограничения
первой страницей 50/200 или import batch cap. Пустой — валидный header-only CSV.
Сохранить 8 колонок общего CSV, Unicode IDN и доступные WHOIS; собственная
note допустима, WHOIS-контакты/raw data/чужие notes — нет. Типизировать
renderer настоящими ORM/DTO, убрать getattr-fallback к полям схемы.

CSV quoting не защищает от формул. Нейтрализовать опасное начало текстовых
полей (включая note/registrar/status, = + - @ и control/whitespace prefix)
при открытии таблицами; известные числовые days_left остаются числами.
Не испортить commas/quotes/newlines/кириллицу. Общий /csv путь бота должен
получить ту же защиту; найти все callers и сохранить /csv и callback regressions.
Собственный export повторно импортируется как тот же набор доменов, без
превращения строк note/заголовка/служебных колонок в дополнительные домены.

### UI и приёмка

Из «Ещё» — настоящий экран: выбор TXT/CSV, показ filename/ограничений,
явное действие импорта, pending с блокировкой дубля, итог по категориям,
ошибки/retry без потери выбранного файла. Перечитывать портфель/профиль при
возвращении; старый ответ не подменяет результат нового выбранного файла.
RU/EN и сохранённый User.language, accessible controls, мобильная ширина.

Экспорт вызывает endpoint с тем же auth и скачивает реальные response bytes
(Blob/download либо другой согласованный существующий механизм), а не
window.open без initData или toast без файла. Loading/error/retry;
платформенный отказ скачивания не объявлять успехом. Реальную мобильную
проверку Telegram отделять от browser/renderer smoke в отчёте.

- Parser/renderer tests с настоящими ORM/локалями: delimiters/encodings,
  quotes/multiline/header/empty/binary/limits/IDN/PSL, duplicate; реальные
  csv.reader round-trip и formula payloads во всех текстовых колонках.
- HTTP ORM/autospec: multipart и legacy JSON, bytes/records boundaries,
  root/subapp >1 MiB, auth, все AddStatus и согласованный summary,
  missing/runtime-failed queue и rollback без ложных counters.
- PostgreSQL commit+новый AsyncSession: сохранение/повтор, квота с duplicate
  на лимите, batch rollback, независимость Wishlist/groups/настроек, второй
  владелец, CSV содержимое только своего портфеля; export за первой страницей
  и import → export → import без лишних записей/потери доменов.
- Frontend/App-level: меню→выбор настоящего File→multipart submit→summary,
  error/retry/pending/late response; download получает bytes/filename/auth,
  отказ не показывает success. Настоящие RU/EN, не только мок toast.
- Сохранить add/settings/groups/Wishlist/auth/handoff, 51/52-byte callbacks,
  DENIC unknown и /csv/download regressions; VDS/frontend CI, Ruff/Black/mypy,
  полный PostgreSQL/Redis CI, handoff validate.
- Новый session, submit после CI кода, отдельный коммит статуса и CI его SHA;
  вернуть PR архитектору, следующие задачи не начинать. Миграций не ожидается,
  production deploy не поручен; схема/семантика сверх этого — вопрос в GitHub
  до реализации, production данные для тестов не читать.

## Доработка по ревью PR #78 — 2026-12-10

[Архитекторское review](https://github.com/nmetluk/whois-watcher/pull/78#pullrequestreview-6269546663)
на `f5a6a05b3f6bea4149d2e146a329cd70c7ef83d7`: один P2, merge отложен.
Продолжить ту же ветку/PR, не выполнять новый claim и не начинать TASK-0109.

`_csv_lines` использует str.splitlines(keepends=True), который делит по
U+2028/U+2029/U+0085/VT/FF внутри обычной CSV-ячейки. Собственный export одного
original.example.com с note=`memo\u2028unexpected.example.com` корректен:
стандартный csv.reader на newline-aware StringIO видит одну запись/8 колонок.
Но повторный HTTP import добавляет unexpected.example.com, total=2 и новую
queue job; разделитель ошибочно превратил note в домен.

Исправить CSV framing с сохранением Unicode-текста ячеек (например, поток
с CSV-совместимой обработкой CR/LF). Не ограничиваться quoting собственного
export: внешний корректный CSV с таким текстом также должен разбираться
правильно. TXT-политику не требуется перепроектировать. Сохранить comments,
quoted multiline, позиции/лимиты, formula protection и существующие delimiters.

Регрессии: реальные ORM renderer→csv.reader→parser для перечисленных
разделителей, literal external CSV, HTTP и PostgreSQL export→import.
Ровно исходный набор, total=1/already_tracked=1, added/added_pending=0;
без новых записей/queue jobs из note. Сохранить LF/CRLF и /download cases.
Тест должен падать именно при возврате старого splitlines iterator.

Интегрировать документы main, status in_review → claimed через CLI,
исправление/новый session результат, полный CI → submit → отдельный коммит
статуса и CI его SHA. Вернуть PR на повторное ревью без merge/deploy.

## Приёмка после исправления — 2026-12-10

P2 CSV framing закрыт на `d20b1a983761f2e2e1f6ddd2767e37d378e8647a`;
PR #78 слит, merge `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`.
Done подтверждён CLI через GitHub. Итоговое review/CI и новое назначение:
`docs/sessions/2026-12-10_architect-accept-task-0108.md`, `handoff/ACTIVE.md`.
Предыдущие указания о возврате PR/запрете TASK-0109 — история первого ревью.
