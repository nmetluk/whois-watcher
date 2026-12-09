---
id: TASK-0105
title: WebApp: реальные настройки и профиль
status: done
milestone: service-core
adr: ""
area: code
depends_on: [TASK-0104]
branch: task/0105-webapp-settings
owner: codex
session: docs/sessions/2026-12-09_task-0105-webapp-settings.md
pr: https://github.com/nmetluk/whois-watcher/pull/72
created: 2026-12-08
issue: https://github.com/nmetluk/whois-watcher/issues/71
validated_head_sha: 0923f974a3d3ac47b8114f3e8b3994dca93a6a8c
merge_commit: a424d873525f3ef0cb564137204ca6ed03688a5f
---

# TASK-0105 — WebApp: реальные настройки и профиль

## Цель и контекст

Подключить SettingsScreen к read/write API. Показывать настоящие настройки, сохранять язык, timezone, час рассылки и дни WHOIS/SSL с серверной валидацией.

Рекомендация принята владельцем 2026-12-08. Общий план и границы:
`PLAN_service_development.md`. Перед началом — свежий main и текущий код;
существующие API/подсистемы переиспользовать, заглушки не выдавать за успех.

## Файлы и критерии приёмки

src/bot/webapp/api.py; src/db/repositories/users.py; webapp/src/screens/MoreScreen.tsx; webapp/src/locales/

Неверные timezone/дни/типы дают 400, а не невалидную запись. Поле language соответствует ORM, без default_language drift. Перезагрузка сохраняет выбор. Данные профиля и счётчики не заменяются фиктивными значениями при ошибке.

## Проверки и выпуск

Тесты реальных контрактов, внутренние моки spec/autospec; минимум один
renderer-тест с настоящими локалями. Async I/O и БД только через репозитории.
При изменении схемы — миграция от актуального single head, round-trip на
Postgres; необходимость и схема фиксируются после чтения кода/ADR.
Ruff/Black/mypy, frontend build/test если затронут, полный CI, handoff validate.
Отчёт в docs/sessions; реальная проверка владельцем отдельно от автотестов.
Перед любым production deploy/migration — свежий проверенный ручной бекап,
снимок релиза и план отката. Один таск — одна ветка — один PR.

## Паритет с существующими настройками бота

В карточке домена завершить доступ к уже существующим WHOIS/SSL/DNS/email/
subdomain toggle'ам и overrides, включая mute_ip_same_ns. Использовать
явный серверный whitelist и репозитории; неизвестное поле не принимается
молча и не создаёт фиктивный success. Partial patch сохраняет остальные
настройки. Выбранный пользователем язык приоритетнее языка устройства;
Telegram language используется только как начальный fallback.


## Конкретизация контракта архитектором — 2026-12-09

Зависимость TASK-0104 принята: PR #66, merge `89807bbca245b6896a646c1da3c33830ccb43203`.
Стартовать от нового чистого main через claim; ветка `task/0105-webapp-settings`,
один новый PR. Не продолжать предыдущую task-ветку 0104.

### Найденные исходные дефекты

- GET /settings возвращает camelCase, POST принимает другой набор snake_case;
  language не сохраняется, а default_language не является колонкой User.
- POST не валидирует timezone/hour/days, неизвестные поля игнорируются с ok.
- SettingsScreen — заглушка; MoreScreen подменяет профиль фиктивными НМ/@user,
  получает не те поля из fetchSettings и показывает счётчики из пустого массива.
- DomainScreen изменяет только четыре WHOIS toggle; `/toggle` делает
  bool(data.enabled), превращая строку "false" в True. Домен читается прямым
  SQL в handler — при доработке перенести доступ в scoped repository/service.

### Пользовательские настройки

Канонический GET сохраняет существующие поля. POST partial patch принимает
те же имена; явная карта к ORM:

| JSON | User ORM | Валидация |
|---|---|---|
| language | language | ровно ru/en |
| timezone | timezone | распознаваемая IANA timezone/UTC |
| notifyHour | notify_at_hour | настоящий integer 0..23, не bool/строка/float |
| notifyDays | notify_days | 1..10 integer-значений, каждое 1..365 |
| notifySslDays | notify_ssl_days_before | те же правила дней |
| subdomainIntervalDays | subdomain_check_interval_days | integer 1..Limits.max_subdomain_check_interval_days |

Дни нормализуются в уникальный список по убыванию, как в bot settings.
Сохранить notify_days/notify_at_hour как явные legacy aliases текущего POST;
два aliases одного поля в запросе отклонять. default_language и любые другие
неизвестные/readonly поля — 400. JSON должен быть объектом с непустым patch.
Null для этих non-null User-полей запрещён. Ошибка любого поля (включая
timezone с пустым/абсолютным/traversal-подобным именем) — 400 до любых записей.
Никаких частично сохранённых валидных полей из невалидного запроса.
PATCH-ответ подтверждает фактически сохранённые нормализованные значения,
а не старый snapshot request.user. Повторный GET/новое открытие видит изменения.

