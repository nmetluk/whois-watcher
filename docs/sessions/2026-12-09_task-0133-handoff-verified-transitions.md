# TASK-0133 — проверяемые переходы handoff

Исполнитель: Codex. Основание: [Issue #68](https://github.com/nmetluk/whois-watcher/issues/68),
`handoff/tasks/TASK-0133-handoff-verified-transitions.md`. База: main `8d7665f`.
Ветка: `task/0133-handoff-verified-transitions`. Production, код бота,
схема БД и runner-службы не менялись. Merge выполняет архитектор.

## Изменения

- Claim проверяет однозначность задачи, open без owner/branch, зависимости,
  чистый main, успешный fetch и точное совпадение origin/main; существующая
  локальная/удалённая task-ветка и `--no-git` приводят к отказу. Ветка создаётся
  до записи claimed. Файлы заменяются атомарно по одному; при исключении
  восстанавливаются bytes task/INDEX. Созданная ветка сохраняется для разбора.
- Submit и status in_review используют общий путь: безопасный tracked Markdown
  session, чистая task-ветка, опубликованный HEAD, правильный открытый non-draft
  PR и зелёные checks точного SHA. GitHub API читается через gh с пагинацией;
  дополнительно проверяются commit statuses и неизменность PR после checks.
- Обязательные WebApp/backend/handoff checks требуют success. Для optional
  check-runs разрешены neutral/skipped; pending/cancelled/failed блокируют сдачу.
- Done/status done проверяют настоящий merge PR и сохраняют merge_commit.
  Переходы ограничены, blocked требует reason, выход убирает старую причину.
- Offline validate проверяет циклы, self-reference, дубли, ветки, session,
  SHA и INDEX. Точные прежние исключения ADR/audit/нестандартных веток
  зафиксированы в LEGACY_FIELDS; они не действуют в новых переходах.
  Исторические done без PR/SHA не переписаны и не выдаются за новую проверку.
- Обновлены handoff README, workflow, старт исполнителя и шаблон task.

## Проверки

Поведенческие тесты используют настоящие временные git checkout/bare origin,
структурированные JSON-ответы GitHub и spec/autospec на границах мокирования.
В них нет внешней сети, GitHub push или настоящих Issue/PR. Проверяются
успешный claim через реальный CLI/argparse, отказы без изменения bytes,
ошибки записи/git/gh/auth/network, submit/done и их status-alias, CI/SHA,
небезопасные/неопубликованные отчёты, legacy и повторные вызовы.

Локально прошли 78 целевых тестов и 1250 unit-тестов, Ruff для scripts/handoff.py
и src/tests, Black для изменённых файлов и src/tests, mypy src (164 файла),
pre-commit и offline validate (102 задачи). Первоначальный общий unit-прогон
в sandbox имел 11 ошибок: запрет bind localhost в существующих WebApp smoke
тестах и последующие resource warnings. Повторный запуск с разрешённым
localhost завершился 1250 passed. Полный PostgreSQL/Redis прогон выполняет
действующий CI на VDS; ссылки на прогоны последнего head передаются в PR.

## Границы и решения для ревью

- Claim — локальная проверка, не распределённая блокировка. Нужен commit/push;
  независимые checkout могут одновременно пройти проверку свободной ветки.
- Rollback относится к исключениям записи, не к аварийному завершению процесса
  между двумя заменами файлов. При полном отказе диска восстановление также
  может оказаться невозможным; CLI не сообщает успех.
- validated_head_sha относится к коду до коммита статуса. После submit статус
  коммитится/пушится один раз, затем проверяется CI нового SHA. Не повторять
  submit только ради обновления свидетельства. Архитектор проверяет последний
  head независимо от сохранённого SHA; CLI не мержит PR и не закрывает Issue.
- Локальная исходная рабочая копия со старой веткой и незакоммиченным AGENTS.md
  сохранена; задача выполнена в отдельном чистом clone.

Открытых архитектурных вопросов нет. Дополнительного назначения не брал.

При публикации GitHub отклонил изменение workflow: доступный OAuth credential
не имеет workflow scope. Необязательное изменение path-фильтра существующего
handoff workflow исключено до публикации; набор CI и пул VDS не менялись.
Основная реализация и тесты не требуют этого разрешения.

## Сдача на ревью

[PR #69](https://github.com/nmetluk/whois-watcher/pull/69) открыт без merge.
Новый `submit` успешно проверил настоящий GitHub PR/CI на
`98cb677d9643639fce2be79325f5607b6be9b7fe`, записал PR/session/validated_head_sha
и перевёл только TASK-0133 в in_review; INDEX обновлён тем же CLI.

На этом SHA: [полный CI](https://github.com/nmetluk/whois-watcher/actions/runs/48176945821)
успешен, **1274 теста** с настоящими PostgreSQL/Redis, WebApp build,
Ruff/Black/mypy; [handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48176945702)
тоже успешен. После коммита статуса исполнитель проверяет новый head через
[checks PR](https://github.com/nmetluk/whois-watcher/pull/69/checks) и передаёт
архитектору конечный SHA и ссылки на прогоны, не обновляя validated_head_sha
по кругу. Merge и production deploy остаются за отдельным поручением.

## Доработка по архитекторскому ревью — 2026-12-09

[Review 6250848521](https://github.com/nmetluk/whois-watcher/pull/69#pullrequestreview-6250848521)
выявило два P2 на первоначальном head 3e6a72a: tracked symlink на ignored
локальную цель принимался как опубликованный отчёт; два отрицательных теста
маскировали отключение защиты устаревшим PR SHA после fixture commit/push.
Новая регрессия до исправления воспроизвела успешный submit/in_review для
`linked-report.md -> local-only.md` при отсутствии цели в HEAD.

Исправление: safe_session отклоняет любой symlink-компонент относительного
пути, включая сам Markdown-файл и ссылки на цели внутри docs/sessions.
Проверка tracked-файла сохраняется. Добавлены четыре сценария: symlink-файл
и symlink-каталог, каждый с ignored либо опубликованной целью. Фикстуры
проверяют mode 120000 ссылки, наличие/отсутствие цели в Git HEAD и совпадение
локального/удалённого SHA; отказ должен быть именно `session: symlink`, а
bytes task/INDEX — остаться прежними.

В прежних unsafe-session и ignored-report тестах SHA теперь берётся после
всех fixture commit/push, дополнительно проверяется конкретная причина
отказа. Проверены аналогичные setup-пути: сценарий unpublished HEAD также
получает свежий SHA в PR/check mocks, чтобы при отключённой проверке origin
он не проходил из-за другого PR/HEAD mismatch.

После исправления **82 целевых теста проходят**. Mutation-проверка выполнена
временной заменой каждой защиты с запуском отдельной регрессии; исходник
после каждого прогона восстановлен. Все четыре мутации обнаружены: submit
возвращал 0, а соответствующий тест падал на `assert 0 != 0` (не на ошибке
фикстуры, git или pytest).

| Временно отключённая защита | Тест, который стал красным |
|---|---|
| `git ls-files --error-unmatch session` | `test_submit_rejects_ignored_untracked_report` |
| вызов `safe_session` в submit (заменён передачей пути) | `test_unsafe_sessions[docs/sessions/link.md]` |
| `candidate.is_symlink()` с отказом в safe_session | `test_submit_rejects_symlink_report_components[False-file]` |
| сравнение SHA HEAD и origin в submit | `test_submit_failures_preserve_bytes[unpublished]` |

Мутабельные изменения и локальные тестовые Git-репозитории не публиковались.
Проверки после восстановления: Ruff/Black scripts/handoff.py и src/tests, mypy src,
offline validate; результаты полного CI и повторного submit передаются в PR.
Правка остаётся в той же task-ветке и PR #69. Workflow, VDS, production и
чужие task-файлы не менялись; merge не выполняется.

Повторный submit успешно проверил исправления на
`ffa7ea7a4a6988b3ae8e80d49348ad830064a98c` и снова записал in_review через CLI.
[CI исправлений](https://github.com/nmetluk/whois-watcher/actions/runs/48180017153):
**1278 passed**, WebApp build и Ruff/Black/mypy успешны;
[handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48180017097)
также успешен. После отдельного коммита статуса проверяется CI последнего
SHA в PR #69; validated_head_sha больше не обновляется ради коммита статуса.
