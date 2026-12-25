# 25 декабря 2026. Приёмка TASK-0157 и назначение TASK-0158

[PR #138](https://github.com/nmetluk/whois-watcher/pull/138) принят на `59bbd7022249276a0cfc0a0dbf0b633151bd56a0` и [слит в main](https://github.com/nmetluk/whois-watcher/commit/900170deb51faf432c0ff5fdcfbf6f49e2001c6f).
После проверенного `21c8395` изменились только статус задачи, индекс и отчёт.

- [R157-01](https://github.com/nmetluk/whois-watcher/pull/138#discussion_r5053483990). Повторил отказ workers через Engine.begin, drive и Store. Состояние HOLD сохранилось. Запись после обёртки ошибки совпала с прямой записью по коду, диагностике и роли.
- [R157-02](https://github.com/nmetluk/whois-watcher/pull/138#discussion_r5053484195). Последовательно отключил в памяти проверки размера и общего срока. В первом случае тест обнаружил лишнее чтение, во втором отсутствовал ожидаемый отказ. Исходные файлы не менялись.
- Локально на Python 3.12 прошли 542 теста Release, 23 пропущены. На GitHub успешны все шесть проверок конечного коммита, включая [Release](https://github.com/nmetluk/whois-watcher/actions/runs/51652647875/job/159675864476).

[Три предыдущие попытки](https://github.com/nmetluk/whois-watcher/issues/137#issuecomment-8045842174) исчерпали 180 секунд. В первой обе передачи BuildKit оказались медленными, в третьей не загрузился Buildx. Причина замедления сети не установлена.

Исполнителю Codex назначена [TASK-0158](../../handoff/tasks/TASK-0158-release-buildx-compose-recovery.md) в [Issue #139](https://github.com/nmetluk/whois-watcher/issues/139). Продолжить в отдельной ветке от main с принятым загрузчиком. Сохранить общие ограничения времени и объёма для каждого файла. Деплой не выполнялся.