GET дополняется явным profile DTO с реальными доступными данными текущего
пользователя и собственными domainsCount/wishlistCount. Данные профиля —
из User либо валидированного Telegram auth; отсутствующее имя/username не
заменяется выдуманным человеком. Счётчики — через scoped repositories, не
через первую страницу портфеля/пустой App.domains. Не возвращать ORM целиком,
контакты, notes или данные других пользователей.

Язык сохраняется в User.language и приоритетен при последующей загрузке.
Telegram language — только первоначальный fallback, не повод перезаписать
сохранённый язык. Новому пользователю можно задать поддерживаемый язык из
подписанного initData при создании; существующему не менять его автоматически.
При необходимости расширить auth DTO, не ослаблять подпись/TTL/auth-проверки.

### Доменные настройки и совместимость

Добавить явные GET/PATCH `/domain/{id}/settings` (тот же WebApp auth).
Согласовать PATCH с CORS/OPTIONS для настроенного origin, не ослабляя
подпись/TTL и не разрешая произвольные origins.
Канонический `settings` DTO использует следующие существующие ORM-имена;
они являются исчерпывающим whitelist, не произвольными SQL kwargs:

- WHOIS: notify_expiry, notify_ns_change, notify_registrar_change,
  notify_status_change, notify_registrant_change, notify_problem.
- Общий kill-switch: is_muted.
- SSL: track_ssl, notify_ssl_expiry, notify_ssl_change_issuer.
- DNS: track_dns, notify_dns_a_change, notify_dns_aaaa_change,
  notify_dns_ns_change, notify_dns_unreachable, mute_ip_same_ns.
- Email: track_email, notify_email_change.
- Поддомены: track_subdomains, notify_subdomain_new, notify_subdomain_removed.
- Overrides: notify_days, notify_ssl_days_override,
  subdomain_check_interval_override.

Boolean принимает только JSON true/false. Overrides дней — те же списки
либо explicit null для наследования User-default; интервал — допустимый
integer либо null. Отсутствие поля не меняет его, explicit false/null нельзя
терять при сериализации patch. GET возвращает raw settings и отдельные
фактические effective значения WHOIS/SSL дней и интервала, использующие
существующие приоритеты override → user default. Настройки расписаний/лимитов
и notification-задачи заново не проектировать.

Каждое чтение/изменение домена scoped по User.id + UserDomain.id; чужой или
несуществующий — 404, без изменений/утечки настроек. При выключении is_muted
индивидуальные флаги не сбрасываются. track_* и notify_* имеют разные смыслы.
Не писать кэш/общие настройки другого подписчика вместо его UserDomain.
Существующий `/toggle` сохранить для четырёх legacy key и общего WHOIS toggle,
но enabled валидировать строго; не менять его старый смысл на общий mute.
Доступ к БД — только repositories, бизнес-валидация — services, handler тонкий.

### UI и сохранение scope

Настройки из «Ещё» и профиль используют настоящий API: loading/error/retry,
контролы сохранения и подтверждение только после сервера. Не отправлять
пустые defaults до загрузки, сохранять ввод при ошибке, не показывать
фиктивный success или нулевой портфель вместо ошибки. Отправлять изменённые
поля; повторная отправка pending блокируется. Обновлённые язык/настройки
доступны после reload; locale для новых/изменённых экранов и add-flow берётся
из сохранённого выбора, а не только initDataUnsafe.language_code.

В карточке домена — все перечисленные переключатели/overrides с понятными
локализованными названиями, индикацией наследования и действием сброса к
пользовательским значениям. Значения проверять повторным API read; при ошибке
не оставлять ложное сохранённое состояние. Существующий дизайн/иконковый
сабсет/доступность сохранены, новые тексты через RU/EN locales.
Группы/Wishlist UI, импорт/экспорт, статистика, пагинация и новые профили
уведомлений TASK-0115 вне этой задачи. Платных тарифов не вводить.

### Проверки и обратная передача

- Реальные User/UserDomain и spec/autospec на границах; проверить whitelist
  против ORM колонок, без getattr fallback на переименованное поле.
- HTTP tests GET → PATCH → GET, каждый mutable field, partial patch,
  false/null/override reset, malformed JSON, неизвестные/readonly поля,
  bool-as-int/строки/float, границы дней/часа/интервала/timezone, auth/ownership.
  Невалидный mixed patch не должен менять ни одного поля.
- PostgreSQL integration round-trip User + UserDomain настроек и чужого
  владельца; сохранить существующие моки и migration smoke отдельно.
- Frontend tests загрузки, сохранения/reload, error+retry, pending, настоящих
  RU/EN текстов и приоритета сохранённого языка при другом языке устройства;
  чтение реального профиля/счётчиков и controls доменных overrides.
- Сохранить регрессии add-flow и 82 handoff-теста, VDS CI и frontend tests/build;
  Ruff/Black/mypy, полный PostgreSQL/Redis CI, handoff validate.
- Новый session-отчёт, submit с текущим SHA, CI финального коммита статуса;
  вернуть PR архитектору без самостоятельного merge или production deploy.

Миграция не ожидается: нужные User/UserDomain поля уже существуют. Если
возникает необходимость новой схемы/семантики — зафиксировать вопрос
архитектору до изменения. Не читать production БД ради тестовых данных.
