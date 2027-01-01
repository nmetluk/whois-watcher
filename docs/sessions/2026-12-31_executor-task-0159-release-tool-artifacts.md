# TASK-0159 — артефакты закреплённых инструментов Release

[Назначение](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8246028514) ·
[Claim](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8246053369) ·
[Карточка](../../handoff/tasks/TASK-0159-release-tool-artifacts.md).

База `44aa8a6`, отдельная чистая ветка `task/0159-release-tool-artifacts`, hooks
установлены. Активные workflows и прямой Release сохранены. Реализация
берёт pins из main. Повтор прямой загрузки остаётся только у BuildKit.
Ветки #140 и #132, окружения, секреты, хосты, кеши, зависимости и production
в работу не включались.

## Привязка и проверка

- Pinset — SHA-256 от ASCII JSON с `sort_keys=True`, разделителями
  `(",", ":")` и без перевода строки. В корне `platform: linux/amd64`
  и список `tools` в порядке Buildx, BuildKit, Compose. Каждый элемент
  содержит `label`, `url`, `size`, `sha256`. Для принятых pins
  `75c892132982dd0d23ad0900807d0ae84e670a1ed7ca9c891d2d8ff3a357db79`.
  [Тест и код](../../tests/unit/test_release_tool_artifacts.py).
- Поиск запрашивает ID по точному пути будущего workflow в каноническом
  репозитории и ограниченную страницу успешных ручных запусков. В каноническом
  ответе REST нужны поля workflow_id/path, repository.id/head_repository.id,
  head_branch, event/status/conclusion, head_sha и run_attempt. Связь artifact
  с run проверяется по вложенным полям workflow_run. Это поле не содержит
  attempt. Для выбранного набора используются точные имена с суффиксом попытки
  и независимое окно успешного `Prepare release tools` из endpoint jobs
  этой попытки. В `created_at` артефакт должен попасть в это окно. Название
  само по себе источник не доказывает. В metadata-only проверке существующего
  CI endpoint jobs вернул run_id/run_attempt/head_sha/head_branch и пару
  started_at/completed_at. Сохранены проверки полной страницы для каждого run,
  дублей, сроков и совпадения pinset. Сборка набора из разных запусков или
  попыток невозможна. [Workflow runs](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow)
  · [Artifact REST schema](https://docs.github.com/en/rest/actions/artifacts#list-workflow-run-artifacts)
  · [Jobs по попытке](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt).
- Токен передаётся только запросам REST. При явном включении он извлекается
  до работы с дочерним окружением. Штатный запуск не строит REST-клиент.
  Вторая HTTPS-сессия открывается явным запросом с разрешённым storage-host,
  без Authorization и автоматических редиректов. Таймер выбора — ранняя
  отсечка на 10 с внутри исходных 180 с. После выбора остаётся ровно остаток
  исходного окна, повторного поиска нет. При чистом промахе используется
  прямой путь. После выбора ZIP ошибка не меняет источник.
  [REST download redirect](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact)
  · [Сеть self-hosted](https://docs.github.com/en/actions/reference/runners/self-hosted-runners#communication-between-self-hosted-runners-and-github).
- Закреплённая версия upload-artifact v7.0.2 на
  `cf430e030ddbb5b0abf93d22962f4752f3646cd9` использует artifact 6.3.1,
  archiver 7.0.1 и zip-stream 6.0.1. При уровне 0 и без forceZip64 zip-stream
  выбирает STORE. Код допускает ZIP32 одного файла без комментария, в том числе
  потоковый data descriptor. Центральная директория ограничена до разбора,
  физический размер записи сверяется с ZIP-метаданными. После проверки REST
  длины и SHA-256 верифицируются независимые исходные pins. Точные местные
  имена, права и временные файлы управляются потребителем. Связка проверена
  реальными синтетическими ZIP; байты из будущего Actions workflow, доступ
  на VDS и fork в этой фазе не измерялись.
  [Action](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/action.yml)
  · [Lock action](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/package-lock.json)
  · [Источник zip-stream](https://github.com/archiverjs/node-zip-stream/blob/6.0.1/index.js)
  · [Python ZIP](https://docs.python.org/3.12/library/zipfile.html).

## Локальные проверки

Frozen Python 3.11.15 и 3.12.13, `tests/unit/test_release_*.py` на каждой
версии — 607 passed, 23 Linux-only skipped на macOS. Целевой срез bootstrap
и artifacts — 105 passed, включая 65 новых случаев. Mypy src (220 файлов),
Ruff, Black, hooks, handoff validate (156 задач) зелёные.
`git diff --exit-code origin/main -- .github/workflows uv.lock` прошёл.

Проверены независимая подготовка, обычные и потоковые ZIP, различение двух
хешей, отказ по происхождению, TLS redirect policy и отсутствие token в
запросе storage и процессе плагина, лимиты времени и байтов, запрещённые
типы member, отсутствие fallback после выбора и отмена при чтении и
публикации. Реальная Compose-развилка проверена с autospec на границах
Docker и синтетическими байтами. Шесть однофакторных мутаций в памяти
дали шесть целевых отказов: утечка token в окружение, пропуск временной
привязки попытки, пропуск хеша ZIP, пропуск хеша файла, допуск ссылки,
сброс общего окна при промахе. Мутации в git не включены.

Реальные подготовка/скачивание артефактов и включение требуют отдельного
решения по защите main, environment, правам, квоте и проверкам на VDS/fork.
[Шаблоны и условия](../ci-runners.md#подготовка-закреплённых-инструментов-release-task-0159).

Коммит реализации `0e3eb6910b4edff5e9502d86a7bc6bc7f19a305f`. Полный CI на штатном прямом пути проверяется отдельно.
