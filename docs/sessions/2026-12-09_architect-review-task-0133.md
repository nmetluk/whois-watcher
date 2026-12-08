# Архитекторское ревью TASK-0133

**Дата:** 2026-12-09 · **Роль:** архитектор · **Issue:** #68 · **PR:** #69.

Проверен head `3e6a72aba236d4d64f892b5df1c71c4c8773bade`.
[GitHub review](https://github.com/nmetluk/whois-watcher/pull/69#pullrequestreview-6250848521).

## Решение

Вернуть в ту же исполнительскую сессию для исправлений в том же PR.
TASK-0133 ещё не принят, merge не выполнялся. Роли используют один GitHub
account: формальный self-review Request changes недоступен, поэтому решение
о неприёмке зафиксировано review-комментарием и этим отчётом.

## Проверки и область ревью

Прочитаны реализация CLI, тесты, task, session-отчёт и изменения контракта.
CI точного head зелёный: [1274 tests / lint / types / WebApp build](https://github.com/nmetluk/whois-watcher/actions/runs/48177662439),
[handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48177662471).
Локально на этом SHA прошли 78 целевых тестов.

Дополнительные проверки используют временные git checkout/bare origin и
структурированные GitHub-фикстуры из тестового модуля; сетевых обращений
в GitHub или публикаций из них не было. Код проекта при ревью не менялся.

## Замечания перед merge

### P2 — tracked-симлинк не доказывает публикацию содержимого отчёта

`scripts/handoff.py:516–521`: safe_session проверяет расположение файла,
а ls-files — только tracked-путь. Tracked `docs/sessions/linked-report.md`
может указывать на ignored `docs/sessions/local-only.md` внутри того же
каталога. Git status чистый, ссылки/HEAD/CI корректны, но фактическое содержимое
отчёта отсутствует в GitHub. В воспроизведении submit вернул 0 и in_review.

Нужно отклонять такие симлинки/компоненты пути либо подтверждать публикацию
всей цепочки и конечного regular Markdown blob в проверяемом HEAD.
Требуется регрессия с актуальным SHA и неизменностью task/INDEX при отказе.

### P2 — два теста проходят из-за устаревшего PR SHA

`test_submit_rejects_ignored_untracked_report` сохраняет SHA до коммита
gitignore; symlink-путь `test_unsafe_sessions` коммитит ссылку после сохранения
SHA. GitHub mock затем возвращает старый head, поэтому отказ PR/HEAD
маскирует отсутствие проверок отчёта.

Mutation-проверка подтвердила:

- Без ls-files tracked guard тест ignored/untracked по-прежнему проходит.
- При пропуске safe_session symlink-тест по-прежнему проходит.
- В обоих случаях отказ происходит из-за несовпадения текущего HEAD и PR SHA.

Нужно обновлять SHA после всех fixture commit/push и проверять причину/этап
отказа. Удаление защищаемой проверки должно ломать соответствующий тест.

## Обратная передача

Замечания опубликованы inline в PR #69 и переданы той же исполнительской
сессии. Новая задача/PR не создаются; исправления входят в scope TASK-0133.
После исправлений нужны обновлённый session-отчёт, submit, полный зелёный
CI нового head и повторное ревью архитектором. Production не менялся.
