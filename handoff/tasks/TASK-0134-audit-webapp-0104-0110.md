---
id: TASK-0134
title: Аудит: WebApp 0104–0110
status: done
milestone: webapp-core-audit
adr: ""
area: audit
depends_on: [TASK-0104, TASK-0105, TASK-0106, TASK-0107, TASK-0108, TASK-0109, TASK-0110]
branch: task/0134-audit-webapp-0104-0110
owner: codex
session: docs/sessions/2026-12-10_task-0134-webapp-audit-resume.md
pr: https://github.com/nmetluk/whois-watcher/pull/84
created: 2026-12-10
issue: https://github.com/nmetluk/whois-watcher/issues/83
validated_head_sha: 25bce65d84100dcab698b24a08dede36b4d079de
merge_commit: 4de7754767fcf2b60b68be77e601daa3e30b180b
---

# TASK-0134 — отдельный комплексный аудит WebApp 0104–0110

## Основание и состояние

Назначение — [Issue #83](https://github.com/nmetluk/whois-watcher/issues/83).

AGENTS.md/CLAUDE.md/handoff README требуют отдельную аудиторскую сессию
после каждого крупного раздела. WebApp 0104–0110 принят в main, последняя
приёмка — PR #82, merge `582f824f95bb5a290d76e678baf94961e8cbe259`.
Этот аудит — ближайший gate перед продолжением новых фич; общий аудит
service-core/release TASK-0129 с его будущими зависимостями сохраняется.
Все 19 принятых рекомендаций и TASK-0111…0131 остаются в плане.

Выполнить в отдельной свежей сессии, не в сессии автора реализации.
Роль исполнителя здесь — аудитор. При первом запуске: clean clone актуального
main, hooks и claim --owner codex. При возобновлении применять раздел ниже:
существующая ветка `task/0134-audit-webapp-0104-0110`, один PR.
Сохранить прежние checkout. Проверять актуальный GitHub/code, а не только
предыдущие отчёты и зелёные checks. Точный базовый commit зафиксировать
в отчёте; изменения main за время аудита не объявлять проверенными автоматически.

## Объём

Прочитать AGENTS/CLAUDE, workflow/ACTIVE/STATE, PLAN_service_development,
спецификации 0104–0110, review/приёмки и PR #66/#72/#74/#76/#78/#80/#82.
Изучить API/subapp/auth, frontend api/contracts/App/screens, связанные
services/repositories/models/parser/export/ARQ DI и CI/deployment docs.
Предыдущие исправления (DENIC, callback64 bytes, Unicode CSV framing,
IP/NS/DNS partial failures и безопасная static WebApp раздача) не потерять.

Проверить минимум следующие направления:

1. Корректность защитных проверок по исходному коду и обычным тестам:
   authenticated root+subapp routes, проверка подписи/срока тестового initData,
   user ownership на обоих концах связей, ID validation, одинаковые ответы
   для отсутствующих/чужих записей, literal search и безопасный CSV export,
   multipart/body/record caps/chunked upload, transaction rollback при queue/DB
   failure, safe filenames/HTML/static paths/CORS. Проверить публичные ошибки/
   logs на отсутствие secrets/notes/WHOIS контактов. Не публиковать реальные
   user domain/ID/контакты или production runtime metrics.
2. Architecture/anti-drift: тонкие handlers/репозитории/async DI, настоящие ORM
   поля и spec/autospec, единые UTC/PSL/parent-vs-original caches/query predicates/
   SQL-Python health, Wishlist независим от tracked/groups. Типы и runtime DTO
   должны совпадать с настоящими endpoint responses; side effects только после
   подтверждённого commit, отсутствие fake success/подставных id/counts.
3. Performance: большой synthetic portfolio и import, event loop blocking,
   bounded rows/query counts/no N+1, SQL count/order до pagination, стабильные
   ties и индексы/EXPLAIN на реальном PostgreSQL. Измерения только synthetic,
   без fragile wall-clock CI threshold и 50k одиночных INSERT/HTTP.
4. Tests/UX: реальные entry paths через root/subapp + App, RU/EN/saved language,
   loading/error/empty/pending/retry/malformed/late/unmount guards, back/page/
   scroll, counters после mutation, null links/unknown caches/ambiguous WHOIS.
   Проверить силу регрессий, не только test counts. Для спорного поведения —
   ссылки на код и результаты обычного локального regression test, без
   нагрузочных или эксплуатационных демонстраций.
   Mobile-width localhost smoke допустим с synthetic данными; реальный
   Telegram Android/iPhone не объявлять проверенным без наблюдения.
5. Dependencies/supply chain: текущие uv.lock/package-lock и используемые
   Python/Node/CI pins; выполнить доступные audit инструменты на текущем lock,
   классифицировать runtime/build/dev/CI exposure. Исторические 18 tooling
   advisories при 0 runtime в TASK-0104 — вход аудита, не текущий результат.
   Проверять актуальные advisories по первичным источникам и сопоставлять
   версии/использование с lockfile/кодом. Демонстрации эксплуатации не нужны;
   версии/зависимости самостоятельно не обновлять. Отделить наличие advisory
   от подтверждённого использования затронутой функции.
6. Cross-platform/docs/operations: pathlib/stdlb handoff, Windows/macOS/Linux
   обязательный путь, кодировки/newlines, документация release/backup gate,
   реальные release/deploy ограничения, VDS routing/forks/read-only permissions/
   tmpfs/random ports/timeouts. Проверять текущую конфигурацию read-only,
   не менять runner policy/секреты/production и не запускать deploy/миграции.

## Артефакты и правила findings

- Заполнить `handoff/audits/AUDIT-2026-12-10-webapp-0104-0110.md`: audited SHA,
  scope, методика/команды/результаты, security/architecture/performance/tests/
  dependencies/cross-platform/docs, конкретные limitations и решение
  go/fix-then-go/stop. Указать, что входит в принятое поведение и что не
  реализовано по плану (history/freshness/ICS/read receipts) без выдачи
  каждой будущей фичи за новый дефект.
- На каждый подтверждённый finding: severity + path/line/SHA + trigger +
  actual/expected impact + проверяемая ссылка на код/обычный тест + remediation/проверка. Не записывать предположения как доказанные дефекты. Возможные
  проблемы без достаточных доказательств — отдельно unresolved с ограничением.
- Каждый новый finding превращается в отдельный open task через handoff.py
  new (заголовок/slug/area/depends и конкретные scope/tests/DoD/severity/ссылка
  на audit); сформировать tasks в том же audit PR, не claim/implement их.
  Если уже существует подходящая задача — сослаться на неё и объяснить связь,
  не создавать дубли и не менять её статус/очередь. INDEX пересобрать CLI.
  При нуле findings прямо зафиксировать это и границы доказательства.
- Отдельный session в docs/sessions с audit path, точными командами/evidence
  и оставшимися вопросами. Вопрос, требующий решения архитектора, отразить
  в audit/session и секции STATE, не переписывая ACTIVE/принятый план.

## Границы и обратная передача

Это audit-only PR: отчёт/постановки/INDEX/session, без правок src/webapp
продукта, workflows, lockfiles, схемы/миграций, auth/CORS/TTL и секретов.
Обычные регрессионные тесты можно выполнять в собственном clone/временной
БД с синтетическими фикстурами, методику описать в git. Рабочие копии других
сессий не изменять. Прежние экспериментальные скрипты не запускать.

Проверки: релевантные обычные локальные regression tests, frontend test/build,
полный CI PostgreSQL/Redis на точном head, handoff validate/INDEX, локальные
Markdown links, git diff --check и hooks. Если инструмент недоступен — честно
отметить, не подменять доказательство старым отчётом. Не писать одинаковый
полный test run несколько раз без причины.

Отчёт ещё не означает приёмку этапа/production-ready; критичные/high findings
исправляются отдельными назначениями перед gate. После зелёного CI кода/docs —
submit TASK-0134 --pr URL --session PATH, отдельный status commit, проверить
CI его SHA и вернуть PR архитектору. Самостоятельного merge/deploy, чтения
production данных/ручного Telegram через реальные credentials и старта
TASK-0111/других fixes нет. Следующий порядок определит архитектор по аудиту.


## Возобновление после прерванной сессии — 2026-12-10

Владелец поручил проверить постановку и запустить новую сессию TASK-0134.
Предыдущая сессия завершилась системным сообщением о возможном киберриске;
конкретный фрагмент не указан. Это не заключение аудита и не доказательство
дефекта продукта. Ниже зафиксированы уточнённые границы продолжения.

Это проверка качества и корректности принадлежащего владельцу репозитория
`nmetluk/whois-watcher`: чтение кода, сопоставление контрактов, существующие
unit/integration/frontend tests и обычные небольшие тестовые фикстуры.
Новые эксплуатационные демонстрации, сценарии истощения памяти/CPU,
compressed-body stress и проверки внешних/production систем не поручены.
Проверки зависимостей ограничены advisory/lockfile/кодом, без выполнения
примеров эксплуатации. Обнаруженный риск достаточно описать со ссылкой на
код/первичный advisory и отметить недостающую проверку. Недоступные проверки
остаются явными ограничениями; защита среды продолжает действовать.

Claim уже опубликован: `50399fcbe3d25e03032df9b62f80accf4cc2b85d`,
ветка `task/0134-audit-webapp-0104-0110`, status claimed. Повторный claim,
новая task-ветка или дублирующий Issue не нужны; PR пока не открыт.
В собственном чистом clone получить существующую ветку, установить hooks,
интегрировать актуальный origin/main обычным merge без переписывания истории.
Сохранить audited base SHA; административные изменения постановки отделить
от изученного продуктового кода.

Незавершённые материалы находятся в `/tmp/ww-audit-0134-fn3e2ZUo`:
изменённый audit report/INDEX и черновики TASK-0135…0142; дополнительно есть
`/tmp/ww-audit-0134-report.md`. Разрешено только прочитать и перенести нужные
документы в свой clone. Не считать черновые severity/findings проверенным
результатом: сверить их с кодом и обычными тестами, убрать лишние детали
экспериментальных сценариев, явно разделить наблюдения/предположения.
Старые scripts из /tmp не запускать. Исходные материалы оставить нетронутыми.
Номера 0135…0142 уже заняты локальными draft-файлами: не создавать другие
задачи с теми же номерами. Перед публикацией сверить GitHub на новые задачи.

Результат остаётся audit-only PR с отчётом/обоснованными follow-up tasks,
новым session, validate/CI/submit по существующему workflow. Исправление кода,
production deploy и новые фичи не поручены. При повторном ограничении среды
записать точный остановленный шаг/ограничение и вернуть доступный результат
в GitHub; не искать способ отключить или обойти защиту.
