# TASK-0108 — исправление CSV framing после ревью

Продолжение PR #78 в `task/0108-webapp-import-export`, без нового claim/PR.
Актуальный main `a00bb0f` интегрирован обычным merge; CLI перевёл задачу
из in_review в claimed. Чужие checkout сохранены.

## Причина и исправление

[Архитекторский P2](https://github.com/nmetluk/whois-watcher/pull/78#pullrequestreview-6269546663):
`str.splitlines(keepends=True)` ошибочно превращал U+2028, U+2029, U+0085,
VT и FF внутри CSV note в границы записей. Из корректной одной строки
экспорта импорт мог создать дополнительный домен из заметки.

CSV теперь читается через `io.StringIO(text, newline="")`: framing,
определение первой строки и подсчёт физических строк используют только
CR/LF boundaries. Текст ячеек сохраняется; TXT splitlines policy прежняя.
Comments вне quoted records, multiline, delimiters, positions, limits,
formula protection и общий /download renderer сохранены.

## Проверки

- Реальный UserDomain → renderer → стандартный csv.reader → parser:
  пять разделителей, одна запись/8 колонок, исходная note, позиция 2,
  лимит в одну запись без truncation.
- Literal external CSV: все пять разделителей × comma/semicolon/tab.
- Production root/subapp HTTP export → multipart import: только исходный
  домен, total/already_tracked/imported=1, added/added_pending=0,
  без новых записей и queue jobs. ORM/autospec границы сохранены.
- PostgreSQL regression: commit → новый AsyncSession → HTTP round-trip →
  новый AsyncSession, точный исходный набор и note, Wishlist пуст,
  queue не вызывалась (выполнение подтверждается полным CI ниже).
- Mutation: возврат только старого iterator в `_csv_lines` дал **10 failed**
  в renderer/parser и production-root HTTP регрессиях именно из-за лишнего
  домена/total. После восстановления **88 passed** в этих двух файлах.
- Целевые parser/HTTP/download/CSV/add: **142 passed**.
- Полный локальный unit suite: **1659 passed**; frontend: **107 passed**,
  production build успешен. Ruff/Black, mypy (171 source files), handoff
  validate прошли.

Изменение только backend framing и его регрессий. Workflow/VDS routing,
frontend CI, модель данных и семантика других задач не менялись.
Production данные не использованы, deploy/merge не выполнялись.
Новая реальная мобильная проверка не заявляется; ограничения layout smoke
из исходного session-отчёта остаются в силе. Открытых вопросов нет.

## Публикация и CI

Полный CI кода, повторный submit и отдельный CI финального коммита статуса
проверяются перед передачей архитектору; ссылки будут добавлены ниже.

Код `fdec877938659fe5ea6beedd7ef672882c87c7b7` прошёл полный
[CI 48411928364](https://github.com/nmetluk/whois-watcher/actions/runs/48411928364)
и [Handoff 48411928531](https://github.com/nmetluk/whois-watcher/actions/runs/48411928531).
Логи подтверждают **1695 backend tests passed**, **107 frontend tests passed**,
включая все пять новых PostgreSQL separator cases. Повторный submit успешен:
TASK-0108 in_review, validated_head_sha — код выше. Статус и это evidence
публикуются отдельным коммитом; его полный CI проверяется перед передачей.
Submit ради SHA коммита статуса повторно не вызывается.
