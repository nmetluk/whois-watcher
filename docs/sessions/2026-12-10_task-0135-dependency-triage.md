# TASK-0135 — dependency triage (2026-12-10)

Frozen baseline — main fc4637b; final manifests/lock — эта task-ветка. Это dependency metadata/call-path assessment, не exploitation/production incident report. Сырые записи и aliases не складываются в число независимых инцидентов. Никаких audit ignore flags не использовалось.

## Inventories

| Export/audit | Packages | Affected packages | Raw records | Dedup package/GHSA IDs |
|---|---:|---:|---:|---:|
| baseline runtime | 60 | 10 | 208 | 157 |
| baseline full (dev included) | 91 | 13 | 237 | 180 |
| final runtime Python3.11 | 60 | 0 | 0 | 0 |
| final runtime Python3.12 | 60 | 0 | 0 | 0 |
| final full Python3.12 | 91 | 2 | 6 | 4 |

Runtime exports проверены отдельно `uvx --python 3.11/3.12 pip-audit --no-deps --disable-pip -r ...`; build/dev не выданы за runtime. Экспорт universal может включать mutually-exclusive marker pins, поэтому package count не равен числу одновременно установленных packages. Требования/версии хешированы в uv.lock, SHA256 lock фиксируется в session. OS packages/base images/OpenSSL stdlib, remote SDK и isolated build backend не покрываются pip-audit requirements graph. Dockerfile устанавливает frozen --no-dev --no-install-project; hatchling — isolated build-system, не runtime pin.

## Runtime package decisions

R — реальный parsing path, C — условный path/preconditions не доказаны, N — указанный special API не найден/не настроен. Все baseline runtime records version-remediated: final audit на обоих interpreters не возвращает affected records. Это не обещание нулевого риска и не доказательство production exploitability.

| Package | Baseline | Final lock pins | Records / dedup | Решение и использование |
|---|---|---|---:|---|
| aiohttp | 3.12.15 | 3.14.5 | 81 / 49 | Обновлено. R/C: настоящий HTTP server/root/subapp и BodyPartReader; client paths proxy/WHOIS/RIR/subdomains/email. Server parsing/decompression/multipart потенциально достижимы. CookieJar persistence/DigestAuth/WebSocket/add_domain/add_static preconditions не используются приложением; это не доказывает все client conditions недостижимыми. |
| anyio | 4.13.0 | 4.14.2, 4.16.0 | 2 / 2 | Обновлено. C: httpx/whoisit transitive TLS path; специфическая IDNA host chain не доказана. Process-pool/to_process API не вызывается приложением. |
| certifi | 2026.4.22 | 2026.11.20 | 2 / 1 | Обновлено. C: TLS roots для Bot/HTTP clients. Конкретная цепочка с отозванным trust anchor не проверялась; roots обновлены. |
| cryptography | 45.0.7 | 51.0.1 | 13 / 7 | Обновлено. R/C: peer DER через x509.load_der_x509_certificate. PKCS7 decrypt/verification PolicyBuilder/SECT и non-contiguous external buffers не найдены в app. Python ssl handshake — отдельный stdlib stack; wheel OpenSSL fix не является заявлением о нём. |
| dnspython | 2.8.0 | 2.9.2 | 2 / 2 | Обновлено. R: async resolver разбирает DNS wire names; оба parsing ranges устранены. Некорректные ответы/эксплуатация не отправлялись. |
| filelock | 3.29.0 | 4.4.2 | 36 / 36 | Обновлено. N/C: tldextract cache_dir=None, bundled/offline PSL; app не вызывает read-write/SQLite/soft-lock APIs и не принимает lock paths. Dev virtualenv использует пакет отдельно. Наличие range не доказывает наличие/достижимость каждого более нового lock API в baseline. |
| multidict | 6.7.1 | 7.2.1 | 1 / 1 | Обновлено. N: headers mappings используются, но set union/subtraction над items views в app не найдены. Обновлено независимо от этой предпосылки. |
| pillow | 12.2.0 | 13.0.0 | 67 / 55 | Обновлено. N/C: matplotlib сохраняет собственные bounded PNG charts; сторонние image/font/PDF/TIFF/GIF/JPEG/WMF/FPX/MIC/Arrow/EXIF inputs или Image.show/Ghostscript в app не открываются. Generic pixel/filter preconditions не демонстрировались; не объявляется невозможность всех decoder bugs. |
| pydantic-settings | 2.14.1 | 2.16.4 | 1 / 1 | Обновлено. N: NestedSecretsSettingsSource/secrets_dir не сконфигурирован; используется settings/.env loader. Обновление не меняет schema/defaults. |
| urllib3 | 2.7.0 | 2.8.0 | 3 / 3 | Обновлено. C: Sentry/requests transitives; PSL URLs offline. Proxy/streaming deflate/chunked preconditions не проверялись, пакеты обновлены. |

