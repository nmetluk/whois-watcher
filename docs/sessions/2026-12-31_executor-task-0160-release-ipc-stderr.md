# TASK-0160 — Диагностика IPC при исчезновении сокета

[Задача и журнал Issue #143](https://github.com/nmetluk/whois-watcher/issues/143) · [claim](https://github.com/nmetluk/whois-watcher/issues/143#issuecomment-8247356245)

База `18168ba878638854fc8d8f1217a1bcd691dd33e2`. В двух попытках backend для TASK-0159 after_connect упал на распаковке единственной записи из общего stderr. В тех журналах записи не были опубликованы. Две записи и их порядок я независимо воспроизвёл локально до изменения теста с реальным Unix listener, сокетом и CLI. Автоспеки вызывали исходные методы и синхронизировали только приём соединения, чтение и вывод.

[Первый отказ](https://github.com/nmetluk/whois-watcher/actions/runs/52915429658/job/163822664014) · [Повторный отказ](https://github.com/nmetluk/whois-watcher/actions/runs/52915429658/job/163834597007)

## Причина и проверяемые события

Клиент после connect и peer выполняет `Context.socket_inode()` до записи заголовка запроса. Переименование сокета в этой точке вызывает `FileNotFoundError`, клиент закрывает соединение и CLI сообщает об отказе. Если асинхронный server успел выполнить проверку сокета и создать handler, чтение заголовка получает EOF. Реальный `IncompleteReadError` имеет `expected=4` и пустой `partial`. В закрытой схеме диагностической записи этот класс представлен как `other`. Если server впервые проверяет сокет после переименования, исходный `admit` закрывает соединение без создания handler.

У всех этих записей `version=1`, `status=2` и `reason=unclassified`. В таблице коды A и B обозначают только закрытые поля наблюдения.

| Запись | origin | boundary | kind |
| --- | --- | --- | --- |
| A | cli | ipc_socket_after_connect | FileNotFoundError |
| B | resident | admission | other |

| Управляемая последовательность | stderr по порядку | Реальное принятие / запуск handler / завершение handler | FULL |
| --- | --- | --- | --- |
| Путь исчез до вызова исходного `admit` | A | принял / 0 / 0, дождались закрытия сокета | 0 |
| Handler запущен до исчезновения, читает после выхода CLI | A, B | принял / 1 / 1 | 0 |
| Handler запущен до исчезновения, завершился до вывода CLI | B, A | принял / 1 / 1 | 0 |
| Путь исчез до connect | cli / ipc_connect / FileNotFoundError | 0 / 0 / 0 | 0 |
| Marker исчез после ответа сервера | cli / ipc_marker / FileNotFoundError | принял / 1 / 1 | 1 |

Каждый сценарий проверяет код выхода 2 и точный отрицательный JSON ответа. Для запущенного handler ожидание подтверждает исходный `finish` после закрытия соединения и удаления записи из набора активных обработчиков. Тест восстанавливает inode переименованного пути. Он сверяет весь stderr через штатный reader и число исходных строк, поэтому посторонняя строка, невалидная запись или строка за пределом reader приводят к отказу. Сообщения о нарушении содержат только закрытые поля или фиксированный текст. Приватные значения в stdout/stderr проверяются отдельно.

## Проверки

- macOS, замороженные Python 3.11.15 и 3.12.13. Пять файлов release unit-тестов дали по 117 passed и 7 существующих Linux-only skips. Все пять сценариев исчезновения и девять отрицательных контролей прошли в обоих окружениях. Сокеты и ожидание handler настоящие. На macOS остаются прежние подмены Linux peer/POLLHUP.
- Локальная мутация с единственной распаковкой `(note,) = records` вновь дала исходное исключение в обоих сценариях с двумя записями. Остальные три сценария прошли. При удалении проверки числа строк перестали обнаруживаться неверный resident, посторонняя строка и пятая запись. Обе мутации выполнялись во временных копиях теста.
- Ruff, Black, mypy и handoff validate прошли. Подтверждение штатного Linux backend и остальных проверок приведено ниже.
- Изменён только тест и документы передачи. Ветки и запуски PR #142, #140 и #132 сохранены.

## CI и передача

Проверенный SHA кода `a54ef3be30a43e856ecc87fc4b681e020fdf0e7f`, [PR #144](https://github.com/nmetluk/whois-watcher/pull/144). Все шесть проверок этого SHA успешны. В штатном Linux backend проверены пять сценариев с настоящими Linux peer/POLLHUP и девять отрицательных контролей: 3192 passed, 27 skipped за 496.00 с. [Linux backend](https://github.com/nmetluk/whois-watcher/actions/runs/52922876418/job/163846955658) · [CI, попытка 3](https://github.com/nmetluk/whois-watcher/actions/runs/52922876418/attempts/3) · [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/52922876396)

| Release contract | Наблюдение |
| --- | --- |
| [Попытка 1](https://github.com/nmetluk/whois-watcher/actions/runs/52922876418/job/163846955646) | Синтетический chart декодировал PNG, запись результата прошла проверку привязки. На 135.083 с контроллер ещё не получил подтверждение выхода helper. Исход команды остаётся UNKNOWN. |
| [Попытка 2](https://github.com/nmetluk/whois-watcher/actions/runs/52922876418/job/163861308777) | GitHub сообщил о потере связи с раннером во время шага Owned. Журнал недоступен. Выполнение и очистка этой попытки остаются UNKNOWN. |
| [Отдельный smoke на main](https://github.com/nmetluk/whois-watcher/actions/runs/52937460593) | Три из трёх раннеров прошли проверку доступности, включая остановку контейнеров smoke. Результат относится к этому smoke. |
| [Попытка 3](https://github.com/nmetluk/whois-watcher/actions/runs/52922876418/job/163902079716) | 25 passed за 1397.11 с. Chart: старт задачи на 24.820 с, PNG декодирован на 33.432 с, loop_closed на 33.442 с. Запись прошла проверку привязки, подтверждение выхода получено за 35.674 с. |

Попытку 2 разрешил [Q160-CI-01](https://github.com/nmetluk/whois-watcher/issues/143#issuecomment-8248173677). После [паузы Q160-CI-02](https://github.com/nmetluk/whois-watcher/issues/143#issuecomment-8248806349) единственный smoke запущен по [Q160-CI-03](https://github.com/nmetluk/whois-watcher/issues/143#issuecomment-8249744171). [Q160-CI-04](https://github.com/nmetluk/whois-watcher/issues/143#issuecomment-8250059211) разрешил один failed-only Release после зелёного smoke. Обе повторные попытки сохранили исходный SHA и настройки; успешные работы из первой попытки сохранили свои результаты. Успех третьей попытки не разрешает два предыдущих UNKNOWN.

CLI submit записал `validated_head_sha` кода. Результаты CI коммита статуса будут указаны в [Issue #143](https://github.com/nmetluk/whois-watcher/issues/143) отдельно, без повторного submit.
