# План развития Whois Watcher

**Принят владельцем:** 2026-12-08. **Статус:** реализация начата.
Все 19 рекомендаций из обсуждения приняты. Продукт остаётся бесплатным,
публичным и открытым по MIT; платных тарифов в этом плане нет.

GitHub — источник состояния. Статусы задач — в `handoff/INDEX.md`,
результаты — в PR и `docs/sessions/`. Этот документ фиксирует объём и
порядок, а не объявляет запланированные возможности готовыми.

## Основа и уже выполненное

TASK-0104 принят 2026-12-09: PR #66 / merge `89807bb` — добавление домена.
TASK-0105 принят 2026-12-09: PR #72 / merge `a424d87` — настоящие профиль,
настройки и существующие notification toggles/overrides.
TASK-0106 принят 2026-12-09: PR #74 / merge `f7a0670` — группы, membership и
серверный групповой фильтр.
TASK-0107 принят 2026-12-09 после исправления обоих P2: PR #76 / merge `5d0edf3` —
независимый Wishlist, сохранение его кэша и доставка по исходной подписке.
TASK-0108 принят 2026-12-10 после исправления CSV framing: PR #78 / merge `e91241e` —
file import и authenticated CSV export.
TASK-0109 принят 2026-12-10: PR #80 / merge `221023b` — серверная пагинация,
поиск и стабильная глобальная сортировка, UTC/health parity, App state/scroll.
TASK-0110 принят 2026-12-10: PR #82 / merge `582f824` — глобальные агрегаты,
StatsScreen, согласованные Calendar/Alerts read-сценарии без fake read-state.
Код включён в main; production deploy этими merge не выполнялся.
TASK-0134 принят 2026-12-10: PR #84 / merge `4de7754`, независимый аудит
завершённого WebApp 0104–0110 по AGENTS.md, заключение fix-then-go.
TASK-0135 принят 2026-12-10: PR #86 / merge `f6ea519` — patched Python
runtime/compatibility и shared RequestKey, F01 закрыт в коде main.
TASK-0137 принят 2026-12-10: PR #88 / merge `1d7d6f9` — общий domain ID
parser/guard и scoped detail/delete, F03 закрыт в коде main.
TASK-0136 принят 2026-12-10: PR #90 / merge `604ce32` — strict bulk contract,
scoped actual counts/atomic rollback/post-commit audit; active app cap P2
исправлен до merge. F02 закрыт в коде main.
TASK-0139 принят 2026-12-10: PR #92 / merge `9c79726` — runtime portfolio
contract/producer fixtures/error-retry-state guards; P2/P3 исправлены до merge.
F05 закрыт в коде main.
TASK-0142 принят 2026-12-10: PR #94 / merge `b734504` — shared Redis API
admission/atomic TTL budgets/controlled errors/owned RU-EN manual retry.
F08 закрыт в коде main.
TASK-0138 принят 2026-12-10: PR #96 / merge `e956013` — ADR047 durable intents,
SQL receipt/recovery/download eligibility/commit outcomes/ops health; followup
identity и diagnostics P2 закрыты до merge. F04 закрыт в коде main, exact-head
CI2095backend/345frontend зелёный.
TASK-0140 принят 2026-12-10: PR #98 / merge `bfb589e` — typed bounded batch SQL,
actual IDs/input order/quota/atomic T-C-I, cold10rows90→7 SQL; F06 закрыт в коде
main, CI2123backend/345frontend зелёный.
TASK-0141 принят 2026-12-10: PR #100 / merge `168ee19` — ESLint31/15→0/0,
обязательный lint0 CI и hook lifecycle fixes; F07 закрыт в коде main, exact-head
CI2123backend/380frontend +3VDS smoke зелёные. Все исходные F01…F08 закрыты.
TASK-0144 принят 2026-12-10: PR #102 / merge `88389d8` — patched Python dev tools,
full export6raw/4GHSA→0known на3.11/3.12, runtime pins+markers идентичны;
exact-head CI2123backend/380frontend зелёный.
TASK-0145 принят 2026-12-11: PR #104 / merge `1073f1e` — Node dev security/
compatibility,18 affected nodes/25GHSA→0known records; runtime5entries/browser
контракт/CI22 сохранены, exact-head CI2123backend/380frontend зелёный.
TASK-0146 принят 2026-12-11: PR #106 / merge `b1dadc3`, независимый audit main3fed1e8,
GO для проверенного remediation scope; два low findings оформлены отдельно.
TASK-0148 принят 2026-12-11: PR #108 / merge `105dcc4`, A146-01 закрыт в main:
active settings Limits/lazy fallback/public factories, CI2140backend/380frontend.
TASK-0149 принят 2026-12-11: PR #110 / merge `410f2ec`, A146-02 закрыт в main:
owned SDK disposers/React cleanup, CI2140backend/392frontend. Оба low146 закрыты.
TASK-0113 принят 2026-12-11: PR112 / merge `764889e`, все R113-01/02/03
исправлены;5nullable metadata fields/narrow writers/typed readonly RUEN/TZ/asOf,
bounded card/read guards. Exact-head CI2241backend/417frontend зелёный.
TASK-0114 принят 2026-12-12: PR114 / merge `d399e98`, final76eda05 все7checks
SUCCESS:2647backend/417frontend/25native; paired sealed release/manual backup/
journaled maintenance/private readiness/compatible app-static rollback. R114-01/
02 исправлены до merge; historical UNKNOWNs остаются отдельными.

