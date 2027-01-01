# CI на личных VDS

Три Linux x64 runner'а этого репозитория объединены общей меткой
`whois-watcher-ci`. Имена в GitHub: `runner-github-whois-watcher`,
`runner-github2-whois-watcher`, `runner-github3-whois-watcher`.
Каждый выполняет одну задачу одновременно. GitHub назначает очередную задачу
любому свободному runner'у пула. IP и SSH-доступ хранятся вне публичного git.

## Маршрутизация

Переменная репозитория `CI_RUNNER_POOL=vds` переводит backend CI, WebApp build
и handoff validation на `[self-hosted, linux, x64, whois-watcher-ci]`.
Пустое/любое другое значение оставляет `ubuntu-latest`.
Внешние fork PR в штатных workflow всегда используют `ubuntu-latest`.
Имена обязательных проверок сохранены.

Переключать пул следует после регистрации всех трёх runner'ов и проверки
статуса `online`:

```text
gh api repos/nmetluk/whois-watcher/actions/runners
gh variable set CI_RUNNER_POOL --body vds --repo nmetluk/whois-watcher
```

`VDS runner smoke` проверяет каждый сервер отдельно: rootless Docker,
реальный PostgreSQL 16, Redis 7 и доступность случайных localhost-портов.
Он запускается на PR с изменениями CI и вручную через Actions после merge.
Основной CI также можно запустить вручную. Полный backend job сохраняет
интеграционные тесты и round-trip миграций на настоящем PostgreSQL.

Порты сервисов назначаются динамически и привязаны к `127.0.0.1`.
Тесты получают их через `job.services.*.ports`; фиксированные 5432/6379
не занимают. Это позволяет разным проектам и workflow работать одновременно.
Сервисы удаляет GitHub runner после job; глобальный `docker prune` не нужен.
Данные PostgreSQL/Redis находятся в tmpfs с пределами 512/64 MiB:
после удаления контейнера на постоянном runner'е не остаются анонимные тома.
В CI отключены setup/cleanup родительской фикстуры `pytest-docker`: без этого
она запускала бы второй комплект сервисов через Compose ещё до проверки `CI`
в локальной фикстуре. Для GitHub-managed services Compose не требуется;
локальный режим pytest-docker сохраняет штатные setup/cleanup команды плагина.

Если пул недоступен, для новых запусков включить GitHub-hosted CI:

```text
gh variable set CI_RUNNER_POOL --body github --repo nmetluk/whois-watcher
```

Уже поставленные в очередь/идущие задания нужно отменить и перезапустить:
переменная не меняет назначение существующего job автоматически.

## Установка и обслуживание

Оператор запускает кроссплатформенный Python CLI с локальными `gh` и `ssh`.
Доступ `gh` должен разрешать регистрацию runner'ов этого репозитория.
SSH host key необходимо проверить обычным способом заранее. Например:

```text
python scripts/provision_ci_runner.py --host root@runner-alias --jump bastion-alias
```

Повторить для каждого VDS. Целевая ОС — Ubuntu 24.04 x64 с systemd и AppArmor;
нужны `python3`, `git`, `curl`, `sudo`, `uidmap`, `dbus-user-session`, `iptables`
и зависимости .NET runner'а. CLI не устанавливает общий rootful Docker
и не меняет службы других проектов.

CLI создаёт отдельного пользователя `gha-whois-watcher` без sudo, каталог
`/opt/github-runners/gha-whois-watcher` с правами 0700 и systemd-службу runner'а.
`useradd` выделяет отдельные subordinate UID/GID; без них установка прерывается.
Docker работает от этого пользователя, со своим socket и хранилищем.
Rootless Docker запускается user systemd с linger, runner — системной службой
с `UMask=0077`, лимитами 2 CPU / 6 GiB / 2048 tasks для процессов job.
Docker daemon и его контейнеры живут в отдельной user-службе: эти лимиты
runner'а не являются общим лимитом всех контейнеров.

Архив GitHub runner берётся из authenticated API и проверяется по SHA-256.
Используется короткоживущий registration token, передаваемый через stdin SSH;
PAT на VDS не копируется. Docker binaries версии 29.10.1 берутся по HTTPS
с `download.docker.com`, принадлежат root и доступны runner'у только на чтение.
Устанавливается отдельный AppArmor-профиль для их `rootlesskit`, без отключения
защиты user namespaces на всём хосте.

При повторном запуске CLI только проверяет существующую регистрацию и службу,
не исполняя изменяемые job'ами файлы от root. Незавершённая установка требует
ручного осмотра; регистрация другого репозитория вызывает ошибку. Runner обновляет себя штатно;
статические Docker binaries автоматически не обновляются — версию нужно
обновлять отдельно в согласованное окно обслуживания. Не удалять хранилище
Docker и не перезапускать занятую службу.

