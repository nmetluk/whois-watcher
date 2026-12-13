# Руководство оператора: обновление и откат

Это эксплуатационный порядок для принятого ADR049 и CLI
[`scripts/release.py`](../scripts/release.py), с допуском по TASK-0150.
[Контракт выпуска](release-design.md) · [ADR049](decisions.md#049-immutable-paired-release-and-journaled-maintenance-cutover-task-0114).
Принятие реализации в main не означает принятия конкретной работающей установки
под управление или разрешения production deploy. Любое такое действие требует
отдельного поручения владельца и свежего проверенного ручного бекапа.

## Сначала определите применимый путь

| Ситуация | Действие |
| --- | --- |
| Неизвестны фактические image/static/schema/mounts, нет принятого private inventory, agent или gate | **UNMANAGED/HOLD**. Отдельный план первоначального принятия; не выполнять apply и не угадывать previous SHA по checkout. |
| Установка уже принята, нет незавершённой операции | Подготовить допустимые новую и предыдущую sealed пары, проверить источники, затем plan/preflight/ручной backup/apply. |
| Есть известный run UUID, нужна информация | `status`; для подтверждения фактического результата — `recover` при выполнении его предусловий. |
| Клиент оборвался, операция неясна или остановилась | Сохранить UUID/evidence, не повторять apply. После сверки — явное resume либо допустимый rollback-app. |
| Run уже ACTIVE/ROLLED_BACK или нет совместимой предыдущей пары | rollback-app неприменим. Остановиться для отдельного reviewed плана исправления/нового выпуска; не подменять его git checkout или восстановлением БД. |

В CLI нет `adopt`, `bootstrap`, списка выпусков или команды «обновить всё» без
операции. Первоначальное принятие включает отдельно согласованные protected
Linux agent/source/hash, persistent Nginx gate и private inventory реальных
image IDs, index/assets, схемы, Compose/Nginx mappings, PGDATA и томов.
Неизвестный старый снимок — материал для ручного восстановления, а не
подтверждённая цель автоматического отката. Первый ручной дамп получают и
проверяют **существующими** средствами БД до установки agent/gate; ещё не
установленный agent не может быть способом его получить. Если это невозможно,
остановиться. Инструкции bootstrap/adoption не входят в этот CLI.

## До окна обслуживания: пара, предыдущая версия и источники

1. Новый выпуск — одна неизменяемая согласованная пара backend/bot/всех writers
   и WebApp со схемой: sealed OCI, frontend, manifest, payload и migration
   fingerprint. Никакой сборки на обслуживаемой цели или отдельной выкладки UI.
2. По приватному принятому inventory и сохранённым plan/journal определите
   текущую пару и конкретный retained previous Bundle. Если известен run,
   `status` показывает и его journal state, и `current`; старое ACTIVE в журнале
   не доказывает, что эта пара работает сейчас. Не заменяйте отсутствующие
   сведения `git log`, тегом latest или `.last-deployed-commit`.
3. До обслуживания убедитесь, что предыдущий sealed Bundle действительно
   сохранён, его release ID связан с inventory/будущим plan.previous, статика
   и runtime identity доступны, а совместимость с ожидаемой расширенной схемой
   и ADR047 подтверждена. Release ID `sha256:…` и source SHA из40hex — разные
   идентификаторы; `rollback-app --to` принимает первый.
4. Сверьте в GitHub точные source SHA новой пары, выбранной предыдущей пары и
   инструментов/agent. Источник должен принадлежать main и принятому merged PR.
   Для каждого нужны последние check-run ID от `github-actions` на этом же SHA,
   каждый со status `completed` и conclusion `success`:

   - `Lint, type-check, tests`
   - `WebApp build`
   - `WebApp browser scenarios`
   - `Release contract`
   - `Restore drill contract`
   - `Validate handoff tasks`

   Отсутствие результата, pending, cancellation или failure закрывает допуск;
   старый успех не перекрывает более свежий неуспех/ожидание. Исторический SHA
   без browser/restore evidence не годится и для отката. Условные VDS checks
   рассматриваются отдельно. Проверка SourceGate читает все attempts с bounded
   pagination100/page, максимум1000; неполные/неопределимые результаты — отказ,
   а не разрешение пропустить check. [Точная политика](release-design.md).
5. Не начинайте обслуживание, рассчитывая подобрать предыдущую версию позднее.
   Если сохранённая пара не допущена/не совместима, сначала отдельное решение
   по forward repair/первому выпуску; автоматического обхода исторических checks
   нет. Verification receipt не заменяет GitHub approval и наоборот.

`apply` и `resume` повторно проверяют источники новой пары и control tools;
`rollback-app` — **сохранённой предыдущей** пары и control tools. При равных SHA
повторная проверка не нужна. `plan`/`preflight` не являются успешным shipping
допуском: source gate применяется в mutating entry. Проверку до окна оператор
делает заранее; актуальная автоматическая проверка может всё равно отказать.

## Подготовка вне обслуживаемой цели

Control использует Python3.11+; часть интерфейсов рассчитана на Windows/macOS/Linux,
но весь показанный operational путь выполняйте с согласованного Linux control.
Native verifier и agent требуют Linux. **Для показанной формы backup --output
нужен control с POSIX-семантикой путей; нативную Windows не считайте поддержанной**:
argparse создаёт локальный Path, преобразование
к строке меняет POSIX separators, а agent требует абсолютный POSIX path. Справка
и parse-only проверка на macOS не доказывают эту операцию на Windows. Для неё
используйте согласованный control с POSIX-семантикой путей; native Windows fix
потребовал бы отдельного изменения CLI, здесь его нет. Нужны заранее проверенные Docker/Compose, OCI builder и поддержанный
runtime adapter `docker-containerd-platform-manifest-v1`. Неизвестный store,
classic ID, неподдержанный descriptor/платформа — остановка. Shipping CLI не
устанавливает инструменты; CI-only bootstrap не является инструкцией для хоста.
Build path также использует Git/uv/Node22/npm из согласованного toolchain;
`npm ci`/build выполняются в exported source, не в served dist.
Для prepare нужен чистый checkout с доступным полным source commit; команда
экспортирует этот SHA через git archive, а не делает git pull на target.

Ниже формы команд, **не разрешение на их выполнение**. Замените условные имена
по приватному reviewed plan. `PRIVATE` — защищённый каталог вне git. Нужны
согласованные control checkout/agent source+hash, соответствующие verification.
Не считайте stdout каждого шага одним JSON-документом: `verify-artifact` пишет
также ход репетиции. Полный stdout/stderr сохраняйте приватно; итоговую Verification
извлекайте и проверяйте отдельно по примеру ниже. При ненулевом exit, пустом или
неверном результате следующий шаг не выполняется.

```text
python scripts/release.py --help
python scripts/release.py prepare --source-sha FULL_SHA --output BUNDLE --platform linux/amd64 --builder EXPLICIT_BUILDER --previous PREVIOUS_BUNDLE --contract-evidence IMMUTABLE_REVIEWED_CONTRACT_URL
```

`prepare` возвращает release/bundle, не verification. Его stdout не является
`verification.json`. Повторный `--previous` сохраняет остальные требуемые
контракты ранее достижимой статики. Evidence URL должен начинаться с
`https://github.com/nmetluk/whois-watcher/`; указывайте reviewed permalink
контракта с фиксированным source SHA, не mutable branch URL.

### Приватный лог и итоговая Verification

Форма самой операции:

```text
python scripts/release.py verify-artifact --bundle BUNDLE --sandbox-profile PRIVATE/synthetic.json
```

Она создаёт новый синтетический sandbox, проверяет sealed bytes и после успешной
очистки дописывает **последнюю строку** с Verification. Полный stdout содержит
и текст/наблюдения OwnedSandbox: передача всего файла в `plan --verification`
даст invalid_json. Нельзя брать произвольный ранний JSON или редактировать поля.

`synthetic.json` имеет ровно `format:1` и `previous_bundle` с абсолютным путём к
предыдущему sealed Bundle. Это не Target и не адрес работающей установки.
Pre-merge isolated rehearsal возможен, но не разрешает shipping до main/merged
PR/шести checks. Для привязки результата нужен отдельно принятый `target.json`.

Ниже локальный Python-пример захвата/проверки. Сохраните его **вне git**, например
`PRIVATE/capture-verification.py`; заполните PRIVATE/BUNDLE по reviewed plan.
PRIVATE — новый owner-only каталог (POSIX0700), не общий лог: примеры observations
могут содержать private operational metadata. Не публикуйте сырые логи.
Это пример обработки вывода, не новый release helper или замена проверок CLI.

```python
import os
import subprocess
import sys
from pathlib import Path
from typing import BinaryIO

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import Verification, load_json
from scripts.release_lib.profile import Target


def new_private(path: Path) -> BinaryIO:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(fd, "wb")


def capture_verification(private: Path, bundle: Path) -> None:
    artifact = Bundle.open(bundle)
    target = Target.read(load_json(private / "target.json"))
    names = ("verify.stdout.log", "verify.stderr.log",
             "verification.candidate.json", "verification.json")
    paths = [private / name for name in names]
    if any(path.exists() or path.is_symlink() for path in paths):
        raise SystemExit("Use fresh private output paths")
    log, errors, candidate, verified = paths
    with new_private(log) as stdout, new_private(errors) as stderr:
        result = subprocess.run(
            [sys.executable, "scripts/release.py", "verify-artifact",
             "--bundle", str(bundle), "--sandbox-profile", str(private / "synthetic.json")],
            stdout=stdout, stderr=stderr, check=False,
        )
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    record = b""
    with log.open("rb") as source:
        for record in source:
            pass
    if not record:
        raise SystemExit("Empty verification output")
    with new_private(candidate) as output:
        output.write(record)
    proof = Verification.read(load_json(candidate))
    proof.matches(artifact.manifest, target.agent_source)
    with new_private(verified) as output:
        output.write(record)


if __name__ == "__main__":
    capture_verification(Path("PRIVATE"), Path("BUNDLE"))
```

Из чистого reviewed checkout запустите пример так (полный путь PRIVATE замените):

```text
python -c "import runpy; runpy.run_path('PRIVATE/capture-verification.py', run_name='__main__')"
```

Так imports берутся из control checkout. Пример проверяет exit code и читает лог
по строкам, сохраняя **точные байты последней строки**, включая newline: без
strip, пересериализации и поиска «похожего» JSON. Пустая/повреждённая/не того типа
последняя запись, trailing junk, другой Bundle или SHA tools останавливают шаг.
В `verification.json` ничего не записывается до штатных read/binding checks.
`verification.candidate.json` и полные stdout/stderr остаются приватным evidence.
На любой ошибке не переходите к plan; не используйте файл от прошлого запуска.
Следующие команды получают только этот проверенный `PRIVATE/verification.json`.

## Plan, ручной backup и apply

Приватный closed target profile задан по
[`profile.py`](../scripts/release_lib/profile.py). Он задаёт target, SSH destination, agent source+hash, пути и разрешённую топологию.
**Ключ хоста не содержится в Target**: OpenSSH control-машины проверяет заранее
известный host key через свои known_hosts/config при StrictHostKeyChecking=yes.
Не подменяйте это auto-accept неизвестного ключа или agent hash. Секреты и полные inspect/config
выводы не публикуются. Не меняйте профиль для обхода drift; пересогласуйте inventory.

```text
python scripts/release.py plan --target-profile PRIVATE/target.json --bundle BUNDLE --verification PRIVATE/verification.json
python scripts/release.py preflight --target-profile PRIVATE/target.json --bundle BUNDLE --verification PRIVATE/verification.json
```

Обе команды делают readonly preflight и возвращают Plan JSON: сохраните
проверенный результат как `PRIVATE/plan.json`. Они не развёртывают приложение,
не создают manual backup и не снимают UNKNOWN. Plan связывает текущую DB
identity/head, previous release, inventory, verification и ожидаемые identities.
Drift/несовместимая схема/недостаток места/неизвестный agent — остановка, не force.

До первого изменения цели (включая import/staging образа, gate/config/service)
нужен отдельный свежий ручной custom dump и его receipt. Выберите новый run UUID
(32lowercase hex), сохраните его **до запуска** и используйте для backup/apply.
`backup --output` — абсолютный **POSIX путь на Linux target**, а не файл на
control машине. Здесь требуется Linux/POSIX control: на нативной Windows локальный
Path может преобразовать разделители, и agent отвергнет такой путь до dump.
Наличие --help/parse успеха не является end-to-end Windows proof.
Офлайн подтверждены преобразование PureWindowsPath и отказ в исходном
Native.backup до dump, с положительным POSIX path контролем. Реального
Windows-процесса, SSH и создания дампа эта проверка не выполняла.
Само создание private backup output — отдельное разрешённое действие, не apply.

```text
python scripts/release.py backup --target-profile PRIVATE/target.json --plan PRIVATE/plan.json --output /absolute/private/manual.dump --run RUN_UUID --ack manual
python scripts/release.py apply --target-profile PRIVATE/target.json --bundle BUNDLE --verification PRIVATE/verification.json --plan PRIVATE/plan.json --backup PRIVATE/backup.json --ack maintenance
```

Перед apply сохраните успешный stdout backup как `PRIVATE/backup.json` на control
машине; параметр apply указывает **receipt JSON**, не сам dump. Receipt подтверждает
rc0 `pg_dump`, ненулевой regular file, стабильные size/hash, непустой успешный
`pg_restore --list` и соответствие фактической исходной DB/head/previous/plan/run.
Возраст completion≤3600s проверяется снова под exclusion и перед переходами.
Автоматический hourly backup, mtime файла и один только TOC этого не заменяют.
TOC — проверка читаемости, не доказательство восстановления/нулевого RPO; записи
после snapshot не обещаны в дампе. Приватный dump и receipt сохраняются.

Apply использует UUID из backup receipt. Source admission предшествует
изменениям; затем под exclusion повторяются preflight/current/receipt проверки.
Согласованный cutover: staging → persistent maintenance gate → остановка bot и
**обоих** реальных worker/scheduler cron+consumer writers с подтверждением exit
→ единственная identified schema operation → необходимые048 metadata reset
→ writers → bot → статика → bounded readiness/smoke → gate open и финальные
проверки. Схема должна быть совместимой reviewed expand, без самовольного downgrade.
Данные/тома PG/Redis, ADR047 intents/leases/cursor и прежние hashed assets сохраняются.
Это не обещание завершить все jobs перед остановкой или доставить все Telegram updates.

Успех — согласованная ACTIVE пара с подтверждёнными actual image/process/nonce/
schema/index/asset/API checks и открытым gate, не просто HTTP200 `/health`,
running контейнер или exit0 отдельной команды. Сохраните plan/receipt/run UUID/
результат и сверьте status. Частичный результат не объявляйте успешным.

## Status, recovery и явное продолжение

```text
python scripts/release.py status --target-profile PRIVATE/target.json --run RUN_UUID
python scripts/release.py recover --target-profile PRIVATE/target.json --run RUN_UUID
python scripts/release.py resume --target-profile PRIVATE/target.json --run RUN_UUID --expect-state OBSERVED --ack reviewed
```

- `status` читает journal state/action/sequence и current. Не подтверждает
  фактическое завершение последнего side effect и не требует захвата управления.
- `recover` сверяет журнал с фактическим current/children/schema/index. Нужны
  отсутствие живого прежнего владельца/его незавершённых children и полный
  staged Bundle, совпадающий с run manifest. Даже terminal/smoke receipts не
  заменяют текущую проверку live index. Команда возвращает `observed`, не меняет
  journal/owner и не выполняет migration/static replay или восстановление данных.
- `resume` — mutating продолжение. `OBSERVED` берётся из reviewed recover,
  не копируется слепо из `status.state`. Под exclusion состояние проверяется
  заново; изменение наблюдения, owner/child uncertainty, истёкший backup или
  противоречия блокируют takeover/действия. Backup/source admission сохраняются.

Timeout, обрыв SSH, interruption или error JSON — **UNKNOWN**, не разрешение
запустить apply ещё раз. При живом владельце — только status. Не удалять lock/
ownership.guard, не редактировать journal/current и не убивать/повторять migration
по догадке. Running identified migration, потерянное evidence, неизвестные
байты index или head → HOLD/отдельное решение, даже если процесс клиента умер.
Повреждённый или отсутствующий журнал нельзя заново составлять по догадке:
recover не создаёт и не исправляет journal.

Если принято решение **продолжать вперёд**, при необходимости получите вручную
новый backup receipt для того же plan/run и фактического допустимого schema head,
затем передайте его через `resume --renewal PRIVATE/renewal.json` вместе с теми
же обязательными параметрами. Это не readonly привязка receipt: resume продолжает
операцию. Renewal не заменяет исходный pre-migration snapshot и не допускает
подмены post-migration head старым.

```text
python scripts/release.py resume --target-profile PRIVATE/target.json --run RUN_UUID --expect-state OBSERVED --renewal PRIVATE/renewal.json --ack reviewed
```

## Откат приложения и восстановление данных

```text
python scripts/release.py rollback-app --target-profile PRIVATE/target.json --run RUN_UUID --to PREVIOUS_RELEASE_ID --ack reviewed
```

Эта операция допустима только для **незавершённого** run (не ACTIVE/ROLLED_BACK)
и ровно `run.plan.previous`, сохранённого sealed Bundle с допущенным source SHA
и текущими control tools. Не произвольный Git commit и не любая старая запись
журнала. Нужны актуальный backup run, подтверждённые current/owner/children,
schema compatibility и readable retained artifacts. Выбор previous/source checks
сделан до обслуживания; оператор не угадывает их после сбоя.

Rollback-app не имеет `--renewal`. Если его действующий receipt просрочен,
**HOLD/решение**, а не редактирование JSON или запуск resume исключительно ради
замены backup: resume может продолжить выпуск вперёд. Backup сам по себе не
прикрепляет новый receipt к журналу отката. Для завершённого ACTIVE нужен
отдельный reviewed план нового совместимого выпуска/forward repair, не этот
рецепт и не автоматическое возвращение к HEAD~1.

Совместимый rollback переключает всю предыдущую app/static пару под gate,
останавливая затронутые readers/writers; расширенная схема и данные остаются.
Нельзя терять ADR047 intents ради старого бинарника. Если предыдущие048 writers
не поддерживают freshness metadata, taint сохраняется между runs; перед будущим
включением новых readers/writers нужны stop старых, свежий backup и согласованный
metadata-only reset четырёх result codes/email attempt. Snapshots и остальные
clocks сохраняются. Не заменяйте это ручным SQL из runbook.

Ручное восстановление данных — отдельный разрешённый recovery plan с определённым
допустимым RPO/источником дампа и проверкой результата. Ни `recover`, ни
`rollback-app` не выполняют `pg_restore` или Alembic downgrade. Автоматический
[restore drill ADR050](restore-drill-design.md) (default-off) подтверждает
конкретный синтетический/backup snapshot на независимом disposable cluster;
не восстанавливает production и не разрешает это делать. Его evidence не
отменяет свежий ручной backup перед изменениями.

## Устаревшие обходные рецепты

`deploy.sh` и `deploy_webapp.py` — только compatibility wrappers над тем же CLI.
Вызов без operation не обновляет установку; старый параметр `--db-backup`
больше не является интерфейсом выкладки. Справка: `python scripts/release.py --help`.
Не использовать отдельные git pull/build/Compose up, замену index.html,
`npm run build` в served dist, `.last-deployed-commit` или автоматический
DB downgrade/restore вместо согласованной пары и журнала. Не удалять data volumes
и старые assets/images ради места. Исторические installation snippets в
[deployment.md](deployment.md) не являются путём обновления работающей установки.
