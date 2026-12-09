# Ревью TASK-0107 — два P2, возврат того же PR на доработку

**Дата:** 2026-12-09 · **Роль:** архитектор · **PR:** #76 · **Issue:** #75.
Проверен head `2e1f39e7d404582c38fe4ce91b9b8ff974c8febf`.
[Review с inline-замечаниями](https://github.com/nmetluk/whois-watcher/pull/76#pullrequestreview-6252705722).
Задача пока не принята, merge не выполнялся.

## Что проверено

Прочитаны service/DTO, repository/API и frontend diff, lifecycle изменений
sender/check_domain/cleanup, unit/integration/frontend tests и session отчёт.
[Полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48205656160)
точного SHA успешен: 1579 backend, включая оба новых PostgreSQL integration
tests, 92 frontend, Ruff/Black/mypy (169 source files), build.
[Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48205656144)
зелёный. Локально повторены 75 Wishlist/backend lifecycle-тестов и все
92 frontend-теста (10 файлов) — проходят, но два сценария ниже не покрыты.

## P2 — ложное отсутствие регистрации в новом DTO

Настоящая репозиторная fixture `tests/fixtures/whois/example_de.txt`, вызов
`parse_whois_text(text, "example.de")`:

- parser.is_registered=True;
- expires_at=None, registrar=None;
- status=["connect"], nameservers и updated_at присутствуют.

После переноса тех же полей в настоящий WhoisCache с fetched_at и
last_successful_fetch_at текущий `wishlist_dto` возвращает isRegistered=False,
noData=False. WishlistScreen показывает «Последняя успешная проверка не
обнаружила регистрацию». Это зарегистрированный домен с ограниченным WHOIS,
а не подтверждённое отсутствие регистрации.

Причина — `bool(cache.expires_at or cache.registrar)` после проверки timestamp.
Timestamp подтверждает успешность fetch, но в WhoisCache нет отдельного
сохранённого is_registered. В неоднозначном случае нужен unknown/null;
False допустим только при достоверном явно сохранённом подтверждении.
Новая схема для консервативного unknown не требуется. Нужны настоящая
fixture→parser→cache→DTO/GET и UI regressions; synthetic state=free тест
сейчас закрепляет неверное предположение.

## P2 — длинный исходный поддомен ломает отправку уведомления

Синтетический FQDN `'a'*50 + '.example.com'` (62 ASCII символа) принимается
настоящим wishlist_domain, WHOIS-родитель — example.com. После исправления
идентичности enqueue передаёт этот исходный FQDN в sender. Настоящая
`_build_keyboard` вызывает WishlistAction.pack и получает ValueError:
callback `wish:track:<FQDN>` превышает 64 байта. Dismiss payload также длинный.

Повторён полный send_wishlist_available_notice с настоящей клавиатурой,
User ORM и autospec repositories/Bot. Получены ValueError до send_message,
Bot.send_message await_count=0, mark_notified await_count=0. Ошибка возникает
до try отправки; сообщение вообще не доставляется. Для короткого родителя
example.com клавиатура собирается (22/24 байта), что объясняет отсутствие
ошибки в прежнем parent-only пути и текущих коротких тестах.

Точный sub.domain для exists/mark_notified сохраняется. Требуется клавиатура
с callback_data ≤64 байт; для непомещающегося payload архитектор допускает
локализованный текстовый путь к /add с короткой клавиатурой. Не ограничивать
валидные домены и не пропускать уведомление. Нужны sender-level tests без
мока клавиатуры: длинные ASCII/IDN, RU/EN, byte lengths, success и failed send,
удаление только точной подписки после успешной отправки.

## Передача

Оба P2 опубликованы в PR и уточнены в каноническом TASK-0107. STATE/ACTIVE
назначают продолжение той же ветки `task/0107-webapp-wishlist` / PR #76.
Новый claim/ветку/PR не создавать. Интегрировать документы актуального main,
status in_review→claimed, исправить, обновить session, пройти полный CI,
submit и CI отдельного коммита статуса, вернуть на повторное ревью.
TASK-0108 не назначалась. Код в архитекторской сессии не менялся;
production deploy/миграций и чтения production данных не было.
