# Приёмка аудита TASK-0134 и назначение TASK-0135

Дата: 2026-12-10. Роль: архитектор. PR #84 / Issue #83.
Принят head `83bffb54a0dfae41dade4b259839158453a15341`, validated docs head
`25bce65d84100dcab698b24a08dede36b4d079de`.
[Review](https://github.com/nmetluk/whois-watcher/pull/84#pullrequestreview-6276186309).

Прочитаны audit/session, восемь follow-up tasks и source paths; product tree
в PR не меняется. Принимается fix-then-go: 1high/5medium/2low. Наличие findings
не препятствует done самого выполненного аудита, но fixes не закрыты и
production-ready не объявляется. Limitations отчёта сохраняются.

Независимо проверены runtime aiohttp pin и два первичных GHSA — ссылки,
affected/fixed и call paths отражены в уточнённом TASK-0135. Ordinary evidence
F02/F03/F05/F06 соответствует коду/контрактам; повторены локально182
transfer/portfolio/reads unit-теста и ESLint31errors/13warnings. Локальный
полный PostgreSQL/Redis run/новые frontend tests/эксплуатационные/нагрузочные/
external/production/mobile проверки архитектором не заявляются.

F04 принят как доказанный порядок вызовов до commit и потенциальный gap по
коду, не как доказанная real Redis job/worker race. ARQ None — допустимая
дедупликация, не доказательство публикации job. Будущий TASK-0138 обязан
проверять реальные Job/None/commit/failure/recovery; гарантия и ADR gate
зафиксированы архитектором отдельно. F08 принят как отсутствие API limiter
по reviewed call paths, не как доказанное отсутствие production perimeter.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48497850469)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48497850864)
подтверждены checks/логами: 1857 backend +146 frontend, PostgreSQL/Redis,
Ruff/Black/mypy178/build success. ESLint не входит в этот gate и описан F07.
Handoff validate:139tasks. Документы — локальные ссылки/diff check/hooks.

PR #84 слит с --match-head-commit проверенного head, merge
`4de7754767fcf2b60b68be77e601daa3e30b180b`. После fast-forward main CLI done
подтвердил настоящий merge и записал done/merge_commit/INDEX. Issue #83
закрывается после публикации состояния. Production/deploy/миграций нет.

Следующее единственное назначение:
[TASK-0135 / Issue #85](https://github.com/nmetluk/whois-watcher/issues/85),
Python runtime security refresh/triage. Совместимость Python3.11/CI3.12,
обычные небольшие тесты, существующие guards/DI/PSL/X509/CSV/auth; Node graph
только inventory. Схема/outbox/API rate-policy/workflows и следующие findings
не смешиваются. Новый claim/ветка/PR, session/submit/final checks на review.

По вопросам аудитора опубликованы решения в TASK-0138/0142: durable intent,
eventual at-least-once, post-commit publish/recovery, конкретный outbox ADR
review до первой миграции; отдельные per-user API budgets, atomic accounting,
429/Retry-After и Redis-unavailable503 fail closed. Эти задачи пока open,
реализация/production policy не меняются. Предварительная очередь после135:
137→136→139→142→138→140→141, каждое назначение отдельно. Старый план всех19
рекомендаций/TASK-0111…0131 и общий TASK-0129 сохранён.
