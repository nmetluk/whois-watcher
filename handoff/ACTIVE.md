# Текущее назначение

**Обновлено 2026-12-31.** Единственное назначение исполнителю Codex — возобновить [TASK-0159](tasks/TASK-0159-release-tool-artifacts.md) в [PR #142](https://github.com/nmetluk/whois-watcher/pull/142), [Issue #141](https://github.com/nmetluk/whois-watcher/issues/141). Сохранить claim и ветку `task/0159-release-tool-artifacts`. Влить свежий main с исправлением #144 обычным merge без переписывания истории. Новый CI на обновлённом SHA, без повторного запуска старого. Доставка выключена, активные workflows и права не менять. [Порядок возобновления](../docs/sessions/2026-12-31_architect-task-0160-accepted-task-0159.md) · [Протокол передачи](README.md#передача-между-сессиями).

## На паузе

[TASK-0158](tasks/TASK-0158-release-buildx-compose-recovery.md) остаётся в [PR #140](https://github.com/nmetluk/whois-watcher/pull/140) на `034789dd4010318449ba2a8245bca1883ebf785d`. Пять из шести проверок успешны, Release остановлен на загрузке Buildx. [Решение Q158-CI-02](https://github.com/nmetluk/whois-watcher/issues/139#issuecomment-8068475908) · [Новая задача](../docs/sessions/2026-12-31_architect-task-0159.md). Не запускать повтор, не менять ветку и не сливать. Вернуться только по отдельному назначению.

Работа по истории доменов отложена на время исправления CI. Существующий [PR #132](https://github.com/nmetluk/whois-watcher/pull/132), ветка и материалы TASK-0111 сохраняются. Точка возврата — R111-07 и полное восстановление целевой БД после получения эталона PG16.16. [Последнее архитектурное ревью](https://github.com/nmetluk/whois-watcher/issues/131#issuecomment-7695824758).

## Завершено

- TASK-0160. Исправлен тест исчезновения IPC-сокета. Merge `2342705`. [PR #144](https://github.com/nmetluk/whois-watcher/pull/144) · [Приёмка](../docs/sessions/2026-12-31_architect-task-0160-accepted-task-0159.md).

- TASK-0157. Восстановление загрузки BuildKit и диагностика отказов выпуска. Merge `900170d`. [PR #138](https://github.com/nmetluk/whois-watcher/pull/138) · [Приёмка](../docs/sessions/2026-12-25_architect-task-0157-accepted-task-0158.md).

- TASK-0156. Воркер доставляет отчёт своего сбора после успешного commit. Merge `93a0890`. [PR #136](https://github.com/nmetluk/whois-watcher/pull/136) · [Приёмка](../docs/sessions/2026-12-24_architect-task-0156-accepted-task-0157.md).

- TASK-0155. MX обновляются на границе 24 часов. Завершившийся сбор освобождает свою блокировку Redis. Merge `a2796b7`. [PR #135](https://github.com/nmetluk/whois-watcher/pull/135) · [Приёмка](../docs/sessions/2026-12-24_architect-task-0155-accepted-task-0156.md).

- TASK-0153. Карточка запрашивает подписки на первые 100 отображаемых имён. Замечание A129-04 закрыто в `main` коммитом `fa48e65`. [Ревью](https://github.com/nmetluk/whois-watcher/pull/130#pullrequestreview-6325221127) · [Отчёт архитектора](../docs/sessions/2026-12-14_architect-task-0153-accepted-task-0111.md).

- TASK-0152. Удалена зависимость приложения `orjson`. Финальный CI прошёл, включая репетицию выпуска с ожиданием команды `chart_first` до 135 с. Merge `1296428`. [Приёмка](../docs/sessions/2026-12-14_architect-task-0152-accepted-task-0153.md).

- TASK-0154. Диагностика репетиции выпуска вошла в `main` коммитом `cfb4ce3`. В отчёте различаются завершение задания, запись результата и подтверждение выхода процесса. [Приёмка](../docs/sessions/2026-12-14_architect-task-0154-accepted-task-0152-resumed.md).

- TASK-0151. Принято руководство по обновлению, продолжению прерванной операции и откату. Merge `b3747fe`. [Итоговое ревью](https://github.com/nmetluk/whois-watcher/pull/127#pullrequestreview-6320901344) · [Руководство](../docs/release-operator-guide.md).

- TASK-0150. Допуск к выпуску учитывает шесть обязательных проверок на точном SHA. Merge `bb81546`. [Ревью](https://github.com/nmetluk/whois-watcher/pull/126#pullrequestreview-6320019865) · [Отчёт архитектора](../docs/sessions/2026-12-13_architect-task-0150-accepted-task-0151.md).

- TASK-0129. Независимый аудит завершён по исходникам `865df34`. Merge отчёта `0416c36`. [Ревью](https://github.com/nmetluk/whois-watcher/pull/120#pullrequestreview-6319171439) · [Отчёт архитектора](../docs/sessions/2026-12-13_architect-audit-0129-remediation.md).

- TASK-0128. В CI вошли 18 браузерных сценариев RU/EN для собранного WebApp. Запуск Chromium подтверждён на всех трёх VDS. Merge `7e84aab`. [PR #118](https://github.com/nmetluk/whois-watcher/pull/118) · [Отчёт архитектора](../docs/sessions/2026-12-13_architect-task-0128-accepted-task-0129.md).

- TASK-0127. В `main` включена автоматическая проверка восстановления, выключенная по умолчанию. Merge `d4773d86bb8dba41f42db515a27264d1c0454940`. Конечный CI подтвердил два независимых восстановления и последующую очистку. [PR #116](https://github.com/nmetluk/whois-watcher/pull/116) · [Приёмка](https://github.com/nmetluk/whois-watcher/pull/116#pullrequestreview-6315971590) · [Отчёт архитектора](../docs/sessions/2026-12-13_architect-task-0127-accepted-task-0128.md).

- TASK-0114: [PR114](https://github.com/nmetluk/whois-watcher/pull/114), merge
  `d399e983c0df199ce7a243890e676ce70464ddee`,
  [acceptance](https://github.com/nmetluk/whois-watcher/pull/114#pullrequestreview-6311031413).
  Final76eda05 все7checks SUCCESS:2647backend/417frontend/25native2846.41s,
  actual Linux takeover controls/BOTH lost-ack rollback-recovery/047receipt/
  048/OCI/readback/roles/smoke. R114-01/02 закрыты, CLI done подтвердил merge.
  Independent71 root frozen3.12/macOS tests passed. Код принят в main, не прод.


- TASK-0113: [PR112](https://github.com/nmetluk/whois-watcher/pull/112), merge
  `764889eac8f7f9872a4bf3610b13a7f1a2551085`, CLI done подтвердил merge.
  [Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291825541)
  закрыл R113-01/02/03; final57f184e exact-head CI2241backend/417frontend/PG/
  Redis/migrations/lint/types/build/icons/Handoff зелёный. Freshness5nullable
  columns/retained completed result/typed readonly RUEN/TZ/asOf/bounded reads,
  card size/config-context guards приняты. Production не обновлялся.

- TASK-0149: [PR #110](https://github.com/nmetluk/whois-watcher/pull/110), merge
  `410f2ec9fd2a7e4a63bc8d41ae88f74fa897730f`. A146-02 закрыт в коде main:
  owned theme/BackButton disposers→React cleanup, SDK identity/capture/partial
  fallback/event delivery/navigation guards. Exact-head CI2140 backend/392
  frontend/Handoff зелёный, CLI done подтвердил merge. Независимо lint0/392/
  tsc/build/icon прошли. Production/реальный mobile smoke не выполнялись.

- TASK-0148: [PR #108](https://github.com/nmetluk/whois-watcher/pull/108), merge
  `105dcc454fd00c8f8707e88ecaba50e2adaccc27`. A146-01 закрыт в коде main:
  active settings Limits/lazy fallback/public factories/DTO/guards. Exact-head
  CI2140 backend/380 frontend/Handoff зелёный, CLI done подтвердил merge.
  Независимо205 targeted3.12 и fresh signed3.11 strict2passed. Production не обновлялся.

- TASK-0146: [PR #106](https://github.com/nmetluk/whois-watcher/pull/106), merge
  `b1dadc31a535b1b3082b2eeb992d5333ac04cb1f`. Независимый audit main3fed1e8:
  GO для проверенного remediation scope, два low findings сохранены отдельными
  TASK-0148/0149 (A146-01/02 теперь закрыты в коде main), новых critical/high/medium
  аудитом не подтверждено.
  Exact-head CI2123 backend/380 frontend/Handoff зелёный, CLI done подтвердил
  merge. Product/schema/workflows/locks/production не менялись audit PR.

- TASK-0145: [PR #104](https://github.com/nmetluk/whois-watcher/pull/104), merge
  `1073f1e8a5037ce6e57376760b02ca271deace23`. Patched Node dev tools/primary
  matrix:18 affected nodes/25GHSA→0known records; runtime5entries/constraints,
  browser target/CI Node22 и существующие380tests/lint0 сохранены. Exact-head
  CI2123 backend/380 frontend/Handoff зелёный, CLI done подтвердил merge.
  Production не обновлялся; audit0 не означает отсутствие любых рисков.

- TASK-0144: [PR #102](https://github.com/nmetluk/whois-watcher/pull/102), merge
  `88389d8f3e7adc14bb636242f02c286ace1a00b5`. Patched Python dev tools/primary
  matrix/frozen compatibility, full export6raw/4GHSA→0known records на3.11/3.12,
  universal runtime pins+markers идентичны; expected metadata143 остаётся.
  Formatter AST/SQL/EOF-only proof, exact-head CI2123 backend/380 frontend
  зелёный, CLI done подтвердил merge. Production не обновлялся.


- TASK-0141: [PR #100](https://github.com/nmetluk/whois-watcher/pull/100), merge
  `168ee19b1c5e58034f121fbdf7a967a0cbc7ebbd`. ESLint31errors/15warnings→0/0,
  обязательный lint0 CI, hook lifecycle/current state/typed validation guards
  сохранены. Exact-head CI2123 backend/380 frontend +3VDS smoke зелёные,
  CLI done подтвердил merge. F07 закрыт в коде main, production не обновлён.


- TASK-0140: [PR #98](https://github.com/nmetluk/whois-watcher/pull/98), merge
  `bfb589ec92750b6930388c495200591fbdf7958b`. Typed bounded import SQL/actual
  IDs/input order/quota/atomic T-C-I сохранены, cold10rows90→7 SQL при chunk200.
  Exact-head CI2123 backend/345 frontend зелёный, CLI done подтвердил merge.
  F06 закрыт в коде main, production не обновлялся.


- TASK-0138: [PR #96](https://github.com/nmetluk/whois-watcher/pull/96), merge
  `e95601305286d4224b2a1975802094184da7d5fc`. ADR047 durable subscription intent/
  SQL receipt/recovery, initial download slots/epoch fencing, commit_unknown/
  cancellation и backlog health приняты. Followup original identity/ownership
  и ops P2 исправлены до merge. Exact-head CI2095 backend/345 frontend зелёный,
  CLI done подтвердил merge. F04 закрыт в коде main, production не обновлялся.


- TASK-0142: [PR #94](https://github.com/nmetluk/whois-watcher/pull/94), merge
  `b73450457fabb8fa5f86d6c4b2a29c4692f24c4c`. F08 закрыт в коде main:
  typed Redis admission/atomic multi-budget TTL/429/503/no side effects,
  active Limits/DI/HEAD/exemptions и RU/EN owned error/manual retry states.
  Exact-head CI1991 backend +337 frontend зелёный, CLI done подтвердил merge.

- TASK-0139: [PR #92](https://github.com/nmetluk/whois-watcher/pull/92), merge
  `9c797263b3dd3be283e5b975693388fae6c1bd2e`. F05 закрыт в коде main:
  typed runtime portfolio contract/real producer fixtures/error/retry/state
  guards; SSL issuer P2/Wishlist negative tests P3 исправлены до merge.
  Exact-head CI1926 backend +277 frontend зелёный, CLI done подтвердил merge.

- TASK-0136: [PR #90](https://github.com/nmetluk/whois-watcher/pull/90), merge
  `604ce32f3fe3cea81da92781c1c510c7bbe61a23`. F02 закрыт в коде main:
  strict bulk contract, scoped actual counts/batch queries/atomic rollback,
  post-commit audit/typed client. P2 active app Limits исправлен до merge.
  Exact-head CI1924 backend +153 frontend зелёный, CLI done подтвердил merge.

- TASK-0137: [PR #88](https://github.com/nmetluk/whois-watcher/pull/88), merge
  `1d7d6f92c239921f8a47bf3d8e972ebcff4ba693`. F03 закрыт в коде main:
  ID parser/guards, scoped detail/delete, committed deletion/ownership.
  Exact-head CI1891 backend +146 frontend зелёный. F02 bulk count не менялся.

- TASK-0135: [PR #86](https://github.com/nmetluk/whois-watcher/pull/86), merge
  `f6ea519cbd4538fa77df93556ea10bee298a61a8`. F01 устранён в main runtime:
  audit0known records, совместимость/RequestKey gate приняты. Exact-head
  CI1865 backend +146 frontend зелёный. Metadata exception остаётся явным,
  TASK-0143 open; dev-only residuals — TASK-0144, production не обновлялся.

- TASK-0134: [PR #84](https://github.com/nmetluk/whois-watcher/pull/84), merge
  `4de7754767fcf2b60b68be77e601daa3e30b180b`. Аудит принят как fix-then-go:
  F01 high, F02–F05/F08 medium, F06/F07 low; findings ещё не исправлены.
  1857 backend +146 frontend exact-head CI зелёные; product tree не менялся.

- TASK-0110: [PR #82](https://github.com/nmetluk/whois-watcher/pull/82), merge
  `582f824f95bb5a290d76e678baf94961e8cbe259`. Агрегаты/статистика и read
  сценарии приняты; 1857 backend + 146 frontend, пять PostgreSQL tests зелёные.

- TASK-0109: [PR #80](https://github.com/nmetluk/whois-watcher/pull/80), merge
  `221023be6f0bed7d1b8908afcf0a6da2f3e4ccf6`. Пагинация/поиск приняты;
  1757 backend + 114 frontend, PostgreSQL health/50k/parent routing зелёные.

- TASK-0108: [PR #78](https://github.com/nmetluk/whois-watcher/pull/78), merge
  `e91241e1c0da1ba0a5d7a5ffcfc6700e59365328`. CSV P2 исправлен и принят;
  1695 backend + 107 frontend, пять PostgreSQL separator regressions зелёные.
- TASK-0107: [PR #76](https://github.com/nmetluk/whois-watcher/pull/76), merge
  `5d0edf3394829ea38702716f8612cfe9ab92918f`. Оба P2 исправлены и приняты;
  1601 backend + 94 frontend, PostgreSQL DENIC/rollback/cleanup зелёные.
- TASK-0106: [PR #74](https://github.com/nmetluk/whois-watcher/pull/74), merge
  `f7a0670d374e537e91a1e09fd3744cf795f4a2cc`. Группы приняты;
  1512 backend + 78 frontend, PostgreSQL ownership/cascade/filter зелёные.
- TASK-0105: [PR #72](https://github.com/nmetluk/whois-watcher/pull/72), merge
  `a424d873525f3ef0cb564137204ca6ed03688a5f`. Настройки приняты;
  1443 backend + 64 frontend в CI, PostgreSQL round-trip/ownership зелёные.
- TASK-0104: [PR #66](https://github.com/nmetluk/whois-watcher/pull/66), merge
  `89807bbca245b6896a646c1da3c33830ccb43203`. Добавление домена принято;
  1298 backend + 16 frontend в CI, три VDS smoke зелёные.
- TASK-0133: [PR #69](https://github.com/nmetluk/whois-watcher/pull/69), merge
  `99afc37fc8014e8bdbc937d2f75e5d17472ac2b6`. Проверяемый handoff принят.
- Все done подтверждены новым CLI через GitHub. Production этими merge
  не обновлялся; настоящий мобильный Telegram smoke не заявляется.

## Архитектору

При ревью TASK-0154 проверить обоснование диагноза или пробела наблюдений и определить, какой контроль позволит возобновить PR #128.
