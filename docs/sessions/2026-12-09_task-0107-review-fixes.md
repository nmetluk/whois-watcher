# TASK-0107 — исправления двух P2 архитектурного ревью

Продолжение PR #76, та же ветка `task/0107-webapp-wishlist`.
Основа ревью: `2e1f39e7d404582c38fe4ce91b9b8ff974c8febf`;
[замечания](https://github.com/nmetluk/whois-watcher/pull/76#pullrequestreview-6252705722).
В новой чистой копии установлены hooks, открыт существующий branch,
обычным merge интегрирован main `3986077`, CLI status → claimed.
Новых claim/branch/PR нет. Код предыдущей реализации и документы main сохранены.

## P2: неоднозначный кэш не означает свободный домен

`wishlist_dto` больше не превращает отсутствие expiry/registrar в False.
Timestamp успешного fetch — свидетельство запроса, а не сохранённый результат
is_registered; в текущей схеме этого поля нет. При неоднозначном кэше
isRegistered=null. True остаётся для имеющихся положительных признаков
expiry/registrar при отсутствии ошибки. Достоверного отдельного persisted
negative-признака нет, поэтому False из этого DTO сейчас не выдаётся.
Схема, общий WHOIS parser/cache/worker semantics не менялись.

Synthetic state=free заменён на ambiguous_success с ожидаемым null.
Регрессия читает настоящий `example_de.txt`, вызывает parse_whois_text и
подтверждает registered=True, expiry/registrar=None, status=['connect'];
эти поля переносятся в реальный WhoisCache с successful timestamp. DTO и
оба HTTP GET (`/wishlist`, `/portfolio?filter=wish`) дают null. Дополнительно
PostgreSQL-тест сохраняет эти данные с commit и читает оба GET через новые
AsyncSession. Frontend RU/EN для DENIC/пустого successful snapshot показывает
unknown и не выводит wishFree. Существующий success без признаков также
покрыт общим state test.

## P2: длинный исходный FQDN доставляется с безопасными callbacks

Перед сборкой клавиатуры проверяется реальный WishlistAction.pack обоих
действий. Если хотя бы один не помещается, клавиатура содержит короткий
legacy dismiss с пустым domain (этот action только закрывает сообщение),
а локализованный текст даёт полную HTML-escaped команду `/add <FQDN>`.
Короткие track/dismiss callbacks сохранены без изменения. Полный domain
не урезается и остаётся идентичностью exists/record_sent/mark_notified.
Новые модели, токены/хранилища и delivery-механизмы не вводились.

Sender-level тесты не мокают _build_keyboard: настоящие ORM, фабрика
клавиатуры, CallbackData и RU/EN. Длинные ASCII и IDN проходят реальный
wishlist_domain; проверяются send_message, все callback byte lengths <=64,
полная команда, точное удаление после success и сохранение при runtime send
failure, TelegramForbiddenError или уже blocked user. Отдельная граница
51/52 байта domain проверяет, что учитывается более длинный dismiss callback
(64/65), а обычная legacy-клавиатура действительно сохраняется.

## Проверки

- 96 Wishlist HTTP/lifecycle/backend targeted tests прошли, включая прежние;
  85 из них — новый HTTP/lifecycle набор без старого test_wishlist.py.
- 94 frontend tests и TypeScript/Vite/icon budget проходят. UI-код не менялся,
  добавлены две RU/EN регрессии состояния unknown.
- Ruff/Black/mypy (169 source files), handoff validate (130 задач) проходят.
- Mutation P1: возвращён старый bool(expiry/registrar) → настоящий DENIC
  parser/cache/DTO regression падает AssertionError (1 failed).
- Mutation P2: отключён fallback ветки клавиатуры → четыре long ASCII/IDN,
  RU/EN success sender-tests падают именно ValueError callback >64 до send.
  После восстановления защит все 85 HTTP/lifecycle tests снова зелёные.
- Полный unit run и PostgreSQL/Redis CI проверяются перед повторным submit;
  итоговые evidence будут записаны после их завершения.

Новых browser/production-проверок не заявляю: frontend отображение проверено
renderer tests с настоящими локалями, Telegram отправка — autospec Bot с
реальными клавиатурами. Предыдущий synthetic localhost smoke остаётся в
первом session-отчёте. Production-данные не читались, merge/deploy не было.
Workflow/VDS, auth/CORS, lockfiles, шрифт, schema и остальные задачи не менялись.

## Проверенный код и повторный submit

Полный локальный unit run: **1571 passed**.
Исправленный код `b93654cf836312493e62ff115c5a54e8892d1f7c` прошёл полный CI:
[CI 48207977166](https://github.com/nmetluk/whois-watcher/actions/runs/48207977166),
[Handoff 48207973208](https://github.com/nmetluk/whois-watcher/actions/runs/48207973208).
В фактических логах **1601 backend tests passed**, **94 frontend tests passed**.
Новая PostgreSQL DENIC fixture→parser→committed cache→оба GET regression
выполнена и прошла; прежние PostgreSQL Wishlist/cleanup и остальные regressions
сохранены. Ruff/Black/mypy/build/icon budget/handoff зелёные.

Повторный submit с этим session-отчётом успешно перевёл TASK-0107 в in_review
и записал validated_head_sha кода выше. Статус и evidence публикуются отдельным
коммитом; полный CI его SHA проверяется перед повторной передачей архитектору.
Submit ради SHA коммита статуса повторно не вызывается. Merge/deploy не было.
