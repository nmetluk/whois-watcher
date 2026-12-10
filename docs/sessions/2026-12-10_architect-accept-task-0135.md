# Приёмка TASK-0135 и назначение TASK-0137

Дата:2026-12-10. Роль:архитектор. PR #86 / Issue #85.
Принят final head620794cf4b7c89ab3de9bf8e862a5dc968b66a25,
validated code de33e93b557437a96bd611ec913b5f6c22ddcd7f.
[Review](https://github.com/nmetluk/whois-watcher/pull/86#pullrequestreview-6277277137).
Блокирующих замечаний в scope задачи не осталось.

Рассмотрены manifest/semantic lock diff, triage157baseline runtimeGHSA,
source adaptation только двух shared typed RequestKey и fixtures, новые
localhost/real Redis compatibility tests и open TASK-0143. У runtime fixed
pinsaiohttp3.14.5/cryptography51.0.1/dnspython2.9.2 и transitives. Подъём
virtualenv необходим из-за runtimefilelock4; связанные solver pins отражены,
Node/workflows/schema/icon assets не менялись. Lock project metadata
соответствует0.16.0 без release bump. Auth/JSON/HMAC/TTL/CORS policy сохранена.

Согласованный root override единственный: aiohttp>=3.14.5,<3.15 при сохранённых
aiogram[redis]3.22/Redis5.2.1/ARQ0.28. uv pip check независимо показывает ровно
один aiogram→aiohttp mismatch: check не green, graph не upstream-supported.
Риск metadata exception принят условно на gates/явный TASK-0143, не скрыт.
Новые RequestKey экземпляры общие, TYPE_CHECKING без cycle; signed payload
user остаётся прежним. Warning filters/private once-state не менялись.

Независимо локально Python3.11/3.12: отдельно fresh signed2/2 и mounted-first
1/1 каждый, затем по82 transport/add/transfer/DNS/X509 tests. Runtime pip-audit
по frozen export на3.12:60packages/0known records, без ignore. Это не отсутствие
всех рисков. Full/dev Black/pytest6raw/4GHSA остаются deferred; заведён отдельный
open TASK-0144. Node18affected nodes/omit-dev0 из session не перепутаны с runtime.
Локальные настоящие Redis FSM/ARQ/полный PostgreSQL suite архитектором не
повторялись, их source/CI evidence рассмотрены. Нет новых production/mobile/
эксплуатационных/нагрузочных/external проверок.

[Exact-head CI](https://github.com/nmetluk/whois-watcher/actions/runs/48514110684)
и [Handoff](https://github.com/nmetluk/whois-watcher/actions/runs/48514110732)
подтверждены checks/логами:1865backend/146frontend, оба новых real Redis
compatibility gates/client/webhook/signed tests, Ruff/Black/mypy/build success.
PR слит с --match-head-commit, merge f6ea519cbd4538fa77df93556ea10bee298a61a8.
Fast-forward main и CLI done подтвердили реальный merge, записали
status/merge_commit/INDEX. Issue #85 закрывается после публикации состояния.
F01 закрывается в коде main, production этими действиями не обновлён.

Следующее единственное назначение:
[TASK-0137 / Issue #87](https://github.com/nmetluk/whois-watcher/issues/87).
Контракт уточнён по legacy detail/delete/settings/group/bulk paths, valid_id
и repository guards. Общий ASCII/range parser, controlled invalid404/JSON400
до domain/cache SQL, scoped repository перенос detail/delete/subdomain SQL,
сохранённые DTO/ownership/cascade/commit и caches/Wishlist. Полный F02 bulk
count/action/schema refactor — TASK-0136, не смешивается. Новый main/claim/
ветка/PR, session/submit/final checks. Lock/override/RequestKey guards сохранить.

Очередь после137:136→139→142→138→140→141→144, отдельные назначения.
TASK-0143 conditional upstream removal gate, TASK-0144 dev tooling deferred
inventory; оба open, без claim. Остальные F02–F08, старый план19рекомендаций,
TASK-0111…0131 и общий0129 сохранены. Миграций и production deploy нет.
Документы: handoff validate/INDEX, локальные links, diff check и hooks.