Latest stable versions/requires-dist сверены по [PyPI JSON](https://pypi.org/pypi/aiohttp/json) и project release notes: [aiohttp](https://docs.aiohttp.org/en/stable/changes.html), [cryptography](https://cryptography.io/en/latest/changelog/). cryptography upper bound поднят с <46 до <52 для current 51.0.1; используемый DER/UTC/SAN/fingerprint API проверяется локальными fixtures. filelock4 потребовал обновить dev-only virtualenv21.3.3→21.17.2 (старый constraint filelock<4); сопутствующие distlib/python-discovery/packaging обновлены resolver, не отдельный tooling upgrade. Aiogram/ARQ/Redis/pydantic constraints не override.

## Единственное опубликованное metadata исключение

| Package | Published requirement | Resolved | Статус |
|---|---|---|---|
| aiogram[redis]3.22.0 | aiohttp>=3.9,<3.13 | aiohttp3.14.5 | Известный mismatch; только explicit root override >=3.14.5,<3.15, [решение](https://github.com/nmetluk/whois-watcher/issues/85#issuecomment-7580174098) |
| aiogram[redis]3.22.0 | redis[hiredis]>=5.0.1,<5.3 | redis5.2.1 | Соблюдён |
| ARQ0.28.0 | redis[hiredis]>=4.2,<6 | redis5.2.1 | Соблюдён |
| aiogram3.22.0 | pydantic>=2.4.1,<2.12 | pydantic2.11.10 | Соблюдён |

`uv pip check` не зелёный: ровно aiogram→aiohttp. Это не upstream-supported graph. Installed metadata/wheels не редактировались, extra не удалялся. Compatibility gates и ограничения — в основном session и TASK-0135; снятие исключения — open TASK-0143, не реализуется здесь.

## Полная runtime advisory matrix

Каждая строка — dedup package/GHSA из baseline; affected/fixed взяты из первичных GitHub advisory metadata. Severity — поле global GitHub advisory snapshot; publisher severity может отличаться (например multipart advisory). Ссылки ведут к upstream security advisory, при отсутствии — canonical GHSA. Условия/непроверенная reachability — в package decision выше. Все строки: version-remediated (audit final=0), не «эксплуатация подтверждена».

| Package | Advisory / source | Severity | Affected range | First patched | Решение |
|---|---|---|---|---|---|
| aiohttp | [GHSA-24c4-3p7v-29cm](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-24c4-3p7v-29cm) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-28qf-cpwq-vmc2](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-28qf-cpwq-vmc2) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-2fqr-mr3j-6wp8](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-2fqr-mr3j-6wp8) | low | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-2g87-pp6c-29x5](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-2g87-pp6c-29x5) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-2vrm-gr82-f7m5](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-2vrm-gr82-f7m5) | low | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-3rp8-rxj8-mvjw](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-3rp8-rxj8-mvjw) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-3wq7-rqq7-wx6j](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-3wq7-rqq7-wx6j) | low | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-494j-54xm-rwp3](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-494j-54xm-rwp3) | medium | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-4fvr-rgm6-gqmc](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-4fvr-rgm6-gqmc) | medium | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-4m7w-qmgq-4wj5](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-4m7w-qmgq-4wj5) | low | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-54jq-c3m8-4m76](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-54jq-c3m8-4m76) | low | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-5pv8-vvhc-h7jv](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-5pv8-vvhc-h7jv) | medium | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-5rmc-48h2-hvcm](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-5rmc-48h2-hvcm) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-5wr8-gcqf-gqf3](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-5wr8-gcqf-gqf3) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-63hf-3vf5-4wqf](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-63hf-3vf5-4wqf) | low | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-63hw-fmq6-xxg2](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-63hw-fmq6-xxg2) | medium | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-69f9-5gxw-wvc2](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-69f9-5gxw-wvc2) | low | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-6cjc-53gc-5rqm](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-6cjc-53gc-5rqm) | medium | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-6jhg-hg63-jvvf](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-6jhg-hg63-jvvf) | medium | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-6mq8-rvhq-8wgg](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-6mq8-rvhq-8wgg) | high | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-966j-vmvw-g2g9](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-966j-vmvw-g2g9) | low | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-9x8q-7h8h-wcw9](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-9x8q-7h8h-wcw9) | low | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-9xw5-w5jj-pvcg](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-9xw5-w5jj-pvcg) | high | `>= 2.0.0, < 3.14.4` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-c427-h43c-vf67](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-c427-h43c-vf67) | medium | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-cq5v-8q36-5273](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-cq5v-8q36-5273) | high | `<= 3.14.2` | 3.14.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-f9xw-jh8m-3mwq](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-f9xw-jh8m-3mwq) | medium | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-fh55-r93g-j68g](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-fh55-r93g-j68g) | low | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-g3cq-j2xw-wf74](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-g3cq-j2xw-wf74) | medium | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-g84x-mcqj-x9qq](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-g84x-mcqj-x9qq) | medium | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-gx76-c99x-2c96](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-gx76-c99x-2c96) | low | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-h4cc-hm5h-fmm9](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-h4cc-hm5h-fmm9) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-hcc4-c3v8-rx92](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-hcc4-c3v8-rx92) | low | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-hg6j-4rv6-33pg](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-hg6j-4rv6-33pg) | medium | `< 3.14.0` | 3.14.0 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-hpj7-wq8m-9hgp](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-hpj7-wq8m-9hgp) | medium | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-jg22-mg44-37j8](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-jg22-mg44-37j8) | medium | `< 3.14.0` | 3.14.0 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-jj3x-wxrx-4x23](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-jj3x-wxrx-4x23) | medium | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-jm3w-gw2p-xjfj](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-jm3w-gw2p-xjfj) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-m5qp-6w8w-w647](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-m5qp-6w8w-w647) | medium | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-m6qw-4cw2-hm4m](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-m6qw-4cw2-hm4m) | low | `<= 3.13.5` | 3.14.0 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-mfx4-hv73-q22v](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-mfx4-hv73-q22v) | medium | `<= 3.14.1` | 3.14.2 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-mq44-7p77-q5h7](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-mq44-7p77-q5h7) | medium | `<= 3.14.1` | 3.14.2 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-mqqc-3gqh-h2x8](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-mqqc-3gqh-h2x8) | low | `<= 3.13.2` | 3.13.3 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-mwh4-6h8g-pg8w](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-mwh4-6h8g-pg8w) | low | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-p998-jp59-783m](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-p998-jp59-783m) | medium | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-pqxq-w44r-73xw](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-pqxq-w44r-73xw) | medium | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-pw86-h8fm-j323](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-pw86-h8fm-j323) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-w2fm-2cpv-w7v5](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-w2fm-2cpv-w7v5) | medium | `<= 3.13.3` | 3.13.4 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-xcgm-r5h9-7989](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-xcgm-r5h9-7989) | medium | `<= 3.14.0` | 3.14.1 | Обновлено → 3.14.5 |
| aiohttp | [GHSA-xgw8-8ccx-rmqh](https://github.com/aio-libs/aiohttp/security/advisories/GHSA-xgw8-8ccx-rmqh) | high | `<= 3.14.3` | 3.14.4 | Обновлено → 3.14.5 |
| anyio | [GHSA-5p39-cfhj-2xmp](https://github.com/agronholm/anyio/security/advisories/GHSA-5p39-cfhj-2xmp) | medium | `< 4.14.2` | 4.14.2 | Обновлено → 4.14.2, 4.16.0 |
| anyio | [GHSA-82r6-8w77-94w6](https://github.com/agronholm/anyio/security/advisories/GHSA-82r6-8w77-94w6) | critical | `< 4.14.2` | 4.14.2 | Обновлено → 4.14.2, 4.16.0 |
| certifi | [GHSA-6q48-6c7w-9gw2](https://github.com/certifi/python-certifi/security/advisories/GHSA-6q48-6c7w-9gw2) | critical | `>= 2019.03.09, < 2026.10.18` | 2026.10.18 | Обновлено → 2026.11.20 |
| cryptography | [GHSA-537c-gmf6-5ccf](https://github.com/pyca/cryptography/security/advisories/GHSA-537c-gmf6-5ccf) | high | `>= 0.5.0, < 48.0.1` | 48.0.1 | Обновлено → 51.0.1 |
| cryptography | [GHSA-g6cj-pr64-35w5](https://github.com/pyca/cryptography/security/advisories/GHSA-g6cj-pr64-35w5) | high | `>= 44.0.0, < 50.0.0` | 50.0.0 | Обновлено → 51.0.1 |
| cryptography | [GHSA-jwv3-5hgf-82ww](https://github.com/pyca/cryptography/security/advisories/GHSA-jwv3-5hgf-82ww) | high | `>= 42.0.0, < 49.0.0` | 49.0.0 | Обновлено → 51.0.1 |
| cryptography | [GHSA-m2h6-j472-rp4c](https://github.com/pyca/cryptography/security/advisories/GHSA-m2h6-j472-rp4c) | medium | `>= 45.0.0, < 49.0.0` | 49.0.0 | Обновлено → 51.0.1 |
| cryptography | [GHSA-m959-cc7f-wv43](https://github.com/pyca/cryptography/security/advisories/GHSA-m959-cc7f-wv43) | low | `< 46.0.6` | 46.0.6 | Обновлено → 51.0.1 |
| cryptography | [GHSA-p423-j2cm-9vmq](https://github.com/pyca/cryptography/security/advisories/GHSA-p423-j2cm-9vmq) | medium | `>= 45.0.0, < 46.0.7` | 46.0.7 | Обновлено → 51.0.1 |
| cryptography | [GHSA-r6ph-v2qm-q3c2](https://github.com/pyca/cryptography/security/advisories/GHSA-r6ph-v2qm-q3c2) | high | `<= 46.0.4` | 46.0.5 | Обновлено → 51.0.1 |
| dnspython | [GHSA-45c3-73f7-pv4m](https://github.com/rthalley/dnspython/security/advisories/GHSA-45c3-73f7-pv4m) | high | `< 2.9.0` | 2.9.0 | Обновлено → 2.9.2 |
| dnspython | [GHSA-vvf4-9x63-8xvv](https://github.com/rthalley/dnspython/security/advisories/GHSA-vvf4-9x63-8xvv) | high | `< 2.9.2` | 2.9.2 | Обновлено → 2.9.2 |
| filelock | [GHSA-22wc-j8c9-7gxg](https://github.com/tox-dev/filelock/security/advisories/GHSA-22wc-j8c9-7gxg) | medium | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-386w-3w6q-9c53](https://github.com/tox-dev/filelock/security/advisories/GHSA-386w-3w6q-9c53) | low | `>= 3.13.2, <= 4.2.11` | 4.2.12 | Обновлено → 4.4.2 |
| filelock | [GHSA-567q-5qvw-pf92](https://github.com/tox-dev/filelock/security/advisories/GHSA-567q-5qvw-pf92) | low | `>= 3.22.0, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-57mc-wxv7-332q](https://github.com/tox-dev/filelock/security/advisories/GHSA-57mc-wxv7-332q) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-5qxg-3g64-7g62](https://github.com/tox-dev/filelock/security/advisories/GHSA-5qxg-3g64-7g62) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-69hj-f68j-2879](https://github.com/tox-dev/filelock/security/advisories/GHSA-69hj-f68j-2879) | medium | `<= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-6hxh-7x44-pwfg](https://github.com/tox-dev/filelock/security/advisories/GHSA-6hxh-7x44-pwfg) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-6w8w-m5rc-xhvp](https://github.com/tox-dev/filelock/security/advisories/GHSA-6w8w-m5rc-xhvp) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-7mx6-8qvh-pvc4](https://github.com/tox-dev/filelock/security/advisories/GHSA-7mx6-8qvh-pvc4) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-8f2v-28m2-26xx](https://github.com/tox-dev/filelock/security/advisories/GHSA-8f2v-28m2-26xx) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-8gxc-gmm5-cjc4](https://github.com/tox-dev/filelock/security/advisories/GHSA-8gxc-gmm5-cjc4) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-8mx5-7m5m-r77g](https://github.com/tox-dev/filelock/security/advisories/GHSA-8mx5-7m5m-r77g) | medium | `>= 3.10.0, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-9vhv-jxww-xfm5](https://github.com/tox-dev/filelock/security/advisories/GHSA-9vhv-jxww-xfm5) | low | `>= 3.20.4, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-c7vg-7rqj-fjhq](https://github.com/tox-dev/filelock/security/advisories/GHSA-c7vg-7rqj-fjhq) | medium | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-cwqr-hh33-gh44](https://github.com/tox-dev/filelock/security/advisories/GHSA-cwqr-hh33-gh44) | medium | `>= 3.20.4, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-cx2x-xp53-fq3w](https://github.com/tox-dev/filelock/security/advisories/GHSA-cx2x-xp53-fq3w) | medium | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-f37p-fqrx-f498](https://github.com/tox-dev/filelock/security/advisories/GHSA-f37p-fqrx-f498) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-f65c-c2qh-wf3m](https://github.com/tox-dev/filelock/security/advisories/GHSA-f65c-c2qh-wf3m) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-fff3-xpx8-wvvv](https://github.com/tox-dev/filelock/security/advisories/GHSA-fff3-xpx8-wvvv) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-fmp2-7mgr-gp5h](https://github.com/tox-dev/filelock/security/advisories/GHSA-fmp2-7mgr-gp5h) | medium | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-fq56-3cx3-fjxp](https://github.com/tox-dev/filelock/security/advisories/GHSA-fq56-3cx3-fjxp) | medium | `>= 3.22.0, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-gqj6-5294-r46r](https://github.com/tox-dev/filelock/security/advisories/GHSA-gqj6-5294-r46r) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-h4mc-mqxc-5vrm](https://github.com/tox-dev/filelock/security/advisories/GHSA-h4mc-mqxc-5vrm) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-hjx8-83j4-9x3q](https://github.com/tox-dev/filelock/security/advisories/GHSA-hjx8-83j4-9x3q) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-j77v-qg7h-37qr](https://github.com/tox-dev/filelock/security/advisories/GHSA-j77v-qg7h-37qr) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-j8f7-rjxc-mr56](https://github.com/tox-dev/filelock/security/advisories/GHSA-j8f7-rjxc-mr56) | medium | `>= 3.20.4, <= 4.0.8` | 4.0.9 | Обновлено → 4.4.2 |
| filelock | [GHSA-jcqr-c9r9-vgjh](https://github.com/tox-dev/filelock/security/advisories/GHSA-jcqr-c9r9-vgjh) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-jw9g-h6rh-jp8v](https://github.com/tox-dev/filelock/security/advisories/GHSA-jw9g-h6rh-jp8v) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-q5j8-xrw5-8mhf](https://github.com/tox-dev/filelock/security/advisories/GHSA-q5j8-xrw5-8mhf) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-qg3h-xpfc-449f](https://github.com/tox-dev/filelock/security/advisories/GHSA-qg3h-xpfc-449f) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-qhq2-c99f-cqjv](https://github.com/tox-dev/filelock/security/advisories/GHSA-qhq2-c99f-cqjv) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-rfpc-qcw5-3pc4](https://github.com/tox-dev/filelock/security/advisories/GHSA-rfpc-qcw5-3pc4) | medium | `>= 3.22.0, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-v4x8-3wr5-3wq8](https://github.com/tox-dev/filelock/security/advisories/GHSA-v4x8-3wr5-3wq8) | high | `>= 3.20.4, <= 4.2.0` | 4.2.1 | Обновлено → 4.4.2 |
| filelock | [GHSA-v72p-9mx4-gh3c](https://github.com/tox-dev/filelock/security/advisories/GHSA-v72p-9mx4-gh3c) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-vggp-mrgc-7g8j](https://github.com/tox-dev/filelock/security/advisories/GHSA-vggp-mrgc-7g8j) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| filelock | [GHSA-x3f4-g3q6-f985](https://github.com/tox-dev/filelock/security/advisories/GHSA-x3f4-g3q6-f985) | low | `< 4.3.0` | 4.3.0 | Обновлено → 4.4.2 |
| multidict | [GHSA-54p9-h82j-f925](https://github.com/aio-libs/multidict/security/advisories/GHSA-54p9-h82j-f925) | medium | `>= 6.7.0, <= 6.9.0` | 6.9.1 | Обновлено → 7.2.1 |
| pillow | [GHSA-22hg-r758-rrw9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-22hg-r758-rrw9) | high | `>= 7.2.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-24rc-8hj2-v98c](https://github.com/python-pillow/Pillow/security/advisories/GHSA-24rc-8hj2-v98c) | medium | `>= 9.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-254f-3936-288h](https://github.com/python-pillow/Pillow/security/advisories/GHSA-254f-3936-288h) | medium | `>= 5.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-27h8-gf7j-v5hc](https://github.com/python-pillow/Pillow/security/advisories/GHSA-27h8-gf7j-v5hc) | high | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-332p-7hrc-92wf](https://github.com/python-pillow/Pillow/security/advisories/GHSA-332p-7hrc-92wf) | critical | `>= 2.0.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-3j72-p6qg-6xp7](https://github.com/python-pillow/Pillow/security/advisories/GHSA-3j72-p6qg-6xp7) | high | `< 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-4558-3h8r-v8xp](https://github.com/python-pillow/Pillow/security/advisories/GHSA-4558-3h8r-v8xp) | medium | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-45hq-cxwh-f6vc](https://github.com/python-pillow/Pillow/security/advisories/GHSA-45hq-cxwh-f6vc) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-462x-pgg6-55fp](https://github.com/python-pillow/Pillow/security/advisories/GHSA-462x-pgg6-55fp) | medium | `>= 8.2.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-4rm8-3hmm-39fg](https://github.com/python-pillow/Pillow/security/advisories/GHSA-4rm8-3hmm-39fg) | medium | `< 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-4rr5-89j8-mwwm](https://github.com/python-pillow/Pillow/security/advisories/GHSA-4rr5-89j8-mwwm) | medium | `>= 11.3.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-4x4j-2g7c-83w6](https://github.com/python-pillow/Pillow/security/advisories/GHSA-4x4j-2g7c-83w6) | medium | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-58r4-6rv3-gfh8](https://github.com/python-pillow/Pillow/security/advisories/GHSA-58r4-6rv3-gfh8) | high | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-5x8w-8jj5-q52h](https://github.com/python-pillow/Pillow/security/advisories/GHSA-5x8w-8jj5-q52h) | critical | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-5x94-69rx-g8h2](https://github.com/python-pillow/Pillow/security/advisories/GHSA-5x94-69rx-g8h2) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-5xm2-6676-qcp9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-5xm2-6676-qcp9) | high | `>= 8.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-62p4-gmf7-7g93](https://github.com/python-pillow/Pillow/security/advisories/GHSA-62p4-gmf7-7g93) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-654x-cwwv-5j9c](https://github.com/python-pillow/Pillow/security/advisories/GHSA-654x-cwwv-5j9c) | medium | `>= 11.2.1, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-65qm-jvmh-6pqg](https://github.com/python-pillow/Pillow/security/advisories/GHSA-65qm-jvmh-6pqg) | high | `>= 9.2.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-6r8x-57c9-28j4](https://github.com/python-pillow/Pillow/security/advisories/GHSA-6r8x-57c9-28j4) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-74r2-7ff9-mjj2](https://github.com/python-pillow/Pillow/security/advisories/GHSA-74r2-7ff9-mjj2) | medium | `>= 5.4.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-78g4-xqwv-q3g8](https://github.com/python-pillow/Pillow/security/advisories/GHSA-78g4-xqwv-q3g8) | high | `>= 11.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-7mwm-ghpf-9vrm](https://github.com/python-pillow/Pillow/security/advisories/GHSA-7mwm-ghpf-9vrm) | high | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-8g5g-8vmr-9782](https://github.com/python-pillow/Pillow/security/advisories/GHSA-8g5g-8vmr-9782) | critical | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-8v84-f9pq-wr9x](https://github.com/python-pillow/Pillow/security/advisories/GHSA-8v84-f9pq-wr9x) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-9hw9-ch79-4vh6](https://github.com/python-pillow/Pillow/security/advisories/GHSA-9hw9-ch79-4vh6) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-9v9v-9qvf-h2hj](https://github.com/python-pillow/Pillow/security/advisories/GHSA-9v9v-9qvf-h2hj) | high | `< 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-c6hw-5grf-ff96](https://github.com/python-pillow/Pillow/security/advisories/GHSA-c6hw-5grf-ff96) | high | `>= 8.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-cp9v-662q-vvx9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-cp9v-662q-vvx9) | high | `>= 12.0.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-f2g6-542v-9j58](https://github.com/python-pillow/Pillow/security/advisories/GHSA-f2g6-542v-9j58) | high | `>= 5.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-fc9g-5qg7-mf45](https://github.com/python-pillow/Pillow/security/advisories/GHSA-fc9g-5qg7-mf45) | medium | `>= 9.2.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-fj7v-r99m-22gq](https://github.com/python-pillow/Pillow/security/advisories/GHSA-fj7v-r99m-22gq) | medium | `>= 5.2.0, < 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-g4qv-2jxx-769h](https://github.com/python-pillow/Pillow/security/advisories/GHSA-g4qv-2jxx-769h) | high | `>= 11.0.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-g7cr-3p24-7wf7](https://github.com/python-pillow/Pillow/security/advisories/GHSA-g7cr-3p24-7wf7) | high | `>= 9.4.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-g842-9rc4-69pw](https://github.com/python-pillow/Pillow/security/advisories/GHSA-g842-9rc4-69pw) | high | `< 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-gg2r-wvfm-q9rx](https://github.com/python-pillow/Pillow/security/advisories/GHSA-gg2r-wvfm-q9rx) | high | `>= 4.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-j4m9-6w36-pw47](https://github.com/python-pillow/Pillow/security/advisories/GHSA-j4m9-6w36-pw47) | high | `>= 10.0.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-jg86-v3jv-hrpm](https://github.com/python-pillow/Pillow/security/advisories/GHSA-jg86-v3jv-hrpm) | high | `>= 5.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-jjj6-mw9f-p565](https://github.com/python-pillow/Pillow/security/advisories/GHSA-jjj6-mw9f-p565) | high | `>= 5.1.0, < 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-mrfp-p49p-3hf2](https://github.com/python-pillow/Pillow/security/advisories/GHSA-mrfp-p49p-3hf2) | high | `>= 5.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-p4wg-p73j-c528](https://github.com/python-pillow/Pillow/security/advisories/GHSA-p4wg-p73j-c528) | high | `>= 5.1.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-p8hx-v2p6-rp84](https://github.com/python-pillow/Pillow/security/advisories/GHSA-p8hx-v2p6-rp84) | medium | `< 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-pchr-8j38-3x4p](https://github.com/python-pillow/Pillow/security/advisories/GHSA-pchr-8j38-3x4p) | high | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-pg7v-jwj7-p798](https://github.com/python-pillow/Pillow/security/advisories/GHSA-pg7v-jwj7-p798) | medium | `>= 12.0.0, < 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-phj9-mv4w-65pm](https://github.com/python-pillow/Pillow/security/advisories/GHSA-phj9-mv4w-65pm) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-q45j-58j2-45rg](https://github.com/python-pillow/Pillow/security/advisories/GHSA-q45j-58j2-45rg) | high | `>= 5.3.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-v9pv-5gc8-w2m6](https://github.com/python-pillow/Pillow/security/advisories/GHSA-v9pv-5gc8-w2m6) | critical | `>= 11.0.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-vjc4-5qp5-m44j](https://github.com/python-pillow/Pillow/security/advisories/GHSA-vjc4-5qp5-m44j) | high | `>= 8.2.0, < 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-vx6w-vv9f-6gvg](https://github.com/python-pillow/Pillow/security/advisories/GHSA-vx6w-vv9f-6gvg) | medium | `>= 2.3.0, <= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-w889-685w-c8fh](https://github.com/python-pillow/Pillow/security/advisories/GHSA-w889-685w-c8fh) | critical | `>= 2.6.0, < 13.0.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-wqgw-9xfh-qf2g](https://github.com/python-pillow/Pillow/security/advisories/GHSA-wqgw-9xfh-qf2g) | medium | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-xcvg-w56q-r89m](https://github.com/python-pillow/Pillow/security/advisories/GHSA-xcvg-w56q-r89m) | high | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-xgh8-jp6q-p5x8](https://github.com/python-pillow/Pillow/security/advisories/GHSA-xgh8-jp6q-p5x8) | medium | `<= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-xj96-63gp-2gmr](https://github.com/python-pillow/Pillow/security/advisories/GHSA-xj96-63gp-2gmr) | high | `< 12.3.0` | 12.3.0 | Обновлено → 13.0.0 |
| pillow | [GHSA-xvh5-g6gv-559v](https://github.com/python-pillow/Pillow/security/advisories/GHSA-xvh5-g6gv-559v) | high | `>= 5.4.0, <= 12.3.0` | 13.0.0 | Обновлено → 13.0.0 |
| pydantic-settings | [GHSA-4xgf-cpjx-pc3j](https://github.com/pydantic/pydantic-settings/security/advisories/GHSA-4xgf-cpjx-pc3j) | medium | `>= 2.12.0, < 2.14.2` | 2.14.2 | Обновлено → 2.16.4 |
| urllib3 | [GHSA-8988-9cw3-xx77](https://github.com/urllib3/urllib3/security/advisories/GHSA-8988-9cw3-xx77) | high | `>= 1.26.0, < 2.8.0` | 2.8.0 | Обновлено → 2.8.0 |
| urllib3 | [GHSA-gh4c-6fx4-qh6g](https://github.com/urllib3/urllib3/security/advisories/GHSA-gh4c-6fx4-qh6g) | medium | `>= 2.6.2, < 2.8.0` | 2.8.0 | Обновлено → 2.8.0 |
| urllib3 | [GHSA-vxq7-64xx-v4gw](https://github.com/urllib3/urllib3/security/advisories/GHSA-vxq7-64xx-v4gw) | high | `>= 1.10.3, < 2.8.0` | 2.8.0 | Обновлено → 2.8.0 |

## Python dev-only residuals

Full export оставляет Black24.10.0 (4 raw/3 GHSA) и pytest8.4.2 (2 raw/1 GHSA); это не runtime image packages. Они не игнорируются и не объявляются безопасными. Обновление dev-tool upper bounds/CI trust policy — вне runtime refresh, отдельный review: current black fix требует26.x при project<26; pytest fix9.0.3 при project<9. Внешние PR/недоверенные имена/локальные filesystem preconditions не проверялись.

| Package | Advisory | Affected | Fixed | Использование / решение |
|---|---|---|---|---|
| black 24.10.0 | [GHSA-3936-cmfr-pm3m](https://github.com/psf/black/security/advisories/GHSA-3936-cmfr-pm3m) | `>= 24.3.0, < 26.3.1` | 26.3.1 | Local formatter cache name/path conditions; dev only. Deferred, не ignored. |
| black 24.10.0 | [GHSA-cg8m-r9f2-5wm2](https://github.com/psf/black/security/advisories/GHSA-cg8m-r9f2-5wm2) | `< 26.10.1` | 26.10.1 | Black upstream GitHub Action-specific installation/version input; проект запускает black CLI, не этот action. Deferred tooling, не ignored. |
| black 24.10.0 | [GHSA-v53h-f6m7-xcgm](https://github.com/psf/black/security/advisories/GHSA-v53h-f6m7-xcgm) | Не указано в primary metadata | Не указано в primary metadata | Black upstream GitHub Action-specific installation/version input; проект запускает black CLI, не этот action. Deferred tooling, не ignored. |
| pytest 8.4.2 | [GHSA-6w46-j5rx-g56g](https://github.com/advisories/GHSA-6w46-j5rx-g56g) | `< 9.0.3` | 9.0.3 | pytest temporary-directory/local filesystem conditions. Dev test runner only; deferred, не ignored. |
| virtualenv 21.3.3 | [GHSA-394h-qwmc-48pf](https://github.com/pypa/virtualenv/security/advisories/GHSA-394h-qwmc-48pf) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-494p-63j8-28p3](https://github.com/pypa/virtualenv/security/advisories/GHSA-494p-63j8-28p3) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-4f8h-vr72-p32c](https://github.com/pypa/virtualenv/security/advisories/GHSA-4f8h-vr72-p32c) | `>= 21.14.8, < 21.14.10` | 21.14.10 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-558c-9hv2-4prj](https://github.com/pypa/virtualenv/security/advisories/GHSA-558c-9hv2-4prj) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-5vjq-rrrf-7h2q](https://github.com/pypa/virtualenv/security/advisories/GHSA-5vjq-rrrf-7h2q) | `<= 21.14.3` | 21.14.4 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-6w3r-xr62-4xcp](https://github.com/pypa/virtualenv/security/advisories/GHSA-6w3r-xr62-4xcp) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-8rjx-v5ww-45pp](https://github.com/pypa/virtualenv/security/advisories/GHSA-8rjx-v5ww-45pp) | `>= 20.26.6, <= 21.14.1` | 21.14.2 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-94p9-xgh2-xp45](https://github.com/pypa/virtualenv/security/advisories/GHSA-94p9-xgh2-xp45) | `<= 21.7.11` | 21.7.12 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-9h9j-4vrj-gf7g](https://github.com/pypa/virtualenv/security/advisories/GHSA-9h9j-4vrj-gf7g) | `<= 21.7.10` | 21.7.11 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-c947-3pg5-gm8q](https://github.com/pypa/virtualenv/security/advisories/GHSA-c947-3pg5-gm8q) | `<= 21.14.1` | 21.14.2 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-c978-59m8-c77v](https://github.com/pypa/virtualenv/security/advisories/GHSA-c978-59m8-c77v) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-cw65-gx24-rc82](https://github.com/pypa/virtualenv/security/advisories/GHSA-cw65-gx24-rc82) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-cx28-75q4-x26q](https://github.com/pypa/virtualenv/security/advisories/GHSA-cx28-75q4-x26q) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-fc2g-4w5p-6whm](https://github.com/pypa/virtualenv/security/advisories/GHSA-fc2g-4w5p-6whm) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-hhxq-47xx-j5xx](https://github.com/pypa/virtualenv/security/advisories/GHSA-hhxq-47xx-j5xx) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-p58f-9548-mpm2](https://github.com/pypa/virtualenv/security/advisories/GHSA-p58f-9548-mpm2) | `<= 21.7.12` | 21.7.13 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-qmx5-4p3x-wvqf](https://github.com/pypa/virtualenv/security/advisories/GHSA-qmx5-4p3x-wvqf) | `< 21.14.9` | 21.14.9 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-vxj4-q4g9-crj7](https://github.com/pypa/virtualenv/security/advisories/GHSA-vxj4-q4g9-crj7) | `<= 21.14.6` | 21.14.7 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |
| virtualenv 21.3.3 | [GHSA-x78j-v8h9-3j2q](https://github.com/pypa/virtualenv/security/advisories/GHSA-x78j-v8h9-3j2q) | `<= 21.7.11` | 21.7.12 | Dev/shared graph обновлён для filelock4; final audit записи не возвращает. |

## Node build/dev inventory (без правок)

npm audit --json: {"info": 0, "low": 0, "moderate": 10, "high": 7, "critical": 1, "total": 18}. npm audit --omit=dev: {"info": 0, "low": 0, "moderate": 0, "high": 0, "critical": 0, "total": 0}. Package-lock/workflows/ESLint/Node/Vite/icons не менялись. Static nginx dist не является Vite dev server. Node tooling остаётся TASK-0141/отдельным решением; числа относятся к nodes/records, а не incidents.

| Node | Locked version(s) | Severity | Affected range | Sources/fix inventory |
|---|---|---|---|---|
| @eslint/config-array | 0.23.5 | moderate | `0.23.0 - 0.23.5` | minimatch; fixAvailable=True |
| @typescript-eslint/eslint-plugin | 8.60.1 | moderate | `6.16.0 - 8.72.2` | @typescript-eslint/type-utils; @typescript-eslint/utils; fixAvailable=True |
| @typescript-eslint/parser | 8.60.1 | moderate | `6.16.0 - 8.72.2` | @typescript-eslint/typescript-estree; fixAvailable=True |
| @typescript-eslint/type-utils | 8.60.1 | moderate | `6.16.0 - 8.72.2` | @typescript-eslint/typescript-estree; @typescript-eslint/utils; fixAvailable=True |
| @typescript-eslint/typescript-estree | 8.60.1 | moderate | `6.16.0 - 8.72.2` | minimatch; fixAvailable=True |
| @typescript-eslint/utils | 8.60.1 | moderate | `6.16.0 - 8.72.2` | @typescript-eslint/typescript-estree; fixAvailable=True |
| baseline-browser-mapping | 2.10.33 | moderate | `>=2.0.0 <2.11.0` | [GHSA-w5vr-8v7q-w6rv](https://github.com/advisories/GHSA-w5vr-8v7q-w6rv); fixAvailable=True |
| brace-expansion | 5.0.6 | high | `3.0.0 - 5.0.11` | [GHSA-3jxr-9vmj-r5cp](https://github.com/juliangruber/brace-expansion/security/advisories/GHSA-3jxr-9vmj-r5cp); [GHSA-mh99-v99m-4gvg](https://github.com/juliangruber/brace-expansion/security/advisories/GHSA-mh99-v99m-4gvg); [GHSA-rgw5-rvv9-x895](https://github.com/juliangruber/brace-expansion/security/advisories/GHSA-rgw5-rvv9-x895); [GHSA-q2hr-2g5m-vwhr](https://github.com/juliangruber/brace-expansion/security/advisories/GHSA-q2hr-2g5m-vwhr); [GHSA-qhr7-859c-m2p7](https://github.com/juliangruber/brace-expansion/security/advisories/GHSA-qhr7-859c-m2p7); [GHSA-6j4f-fj2g-mc7p](https://github.com/juliangruber/brace-expansion/security/advisories/GHSA-6j4f-fj2g-mc7p); fixAvailable=True |
| browserslist | 4.28.2 | high | `<=4.28.6` | [GHSA-c83g-rgw3-j3cx](https://github.com/browserslist/browserslist/security/advisories/GHSA-c83g-rgw3-j3cx); [GHSA-73wf-gq98-2v4g](https://github.com/browserslist/browserslist/security/advisories/GHSA-73wf-gq98-2v4g); fixAvailable=True |
| cross-spawn | 7.0.6 | critical | `7.0.0 - 7.1.0` | [GHSA-ghv9-86vm-4v8m](https://github.com/moxystudio/node-cross-spawn/security/advisories/GHSA-ghv9-86vm-4v8m); [GHSA-m6qr-m48x-3xhh](https://github.com/moxystudio/node-cross-spawn/security/advisories/GHSA-m6qr-m48x-3xhh); [GHSA-w3gc-668g-rf8f](https://github.com/moxystudio/node-cross-spawn/security/advisories/GHSA-w3gc-668g-rf8f); fixAvailable=True |
| eslint | 10.4.1 | moderate | `10.0.0-alpha.0 - 10.14.0` | minimatch; fixAvailable=True |
| minimatch | 10.2.5 | moderate | `7.0.0 - 11.0.7` | [GHSA-g3hv-75wg-m249](https://github.com/isaacs/minimatch/security/advisories/GHSA-g3hv-75wg-m249); [GHSA-c859-jr93-m5j4](https://github.com/isaacs/minimatch/security/advisories/GHSA-c859-jr93-m5j4); fixAvailable=True |
| nanoid | 3.3.12 | high | `<=3.3.17` | [GHSA-28wg-ghj8-5hjv](https://github.com/advisories/GHSA-28wg-ghj8-5hjv); [GHSA-2v37-7h3g-55p8](https://github.com/advisories/GHSA-2v37-7h3g-55p8); fixAvailable=True |
| postcss | 8.5.15 | high | `<=8.5.22` | [GHSA-fxqj-rqcc-2cmp](https://github.com/postcss/postcss/security/advisories/GHSA-fxqj-rqcc-2cmp); [GHSA-r28c-9q8g-f849](https://github.com/postcss/postcss/security/advisories/GHSA-r28c-9q8g-f849); fixAvailable=True |
| source-map-js | 1.2.1 | high | `1.0.0 - 1.2.1` | [GHSA-68fv-2mgg-jv7q](https://github.com/advisories/GHSA-68fv-2mgg-jv7q); fixAvailable=True |
| typescript-eslint | 8.60.1 | moderate | `<=8.72.2` | @typescript-eslint/eslint-plugin; @typescript-eslint/parser; @typescript-eslint/typescript-estree; @typescript-eslint/utils; fixAvailable=True |
| vite | 8.0.16 | high | `8.0.0 - 8.1.5` | [GHSA-698v-4r3x-3vcv](https://github.com/vitejs/launch-editor/security/advisories/GHSA-698v-4r3x-3vcv); [GHSA-r825-w8mm-5pxw](https://github.com/vitejs/launch-editor/security/advisories/GHSA-r825-w8mm-5pxw); [GHSA-587h-7wmj-h5pm](https://github.com/vitejs/launch-editor/security/advisories/GHSA-587h-7wmj-h5pm); [GHSA-9jrq-w75r-8gcw](https://github.com/vitejs/vite/security/advisories/GHSA-9jrq-w75r-8gcw); [GHSA-rq7h-c2jc-7f22](https://github.com/vitejs/vite/security/advisories/GHSA-rq7h-c2jc-7f22); fixAvailable=True |
| zod | 4.4.3 | high | `<4.6.6` | [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5); fixAvailable=True |

Node applicability: Vite dev-server/file serving conditions не относятся к работающему static dist; cross-spawn advisory требует Windows batch/process conditions (CI сейчас Linux), но cross-platform tooling не объявляется безопасным. PostCSS/source-map/nanoid/zod и browser/lint transitives обрабатываются в build/dev; hostile source/dependency inputs отдельно не проверялись. Нулевой npm omit-dev не отменяет Python/runtime findings и не доказывает отсутствие bundled JS flaws.

## Воспроизводимость / ограничения

Формировать requirements только uv export --frozen --no-emit-project --no-hashes; runtime дополнительно --no-dev. Не использовать installed env как единственный inventory. pip-audit --no-deps --disable-pip не resolve/install из требований; marker branches интерпретируются выбранным Python. Primary range metadata и raw audit snapshots проверены2026-12-10; advisory feed со временем изменяется. Installed-graph compatibility — отдельно checker и tests. Нагрузочные/exploit/resource exhaustion/production/external probes не выполнялись.