TASK-0127 принята 2026-12-13, merge `d4773d8`. CI восстановил пустую и
заполненную базы PostgreSQL, сверил данные и подтвердил очистку. [PR #116](https://github.com/nmetluk/whois-watcher/pull/116).

TASK-0128 принята 2026-12-13, merge `7e84aab`. В CI проходят 18 сквозных сценариев WebApp на русском и английском. Проверка запуска браузера прошла на трёх VDS. [Приёмка PR #118](https://github.com/nmetluk/whois-watcher/pull/118#pullrequestreview-6317286328) · [Issue #119](https://github.com/nmetluk/whois-watcher/issues/119).

### Результаты аудита TASK-0129

Оба блокера выпуска, выявленные аудитом 13 декабря 2026 года, закрыты в `main`. После слияния PR #127 архитектор повторно проверил автоматический допуск и опубликованное руководство по обновлению и откату. Решение о выкладке для конкретной установки принимается отдельно. [Аудит](handoff/audits/AUDIT-2026-12-13-service-core.md) · [Повторная проверка](docs/sessions/2026-12-13_architect-task-0151-accepted-task-0152.md).

| Приоритет | Работа | Состояние |
| --- | --- | --- |
| P2 | [TASK-0150 — обязательные результаты CI](https://github.com/nmetluk/whois-watcher/issues/121) | Закрыта в main, [PR #126](https://github.com/nmetluk/whois-watcher/pull/126) |
| P2 | [TASK-0151 — руководство обновления и отката](https://github.com/nmetluk/whois-watcher/issues/122) | Закрыта в main, [PR #127](https://github.com/nmetluk/whois-watcher/pull/127) |
| P3 | [TASK-0152 — удаление ненужной зависимости orjson](https://github.com/nmetluk/whois-watcher/issues/123) | Закрыта в main, [PR #128](https://github.com/nmetluk/whois-watcher/pull/128) |
| P3 | [TASK-0153 — ограничение SQL-запроса поддоменами, видимыми в карточке](https://github.com/nmetluk/whois-watcher/issues/124) | [Назначена исполнителю](https://github.com/nmetluk/whois-watcher/issues/124#issuecomment-7686510832) |
| Эксплуатация | [TASK-0154 — диагностика сбоев Release CI](https://github.com/nmetluk/whois-watcher/issues/125) | Закрыта в main, [PR #129](https://github.com/nmetluk/whois-watcher/pull/129) |

История0111/
notification-clarity scope сохраняется без назначения сейчас. Production этими
merge не обновлялся; bootstrap/adoption/deploy/restore — отдельное поручение.
Conditional pytest/AnyIO cap147 и metadata143 сохраняются; scoped audit0 не
означает нулевой риск или production-ready.
TASK-0143 сохраняет metadata override removal, TASK-0147 — conditional pytest/AnyIO cap cleanup. Порядок исправлений — ACTIVE/STATE, каждый
таск назначается отдельно. Ранее принятый аудит TASK-0146 охватывал исправления WebApp. Для полного аудита service-core действует решение TASK-0129 выше. Очередь ведётся в handoff/ACTIVE.md.

Предварительный шаг выполнен: PR #62–65 сверены и слиты в main после
зелёного CI, их изменения уже применялись в production: запуск/безопасная раздача WebApp, IP/NS фильтр, обработка
частичных DNS-сбоев, smoke check и компактные иконки. Их код и проверки
должны сохраниться при объединении. Старые PR #44–48 не сливать автоматически:
часть их содержания уже консолидирована в TASK-0074 и последующих исправлениях.

Не повторять реализованные функции как новые: группы, Wishlist, импорт,
календарь, DNS report и SSL monitoring уже имеют основу. Первый этап завершает
пользовательские сценарии и исправляет реальные контракты frontend/backend.

## Полный согласованный объём

| № | Результат | Задачи | Готово, когда |
|---|-----------|--------|--------------|
| 1 | Полноценный WebApp | 0104–0110 | Добавление, настройки, группы, Wishlist, import/export, пагинация и статистика работают с реальными данными; success не имитируется toast'ом. |
| 2 | История было → стало | 0111 | Сохраняются old/new snapshot, время/источник и связь с доставкой; доступ только владельцу. |
| 3 | Подтверждение тревожных изменений | 0112 | Потеря записи/недоступность подтверждаются повтором или независимым источником; сетевой сбой не считается удалением. |
| 4 | Свежесть по подсистемам | 0113 | WHOIS/DNS/SSL/email показывают успешную/последнюю/следующую проверки и ошибку отдельно. |
| 5 | Единый выпуск | 0114 | Один Git SHA связывает backend, frontend и миграции; свежий backup gate, smoke и воспроизводимый rollback. |
| 6 | Профили уведомлений | 0115 | Пресеты применяются к домену/группе/новым доменам с preview изменений и сохранением overrides. |
| 7 | Плановые работы | 0116 | Временное приглушение переживает restart и автоматически восстанавливает прежние настройки. |
| 8 | Личный дайджест | 0117 | Дневная/недельная сводка обычных событий, срочные — по отдельной политике, без повторов. |
| 9 | Связанные события | 0118 | Несколько одновременных изменений объединены, отдельная история сохранена; корреляция не выдаётся за причину. |
| 10 | Инциденты и действия | 0119 | Принял/напомнить/ожидаемое изменение сохраняются в БД; read и resolved различаются. |
| 11 | HTTP/HTTPS monitoring | 0120 | Opt-in status/redirect/latency с ограничениями сети/SSRF/нагрузки и подтверждением сбоев. |
| 12 | Удобный массовый импорт | 0108, 0124 | Рабочая базовая загрузка, затем preview дубликатов/ошибок/поддоменов, группы/профили и безопасный undo batch. |
| 13 | DNSSEC/CAA monitoring | 0121 | Периодическое наблюдение дополняет разовый отчёт, отсутствие/невалидность/ошибка источника различаются. |
| 14 | Новые сертификаты CT | 0122 | Новые сертификаты/поддомены дедуплицируются, первая загрузка не рассылает историю. |
| 15 | ICS календарь | 0123 | WHOIS/SSL сроки экспортируются с устойчивыми UID и управляемым приватным доступом. |
| 16 | Командный портфель | 0125 | Приглашения, роли и ответственные с проверенной изоляцией; личные данные не раскрываются автоматически. |
| 17 | API и исходящие webhooks | 0126 | Scoped/revocable tokens, подпись, идемпотентность, ограниченные retries и сетевые ограничения. |
| 18 | Репетиция восстановления | 0127 | Дамп реально восстановлен в отдельную БД и проверен; проверка не ограничивается --list. |
| 19 | WebApp e2e | 0128 | Синтетический пользователь проходит реальные frontend/API/БД сценарии; production auth не ослабляется. |

## Очередь реализации

1. **Начало:** TASK-0104 — план и первый законченный add-domain flow.
   Исправить обнаруженные AddStatus/ARQ расхождения, дать рабочую форму,
   вход из списка/меню и возврат в обновлённый портфель.
2. **Завершение базового WebApp:** 0105–0110; вместе с ними 0113 (свежесть),
   0114 (единый выпуск), 0127 (restore drill) и 0128 (e2e).
   Затем **аудит 0129 в отдельной сессии**.
3. **Понятные уведомления:** история 0111 → подтверждение 0112 и профили
   0115 → плановые работы 0116, дайджест 0117, связанные события 0118 и
   инциденты 0119. Историю можно начать после первого WebApp flow;
   зависимости каждой задачи зафиксированы во frontmatter.
   Затем **аудит 0130 в отдельной сессии**.
4. **Расширение сервиса:** новые мониторинги 0120–0122, календарь 0123,
   smart import 0124 и интеграции/команды 0125–0126 после нужной основы.
   Затем **аудит 0131 в отдельной сессии**.

Работа последовательная, один task/branch/PR. Это не обещание реализовать
весь backlog за одну сессию. При изменении приоритетов сохраняем весь
согласованный объём и явный статус; недоделанное не помечаем done.

## Общие контракты готовности

- Реальное состояние БД/API; нет заглушек, фиктивного успеха и demo fallback.
- Auth/ownership/limits проверяются сервером. Все тексты через локали.
- Сбой источника не равен отсутствию записи; first-fetch не изменение;
  снимок события не заменяется более поздним кэшем.
- Настройки mute/профилей/окон/дайджеста имеют однозначный приоритет,
  переживают restart и проверяются общей матрицей событий.
- Async I/O, репозитории, spec/autospec, настоящие локали, real Postgres
  для миграций, frontend tests/build, полный CI и per-session отчёт.
- Любой production deploy/migration: свежий проверенный pg_dump,
  сохранённый релиз и проверяемый rollback; volumes не удаляются.
- Smoke/синтетические e2e не объявляются проверкой настоящего Android/iPhone.
  Проверка владельцем фиксируется отдельным результатом.

## Решения, которые оформляются до соответствующего кода

ADR нужны для модели history/retention, подтверждений/приоритетов событий,
единого выпуска, HTTP egress/SSRF, DNSSEC источников, ICS доступа, tenancy/RBAC
и API/webhooks. Открытые вопросы не блокируют TASK-0104: их решения будут
зафиксированы в ADR/STATE перед зависимыми задачами. Даты и оценки следующих
этапов уточняются после текущего инкремента и измерений.

Существующий TASK-0065 (офсайт/шифрование бекапов) остаётся в очереди и
связывается с restore drill; новый план не заменяет и не закрывает его.
