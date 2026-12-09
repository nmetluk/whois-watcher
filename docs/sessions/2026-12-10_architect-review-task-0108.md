# Ревью TASK-0108 — P2 в CSV round-trip, возврат того же PR

**Дата:** 2026-12-10 · **Роль:** архитектор · **PR:** #78 · **Issue:** #77.
Проверен head `f5a6a05b3f6bea4149d2e146a329cd70c7ef83d7`.
[Review с inline-замечанием](https://github.com/nmetluk/whois-watcher/pull/78#pullrequestreview-6269546663).
Задача пока не принята, merge не выполнялся.

## Проверки и рабочая копия

Предыдущая копия /tmp оказалась неполной: отсутствуют tracked-файлы и часть
git objects. Она оставлена без восстановления/удаления. Для ревью создан
новый полноценный clone GitHub, установлены hooks и frozen Python 3.12 deps;
проверен exact head PR. Локальные повреждения не относятся к diff PR.

Прочитаны transport/root/subapp, service/transaction, общий parser/renderer,
UI и tests. [CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48406576544)
подтверждён по checks/логам: 1664 backend, в том числе PostgreSQL transfer
owner/rollback/205-row round-trip, 107 frontend, Ruff/Black/mypy (171 source
files), build. [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48406576256)
зелёный. Локально повторены 116 parser/HTTP/download/CSV/add regression tests
и все 107 frontend tests (12 файлов) — проходят.

## P2 — Unicode-текст ячейки становится новой записью

Настоящий UserDomain original.example.com, note:
`memo\u2028unexpected.example.com` (в значении — символ U+2028).
`render_user_csv` выдаёт корректный UTF-8 CSV. Независимый стандартный
`csv.reader(io.StringIO(decoded, newline=""))` видит header + одну запись,
8 колонок. Импорт должен оставить только original.example.com.

Но `_csv_lines` использует str.splitlines(keepends=True). Он режет не только
CR/LF, но U+2028/U+2029/U+0085/VT/FF. csv.reader получает отдельные элементы
итератора и превращает продолжение ячейки в следующую запись. Для каждого
из этих пяти разделителей настоящий renderer→parser вернул два домена,
total_records=2 и error=None. Контроль с обычным CR сохраняет одну запись.

Дополнительно воспроизведён полный HTTP export→multipart import через
production root/subapp factories и существующие ORM/autospec repository,
queue и transaction fixtures из test_webapp_transfer. Настоящие parser,
renderer, import_portfolio и DomainService не подменялись:

- GET /api/webapp/export → 200; стандартный CSV reader: одна data row/8 колонок.
- POST /api/webapp/import с этими bytes → 200, added_pending=1,
  already_tracked=1, total=2, imported=2, errors=[].
- После запроса в хранилище фикстуры original.example.com И
  unexpected.example.com; enqueue check_domain по example.com.

Это HTTP/ORM/autospec воспроизведение, не production или локальный PostgreSQL
прогон. Оно показывает изменение состояния через настоящий service путь;
новая PostgreSQL регрессия запрошена для исправления.

## Требования к исправлению и передача

Сохранить текст ячейки и разбирать CSV по CR/LF framing (например, через
newline-aware текстовый поток). Только quoting собственного export не
исправляет внешний корректный CSV с Unicode-разделителем внутри ячейки.
Сохранить comments/quoted multiline, positions, byte/record caps, delimiters,
формулы и /download; TXT-политику не требуется перепроектировать.

Нужны renderer→стандартный reader→parser и literal external CSV tests для
перечисленных разделителей, HTTP и PostgreSQL export→import. Ожидание:
ровно исходный набор, total=1/already_tracked=1, added/added_pending=0,
без новых записей/queue jobs из note. Возврат старого iterator должен
ронять эту регрессию именно по причине лишней записи.

Review опубликован в PR и уточнён в TASK-0108. STATE/ACTIVE назначают
продолжение той же ветки task/0108-webapp-import-export / PR #78. Новый
claim/ветку/PR не создавать. Интегрировать документы main, status → claimed,
исправление/новый session, полный CI → submit → CI коммита статуса → повторное
ревью. TASK-0109 не назначалась. Код в архитекторской сессии не менялся;
production deploy/миграций и чтения production данных не было.
