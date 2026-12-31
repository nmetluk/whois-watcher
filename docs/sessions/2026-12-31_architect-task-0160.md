# 31 декабря 2026 года — блокировка TASK-0159 и назначение TASK-0160

[Ответ исполнителя](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8247248279) после
[единственного повтора](https://github.com/nmetluk/whois-watcher/issues/141#issuecomment-8246691458)
сверен с [CI](https://github.com/nmetluk/whois-watcher/actions/runs/52915429658)
для `8a934e206c48cb043ce2dcb79568f4235c0e1a4d`. В обеих попытках backend на runner-github2
прошло 3245 тестов, 27 пропущено, один отказ after_connect. Все 65 тестов артефактов
прошли дважды. Пять остальных проверок зелёные, включая 25 сценариев Release.
Статус всей проверки остаётся красным.

В тесте общие stderr клиента и сервера. Получено несколько распознанных записей,
их источники из traceback неизвестны. Преждевременно менять ожидание или считать
причиной артефакты. Ссылки на обе попытки и историю main в
[спецификации](../../handoff/tasks/TASK-0160-release-ipc-stderr.md).

Q159-CI-02 — оставить [#142](https://github.com/nmetluk/whois-watcher/pull/142) в draft
без третьего запуска. Отдельно назначена [#143](https://github.com/nmetluk/whois-watcher/issues/143).
Нужны воспроизводимая проверка источников записей и сохранение строгих проверок клиента
и сервера. При выявлении дефекта продукта требуется отдельное решение.
[#140](https://github.com/nmetluk/whois-watcher/pull/140) и [#132](https://github.com/nmetluk/whois-watcher/pull/132)
остаются на паузе. Код, CI, настройки доставки и production не менялись.
