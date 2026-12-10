# TASK-0145 — Node dev tooling security refresh

Сессия начата2026-12-10, отчёт2026-12-11 (Europe/Moscow), Codex.
[Issue103](https://github.com/nmetluk/whois-watcher/issues/103). Clean отдельная
копия от main `296686359643eb4abe1e3c6a4f9d2bab0440b710`, ветка
`task/0145-node-dev-tooling-security-refresh`. CLI claim --owner codex опубликован
`d5fd9e3`; AGENTS/CLAUDE/handoff contract/ACTIVE/STATE/task/EXECUTOR/Issue103 и
приёмка144 прочитаны, frozen Python dependencies/hooks установлены. Старую144
и чужие checkout сохранил; другие задачи/audit146/conditional143/147 не брал.

## Fresh baseline / final

[Exact package/engine/peer/advisory/path inventory](2026-12-11_task-0145-node-tooling-inventory.json).
Native macOS arm64, local default Node26.0.0/npm11.12.1 зафиксирован отдельно.
Основные проверки — реальный Node22.24.0/npm10.9.9: официальный binary release
из nodejs.org, archive SHA256 сверён с SHASUMS256 (digest в inventory), без смены
CI major/minimum. Node26 не использован как доказательство22. В CI остаётся22.

Baseline: настоящий npm ci от исходного lock, full/omit-dev npm audit --json
на26 и22, на22 также --engine-strict --strict-peer-deps. Final: настоящий frozen
npm ci с теми же strict flags на22, audit/ls/explain, не audit fix --force.
Никаких overrides/advisory ignores/legacy-peer-deps/удаления tools ради counts.

| Scope / величина | Baseline | Final |
|---|---:|---:|
| Affected package/node entries |18|0|
| Direct advisory records / unique GHSA |25 /25|0 /0|
| Packages с собственными advisory objects |10|0|
| Inherited wrappers без новых GHSA |8|0|
| Omit-dev known records |0|0|
| Lock package entries включая root |241|246|
| npm full metadata dependency total |240|245|

Baseline npm aggregate severity именно package entries:10moderate/7high/
1critical; это не severity25 advisories и не incidents. Wrappers: ESLint,
@eslint/config-array, typescript-eslint и5 @typescript-eslint packages —
унаследованные via edges, не ещё8 disclosures. Inventory сохраняет raw via/
source/url/range/CVE/GHSA и primary severity отдельно от aggregate npm severity.
В compact npm explain graph циклические ссылки без location разрешаются только
по уникальной паре name+version в lock, не принимаются за root webapp; фактический
absolute project root нормализован в пустую location.

npm omit-dev metadata по-прежнему содержит full dependency counts: их нельзя
читать как245 runtime packages. Runtime closure —5 уникальных lock entries
(React/ReactDOM/scheduler/PT Sans/material-symbols) плюс root. Все5 entries
before/after строго идентичны, включая versions/resolved/integrity; root runtime
constraints тоже прежние. Omit-dev0 не означает отсутствие tooling/build риска.

## Primary matrix / исправления

Primary GitHub advisory metadata получена по всем25 GHSA; каждый matching
range проверен semver относительно реального baseline version. Таблица показывает
ветку, в которую попадает baseline; дополнительные major branches сохранены
в primary source. Final versions не попадают в эти ranges. Это known-feed/date
scope, не доказательство отсутствия любых рисков; PoC/resource tests не запускались.

| Package / baseline → final | Primary GHSA / severity | Primary range matching baseline / fixed |
|---|---|---|
| baseline-browser-mapping 2.10.33→2.11.43 | [GHSA-w5vr-8v7q-w6rv](https://github.com/advisories/GHSA-w5vr-8v7q-w6rv) / medium | `>= 2.0.0, < 2.11.0` / 2.11.0 |
| brace-expansion 5.0.6→5.1.4 | [GHSA-3jxr-9vmj-r5cp](https://github.com/advisories/GHSA-3jxr-9vmj-r5cp) / high | `>= 3.0.0, < 5.0.7` / 5.0.7 |
| brace-expansion 5.0.6→5.1.4 | [GHSA-mh99-v99m-4gvg](https://github.com/advisories/GHSA-mh99-v99m-4gvg) / high | `>= 4.0.0, < 5.0.8` / 5.0.8 |
| brace-expansion 5.0.6→5.1.4 | [GHSA-rgw5-rvv9-x895](https://github.com/advisories/GHSA-rgw5-rvv9-x895) / high | `>= 4.0.0, < 5.0.9` / 5.0.9 |
| brace-expansion 5.0.6→5.1.4 | [GHSA-q2hr-2g5m-vwhr](https://github.com/advisories/GHSA-q2hr-2g5m-vwhr) / medium | `>= 4.0.0, < 5.0.12` / 5.0.12 |
| brace-expansion 5.0.6→5.1.4 | [GHSA-qhr7-859c-m2p7](https://github.com/advisories/GHSA-qhr7-859c-m2p7) / high | `>= 4.0.0, < 5.0.11` / 5.0.11 |
| brace-expansion 5.0.6→5.1.4 | [GHSA-6j4f-fj2g-mc7p](https://github.com/advisories/GHSA-6j4f-fj2g-mc7p) / high | `>= 4.0.0, < 5.0.10` / 5.0.10 |
| browserslist 4.28.2→4.29.6 | [GHSA-c83g-rgw3-j3cx](https://github.com/advisories/GHSA-c83g-rgw3-j3cx) / high | `<= 4.28.6` / 4.28.7 |
| browserslist 4.28.2→4.29.6 | [GHSA-73wf-gq98-2v4g](https://github.com/advisories/GHSA-73wf-gq98-2v4g) / high | `<= 4.28.6` / 4.28.7 |
| cross-spawn 7.0.6→7.1.2 | [GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m) / critical | `>= 7.0.0, < 7.1.0` / 7.1.0 |
| cross-spawn 7.0.6→7.1.2 | [GHSA-m6qr-m48x-3xhh](https://github.com/advisories/GHSA-m6qr-m48x-3xhh) / high | `>= 7.0.4, < 7.1.0` / 7.1.0 |
| cross-spawn 7.0.6→7.1.2 | [GHSA-w3gc-668g-rf8f](https://github.com/advisories/GHSA-w3gc-668g-rf8f) / high | `>= 7.0.0, < 7.1.1` / 7.1.1 |
| minimatch 10.2.5→11.0.12 | [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) / medium | `>= 7.0.0, < 11.0.1` / 11.0.1 |
| minimatch 10.2.5→11.0.12 | [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) / medium | `>= 7.4.0, <= 11.0.7` / 11.0.8 |
| nanoid 3.3.12→3.3.20 | [GHSA-28wg-ghj8-5hjv](https://github.com/advisories/GHSA-28wg-ghj8-5hjv) / high | `< 3.3.16` / 3.3.16 |
| nanoid 3.3.12→3.3.20 | [GHSA-2v37-7h3g-55p8](https://github.com/advisories/GHSA-2v37-7h3g-55p8) / high | `< 3.3.18` / 3.3.18 |
| postcss 8.5.15→8.5.34 | [GHSA-fxqj-rqcc-2cmp](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) / medium | `<= 8.5.22` / 8.5.23 |
| postcss 8.5.15→8.5.34 | [GHSA-r28c-9q8g-f849](https://github.com/advisories/GHSA-r28c-9q8g-f849) / high | `<= 8.5.17` / 8.5.18 |
| source-map-js 1.2.1→1.3.0 | [GHSA-68fv-2mgg-jv7q](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) / high | `>= 1.0.0, < 1.2.2` / 1.2.2 |
| vite 8.0.16→8.4.2 | [GHSA-698v-4r3x-3vcv](https://github.com/advisories/GHSA-698v-4r3x-3vcv) / medium | `>= 8.0.0, <= 8.1.5` / 8.1.6 |
| vite 8.0.16→8.4.2 | [GHSA-r825-w8mm-5pxw](https://github.com/advisories/GHSA-r825-w8mm-5pxw) / medium | `>= 8.0.0, <= 8.1.5` / 8.1.6 |
| vite 8.0.16→8.4.2 | [GHSA-587h-7wmj-h5pm](https://github.com/advisories/GHSA-587h-7wmj-h5pm) / high | `>= 8.0.0, <= 8.1.5` / 8.1.6 |
| vite 8.0.16→8.4.2 | [GHSA-9jrq-w75r-8gcw](https://github.com/advisories/GHSA-9jrq-w75r-8gcw) / low | `>= 8.0.0, <= 8.1.5` / 8.1.6 |
| vite 8.0.16→8.4.2 | [GHSA-rq7h-c2jc-7f22](https://github.com/advisories/GHSA-rq7h-c2jc-7f22) / medium | `>= 8.0.0, <= 8.1.5` / 8.1.6 |
| zod 4.4.3→4.6.7 | [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) / high | `< 4.6.6` / 4.6.6 |

### Paths / prerequisites / reachability

- ESLint→config-array/minimatch→brace-expansion и typescript-eslint→utils/
  parser/estree/type-utils→minimatch: glob expansion/escaping зависит от patterns.
  Lint/build читают PR-controlled source/config/filenames, поэтому dev-only не
  объявляется unreachable. Escaping finding может дать неверный match, resource
  findings требуют специально сформированного pattern; этого не проверял.
- ESLint→cross-spawn: primary critical/high относятся к Windows command/batch/
  argument quoting и способу использования API. Нынешний CI Linux, local macOS,
  но Windows contributors/tool callers возможны. Не выдаётся за browser/runtime
  RCE или невозможность эксплуатации вообще; применён upstream fixed range.
- react-hooks→Babel core/helper-compilation-targets→browserslist→baseline mapping:
  untrusted custom stats/query/invalid input и cache growth prerequisites.
  Checked-in config не предоставляет внешний API к этим функциям, однако build
  inputs могут меняться в PR. Browser target по-прежнему es2020, не менялся вслед
  за browser database update; deferred/ignored security records не оставлены.
- Vite→PostCSS→nanoid/source-map-js: sourceMappingURL/previous maps, indexed map
  offsets, размеры custom/non-secure generators. Проверял metadata/path и обычный
  build, не вредоносные maps/sizes. Package presence не доказательство вызова
  каждой уязвимой функции; untrusted source/maps в dev/CI остаются условием риска.
- Vite dev/open-editor findings зависят от работающего dev server, custom
  middleware/allowed paths, Windows/editor choices и доступа к endpoints. Наши
  public production assets — static nginx, не Vite server; это не blanket
  unreachable для разработки. Нормальный localhost smoke не является PoC и
  не доказывает Windows exploit behavior. Все5 records закрыты version fix.
- react-hooks→zod: oversized constrained collections при валидации. Не новый
  backend/API input surface, но lint/compiler/config inputs могут быть untrusted;
  применён patch без стрессовых payloads. Runtime React dependencies не менялись.

Audit не выявляет новые unknown risks/злонамеренные поставки; scope — актуальные
known advisories и ordinary compatibility. Production/пользовательских данных,
Telegram/external-system/load/exploit probes нет. Неразрешённых records final
full/omit-dev не осталось, severity не понижалась.

## Resolver / versions / engines / peers

До изменения checkout опубликован
[primary/resolver/engine plan](https://github.com/nmetluk/whois-watcher/issues/103#issuecomment-7600191625).
Canonical scratch resolution на22 сначала исправил3 direct dev ranges, затем
обычный npm update baseline-browser-mapping/browserslist/cross-spawn/zod в
upstream ranges. Только package.json/package-lock; не blind force-fix.

| Tool | Baseline lock | Final lock / direct bound | Engines/peers |
|---|---|---|---|
| Vite |8.0.16|8.4.2 / ^8.4.2|node^20.19 или>=22.12; текущая поддерживаемая8.4 minor|
| ESLint |10.4.1|10.16.0 / ^10.16.0|node^20.19/^22.13/>=24; current supported10|
| typescript-eslint |8.60.1|8.75.0 / ^8.75.0|node^18.18/^20.9/>=21.1; peerESLint^8.57/^9/^10; TS>=4.8.4<6.1|
| TypeScript |6.0.3|6.0.3 / прежнее~6.0.2|Latest7.0.2 не выбран: вне peer range, не force/override|
| Vitest |5.1.2|5.1.2, прежний exact pin|node^22.12/^24/>=26; peerVite^6.4/^7/^8|
| plugin-react |6.0.2|6.0.2, прежний bound|peerVite^8, node^20.19/>=22.12|
| jsdom |31.0.1|31.0.1, прежний exact pin|УЖЕ baseline node^22.22.2/^24.15/>=26; нового floor нет|
| @eslint/js / react-hooks |10.0.1 /7.1.1|те же|Peer ESLint10 поддержан, все rules/scope прежние|

[Vite release8.4.2](https://github.com/vitejs/vite/releases/tag/v8.4.2),
[Vite support](https://vite.dev/releases), [ESLint support](https://eslint.org/version-support/),
[ESLint releases](https://github.com/eslint/eslint/releases),
[typescript-eslint8.75](https://github.com/typescript-eslint/typescript-eslint/releases/tag/v8.75.0).
Exact registry versions/engines/peers сохранены в package inventory/lock;
version-specific metadata доступна также registry.npmjs.org/package/version.
Latest-tag release metadata проверена до выбора. Major direct upgrades не
понадобились; последние версии всех пакетов не навязывались ради new defaults.

Точная lower-bound проверка через semver: все final lock nodes с engines.node
допускают и22.22.2 (прежний floor), и22.24.0. Реальный npm ci engine-strict/
strict-peer-deps и npm ls --all не содержат EBADENGINE/peer problems. Ранний
progress предположил новый floor latest jsdom; после чтения baseline lock
уточнено, что тот же floor уже был у31.0.1; package/engine policy не менялись.

83 lock version/add/remove nodes:64updated/12added/7removed. Это upstream
ESLint cache graph, Vite/Rolldown1.4 native alternatives и согласованные security
transitives, не ручная pruning/удаление tests или packages ради audit0. Net+5
package entries, optional metadata33→29; audit category totals пересекаются.
Новые transitive majors (например minimatch11/file-entry-cache11/flat-cache6)
приходят через supported upstream ranges, не через unsupported root overrides.
Все root dev tools остаются, даже не затронутые advisories.

## Compatibility / проверки / границы

Node22.24.0/npm10.9.9 frozen ci+strict engines/peers, lint0, все **380 existing
frontend tests**, tsc/build/prebuild icon check прошли. Новые tests не добавлялись,
старые не удалялись/не skipped; source/tests/config не менялись. Existing real
locale/fetch/App/StrictMode/current-state/late/unmount/pending/input/File/manual
retry/query/filter/group/sort/page/scroll/card-back/DTO/DENIC/SSL/CSV guards
выполнены новым tooling graph. Не mirror-тесты YAML/lock formatting.

Bounded normal localhost smoke на22 через настоящие Vite8.4 APIs: dev server
127.0.0.1/random port отдаёт /app/ и transformed main module с resolved ReactDOM
module; preview собранного dist отдаёт module JS/CSS по /app/assets, локальные
PT Sans/material-symbols, без Google Fonts links. Fetch timeout5s, connections
closed; оба server закрыты finally, Node процесс завершён. Telegram SDK URL
в index только прочитан, не запрашивался; /api proxy/backend не вызывались.
Это toolpath smoke, не реальный browser/мобильный Telegram UX claim, не security
probe. Два первоначальных harness selectors исправлены под transformed module
URL/module script (не внешний SDK); это не product defects/source adaptations.

Frozen Ruff/Black327/mypy189/handoff validate144 и pre-commit all-files проходят,
links/diff чистые. Полный backend2123/PG/Redis/migrations и реальный Linux CI
Node22 закрепляются в code CI перед submit; status commit отдельно проверяется.
Локальные DB/Redis для этой Node задачи не поднимались. Python144/uv.lock/
pytest cap147/aiogram-aiohttp exception143 остаются прежними; новый unsupported
Python graph не утверждается. Backend/schema/ADR047/import SQL/auth/rate,
React/ReactDOM/fonts/icons, browser target/base, runtime DTO/locales/UX,
ESLint rules/severity/full source-test scope/--max-warnings=0, scripts и CI
VDS/fork routing/permissions/timeouts/concurrency/random ports/tmpfs/cache trust
не менялись. Нет production migration/deploy или самостоятельного merge/done.
Архитектурных вопросов по расширению runtime/engine/peer/schema scope нет.

[PR #104](https://github.com/nmetluk/whois-watcher/pull/104). Code CI/submit/final
SHA evidence публикуются перед архитектурным review; самостоятельно merge/done
и следующие задачи не выполнять.

## Published code CI / submit / evidence correction

Code/validated head `f4e547c0ecaddddee370f5a9daa7555cdd377b8f`:
[full CI success](https://github.com/nmetluk/whois-watcher/actions/runs/48647453418),
[Handoff success](https://github.com/nmetluk/whois-watcher/actions/runs/48647453333).
Реальный Linux CI Node **22.23.5**, npm **10.9.9** (existing cache/Node22 policy):
npm ci reports0vulnerabilities, lint0, **380 tests**, tsc/build/icon gate success.
Backend **2123 passed**, PostgreSQL/Redis/migrations/Ruff/Black/mypy зелёные.
Local22.24 не подменяет этот CI22.23.5; engine predicate дополнительно проверен
для22.23.5. [Issue evidence](https://github.com/nmetluk/whois-watcher/issues/103#issuecomment-7600463068).

PR104 non-draft, canonical CLI submit проверил code SHA и записал in_review/
validated_head_sha. В отдельном status/evidence commit исправлена attribution
Browserslist→react-hooks/Babel и compaction npm explain cycle references: root
не подставляется при отсутствующем location, пары name+version однозначно
разрешены через lock, реальный absolute root нормализован. Raw advisory/fix
counts и package-lock не менялись; это correction отчёта, не dependency/source
adaptation. Полный CI конечного status SHA проверяется отдельно и публикуется
в PR/Issue перед передачей архитектору; submit ради status SHA не повторяется.
Самостоятельных merge/done/deploy/следующих задач нет.