## Публичный репозиторий

В Settings → Actions → General требуется **Require approval for all external
contributors** (`approval_policy=all_external_contributors`). Перед одобрением
проверяются workflow и запускаемый код конкретного SHA внешнего PR.
Нельзя добавлять `pull_request_target` с checkout кода PR или выдавать CI
production credentials. `GITHUB_TOKEN` имеет только `contents: read`, checkout
не сохраняет credential в git config.

Условие маршрутизации в YAML не является границей безопасности: внешний PR
может изменить сам workflow. Approval и отдельный Linux-пользователь уменьшают
риск, но постоянный self-hosted runner не эквивалентен одноразовой VM. Одобренный
вредоносный job может сохранить доступ к аккаунту runner'а, его рабочим файлам
и rootless Docker. При таком инциденте нужно вывести runner из пула, отозвать
регистрацию и пересоздать окружение. Для исполнения непроверенного кода без
ручного review нужны одноразовые изолированные VM; текущий пул для этого
не предназначен.

Источники: [GitHub — использование self-hosted runners](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/use-in-a-workflow),
[GitHub — безопасность Actions](https://docs.github.com/en/actions/reference/security/secure-use),
[Docker — rootless mode](https://docs.docker.com/engine/security/rootless/).

## Подготовка закреплённых инструментов Release (TASK-0159)

Этот путь выключен в штатном CI. В `.github/workflows` действует прежний
job Release contract с прямым получением файлов. [Шаблон подготовки](ci-templates/release-tool-artifacts.yml)
и [шаблон подключения](ci-templates/release-tool-consumer.yml) хранятся вне
активных workflows. Проверка шаблонов синтетическими тестами не подтверждает
доступность Actions storage или срок доставки на VDS.

При отдельном согласовании владелец CI сначала подтверждает защиту `main`,
создаёт окружение `release-tool-preparation` только для этой ветки, назначает
утверждающего владельца и разрешает ручную подготовку через
`WW_RELEASE_TOOL_PREPARATION=1`. Guard задан до входа в окружение. На
GitHub-hosted Linux x64 workflow берёт точный SHA защищённого `main`,
проверяет три исходных файла по pins и публикует по одному файлу на ZIP.
Бинарники на этапе подготовки не запускаются. Имена артефактов содержат
pinset и номер попытки. Владелец фиксирует три полученных ID. TTL — 30 дней.
Подготовить свежий комплект надо не позднее чем за семь дней до expiry.
Три упакованных файла занимают примерно 188 МиБ на комплект, отдельно
учитывается перекрытие комплектов и общая квота Actions artifacts.
[Документация GitHub по окружениям](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)
· [Хранение артефактов](https://github.com/actions/upload-artifact#retention-period).

Потребитель выбирает полный комплект из одной подтверждённой попытки.
Поиск занимает до 10 с внутри срока 180 с первого файла, REST JSON до
256 КиБ. Транспортные пределы Buildx/BuildKit/Compose составляют
80/128/64 МиБ, каждый ZIP также ограничен размером исходника плюс 64 КиБ.
В приватном каталоге сверяются digest и длина ZIP из REST, затем длина и
SHA-256 исходных байтов по pins из checkout. Проверка состава ZIP допускает
один обычный файл в режиме STORE. Работающий Compose остаётся штатным.
Отсутствующий или истёкший подходящий набор до выбора источника позволяет
прямой путь в оставшееся время. Повреждение, ошибки связи или недоказанное
происхождение завершают проверку. Допуск по-прежнему требует полного нативного
Release и остальных обязательных проверок. [REST artifacts](https://docs.github.com/en/rest/actions/artifacts)
· [REST jobs по попытке](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt).

Активация требует отдельного решения по job-local `actions: read`, защите
`main`, маршрутам и совместимости доступа из чистого VDS и hosted fork.
Порядок ввода — согласовать и опубликовать производителя, подготовить комплект,
проверить получение и нативный Release без смены маршрутов, затем выставить
`WW_RELEASE_ARTIFACTS=1` после архитектурного решения. При отключении снять
эту переменную, после чего job использует прямую загрузку. Отдельно отключается
подготовка через `WW_RELEASE_TOOL_PREPARATION`. Отложенный PR #140 и подготовка
артефактов имеют разные назначения. Совместное изменение поведения прямых
ретраев после #140 требует отдельного ревью. [TASK-0159](../handoff/tasks/TASK-0159-release-tool-artifacts.md)
· [Issue #141](https://github.com/nmetluk/whois-watcher/issues/141).
