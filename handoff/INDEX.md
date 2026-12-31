# INDEX — доска задач

> АВТО-генерируется `python scripts/handoff.py board`. Не править руками.

Всего задач: 157

| ID | Статус | Майлстоун | ADR | Область | Тема | Ветка |
|----|--------|-----------|-----|---------|------|-------|
| TASK-0056 | open | v0.14.1 | — | code | v0.14 cleanup — подключить no_expiry_tlds + sweep getattr-на-ORM | — |
| TASK-0065 | open | v0.15.1 | 042 | code | Бекапы — офсайт-копия + шифрование (durability) + мелочи аудита v0.15 | — |
| TASK-0111 | open | notification-clarity | — | code | История домена: было → стало | — |
| TASK-0112 | open | notification-clarity | — | code | Подтверждение тревожных изменений | — |
| TASK-0115 | open | notification-clarity | — | code | Профили уведомлений и массовое применение | — |
| TASK-0116 | open | notification-clarity | — | code | Плановые работы и автоматическое восстановление уведомлений | — |
| TASK-0117 | open | notification-clarity | — | code | Личный ежедневный и еженедельный дайджест | — |
| TASK-0118 | open | notification-clarity | — | code | Объединение связанных событий портфеля | — |
| TASK-0119 | open | notification-clarity | — | code | Инциденты: принял, напомнить позже, ожидаемое изменение | — |
| TASK-0120 | open | new-monitoring | — | code | Мониторинг HTTP/HTTPS ответа сайта | — |
| TASK-0121 | open | new-monitoring | — | code | Регулярный контроль DNSSEC и CAA | — |
| TASK-0122 | open | new-monitoring | — | code | Уведомления о новых сертификатах в CT | — |
| TASK-0123 | open | portfolio-tools | — | code | Личный ICS календарь доменов и сертификатов | — |
| TASK-0124 | open | portfolio-tools | — | code | Предпросмотр и отмена массового импорта | — |
| TASK-0125 | open | collaboration | — | code | Командные портфели и ответственные | — |
| TASK-0126 | open | collaboration | — | code | API и исходящие подписанные webhooks | — |
| TASK-0130 | open | audit | — | audit | Аудит уведомлений и инцидентов | — |
| TASK-0131 | open | audit | — | audit | Аудит новых мониторингов и интеграций | — |
| TASK-0143 | open | webapp-audit-followup | — | code | Remove temporary aiohttp override after upstream compatibility | — |
| TASK-0147 | open | webapp-audit-followup | — | infra | Remove pytest <9.2 AnyIO compatibility cap | — |
| TASK-0158 | open | release-reliability | — | infra | Восстановление загрузок Buildx и Compose в Release contract | — |
| TASK-0159 | claimed | release-reliability | — | infra | Подготовка и проверка артефактов Buildx, BuildKit и Compose для Release contract | task/0159-release-tool-artifacts |
| TASK-0160 | in_review | release-reliability | — | infra | Устранить нестабильность теста исчезновения IPC-сокета после подключения | task/0160-release-ipc-stderr |
| TASK-0001 | done | v0.8.1 | 034 | code | Багфикс wishlist ↔ tracked (авто-промоут) | task/0001-wishlist-tracked-fix |
| TASK-0002 | done | v0.9.0 | 035 | code | PSL — зависимость tldextract + src/utils/domains.py | task/0002-psl-utils-domains |
| TASK-0003 | done | v0.9.0 | 035 | code | Схема user_domains (registrable_domain, is_subdomain) + WHOIS-джойны | task/0003-subdomain-schema-whois-joins |
| TASK-0004 | done | v0.9.0 | 035 | code | Маршрутизация WHOIS на registrable-родителя (facade/scheduler) | task/0004-whois-parent-routing |
| TASK-0005 | done | v0.9.0 | 035 | code | UX поддоменов — /whois, /add, /list, локали | task/0005-subdomain-ux-locales |
| TASK-0006 | done | v0.9.0 | 035 | audit | Комплексный аудит v0.9.0 (поддомены/PSL) | — |
| TASK-0007 | done | v0.9.0 | — | audit | Аудит: v0.9.0 поддомены/PSL | — |
| TASK-0008 | done | v0.9.0 | 035 | code | Починить миграцию registrable_domain (не применяется на Postgres) | task/0008-fix-registrable-migration |
| TASK-0009 | done | v0.9.0 | 035 | infra | Smoke-test Alembic-миграций на эфемерном Postgres в CI | task/0009-migration-ci-smoke-test |
| TASK-0010 | done | v0.9.2 | 035 | code | Hardening tldextract — cache_dir, комментарий, no-network тест | task/0010-tldextract-hardening |
| TASK-0011 | done | v0.9.2 | 035 | docs | Доки — добавить tldextract/PSL в CLAUDE.md и architecture.md | task/0011-docs-tldextract-psl |
| TASK-0012 | done | v0.10.0 | 036 | docs | Дизайн ADR 036 — domain intelligence v0.10 (MX/SPF/DKIM/DMARC, subdomain enum) | — |
| TASK-0013 | done | v0.9.0 | — | code | Починить mypy type-narrowing в whois.py (красный CI с TASK-0005) | task/0013-mypy-narrowing-whois |
| TASK-0014 | done | v0.9.1 | — | docs | Релиз v0.9.1 — починенная миграция + CI/mypy фиксы | task/0014-release-v0-9-1 |
| TASK-0015 | done | v0.10.0 | 036 | code | Схема email_intel_cache + toggle'ы уведомлений (ADR 036) | task/0015-email-intel-schema |
| TASK-0016 | done | v0.10.0 | 036 | code | Сбор и парсеры MX/SPF/DKIM/DMARC + базовая диагностика (ADR 036) | task/0016-email-intel-parsers |
| TASK-0017 | done | v0.10.0 | 036 | code | ARQ-задачи и scheduler email-intel + уведомления (ADR 036) | task/0017-email-intel-tasks-scheduler |
| TASK-0018 | done | v0.10.0 | 036 | code | UX email-intel — блок в /whois, toggle'ы, локали (ADR 036) | task/0018-email-intel-ux-locales |
| TASK-0019 | done | v0.9.3 | 019 | code | Идентификатор инстанса (label + домен + IP) в каждом сообщении админ-канала | task/0019-admin-alert-instance-tag |
| TASK-0020 | done | v0.10.1 | — | code | Срочный фикс — кнопка «Мои домены» в /start не работает | task/0020-fix-start-my-domains-button |
| TASK-0021 | done | v0.11.0 | 037 | docs | Дизайн ADR 037 — subdomain enumeration через CT-логи (v0.11) | — |
| TASK-0022 | done | v0.11.0 | 037 | code | Схема subdomain_enum_cache + миграция (ADR 037) | task/0022-subdomain-enum-schema |
| TASK-0023 | done | v0.11.0 | 037 | code | crt.sh-клиент + парсер/нормализация + ARQ-задача (ADR 037) | task/0023-subdomain-enum-client |
| TASK-0024 | done | v0.11.0 | 037 | code | UX — команда /subdomains + opt-in отслеживание + локали (ADR 037) | task/0024-subdomain-enum-ux |
| TASK-0025 | done | v0.11.0 | 037 | code | Fast-follow по TASK-0023 — тесты scheduler, update_fail upsert, мелочи (ADR 037) | task/0025-subdomain-enum-followup |
| TASK-0026 | done | v0.12.0 | 038 | docs | Дизайн ADR 038 — мониторинг новых поддоменов + алерты (v0.12) | — |
| TASK-0027 | done | v0.12.0 | 038 | code | Схема — toggles track_subdomains/notify_subdomain_* + per-user интервал + миграция (ADR 038) | task/0027-subdomain-monitor-schema |
| TASK-0028 | done | v0.12.0 | 038 | code | Diff + scheduler мониторинга поддоменов + интеграция в check_subdomains (ADR 038) | task/0028-subdomain-monitor-diff-scheduler |
| TASK-0029 | done | v0.12.0 | 038 | code | Уведомления о новых/исчезнувших поддоменах + UX toggles/интервал + локали (ADR 038) | task/0029-subdomain-monitor-notify-ux |
| TASK-0030 | done | v0.12.0 | 038 | audit | Комплексный аудит v0.12 (мониторинг поддоменов, ADR 037+038) | — |
| TASK-0031 | done | v0.11.1 | 039 | code | Схема — отдельная таблица wishlist + миграция переноса (ADR 039) | — |
| TASK-0032 | done | v0.11.1 | 039 | code | Развязка wishlist↔tracking по коду + кнопка «убрать из wishlist» (ADR 039) | — |
| TASK-0033 | done | v0.12.0 | 038 | code | Реальные тесты fan-out notify_subdomain_changes (ADR 038) | task/0033-notify-subdomain-fanout-tests |
| TASK-0034 | done | v0.12.0 | 038 | code | Тесты success+diff→enqueue и baseline в check_subdomains (ADR 038) | task/0034-check-subdomains-success-enqueue-tests |
| TASK-0035 | done | v0.12.0 | 038 | code | Fan-out поддоменов — устранить N+1 и ordering-зависимый дедуп toggle'ов (ADR 038) | task/0035-subdomain-fanout-nplus1-toggle-dedup |
| TASK-0036 | done | v0.12.0 | 038 | docs | Релиз v0.12.0 — мониторинг поддоменов (ADR 037+038) | task/0036-release-v0-12-0 |
| TASK-0037 | done | v0.12.0 | 038 | code | Hardening поддоменов — html.escape в нотификациях + кап интервала FSM (ADR 038) | task/0037-subdomain-notify-hardening |
| TASK-0038 | done | v0.13.0 | 040 | code | Deep email — парсеры и коллекторы (SPF include / MTA-STS / TLS-RPT / DANE / BIMI) | task/0038-deep-email-parsers-collectors |
| TASK-0039 | done | v0.13.0 | 040 | code | Deep email — on-demand ARQ-задача + кэш с коротким TTL | task/0039-deep-email-arq-cache |
| TASK-0040 | done | v0.13.0 | 040 | code | Карточка /whois — MX + краткий e-mail-статус инлайн + фикс свежести | task/0040-whois-card-inline-mx-freshness |
| TASK-0041 | done | v0.13.0 | 040 | code | Карточка /whois — кнопка «Глубокий e-mail» (on-demand) | task/0041-deep-email-button |
| TASK-0042 | done | v0.13.0 | 040 | code | Карточка /whois — кнопка «Поддомены» (переиспользовать enumeration /subdomains) | task/0041-deep-email-button |
| TASK-0043 | done | v0.13.0 | 040 | audit | Комплексный аудит v0.13 (deep email + on-demand views, ADR 040) | — |
| TASK-0044 | done | v0.13.0 | 040 | docs | Релиз v0.13.0 — deep email + on-demand views (ADR 040) | task/0044-release-v0-13-0 |
| TASK-0045 | done | v0.13.0 | 040 | code | Anti-drift — убрать getattr на ORM в subdomains-button freshness | task/0045-subdomains-button-getattr-antidrift |
| TASK-0046 | done | v0.13.0 | 040 | code | Тесты deep-email — format_email_deep + кнопка «Глубокий e-mail» | task/0046-deep-email-button-tests |
| TASK-0047 | done | v0.13.0 | 040 | code | MTA-STS hardening — anti-SSRF (отсечение приватных IP) + корректный TXT-матч | task/0047-mta-sts-ssrf-hardening |
| TASK-0048 | done | v0.13.1 | 040 | code | v0.13 cleanup — callback-guard, on-demand-helper, SPF/DMARC ниты | task/0048-v013-cleanup-followups |
| TASK-0049 | done | v0.14.0 | — | code | html.escape во всех change-нотификациях (defense-in-depth) | task/0049-htmlescape-all-notifications |
| TASK-0050 | done | v0.14.0 | 041 | code | FSM MemoryStorage → RedisStorage (ADR 041) | task/0050-fsm-redisstorage |
| TASK-0051 | done | v0.14.0 | — | code | DENIC — значок «expiry скрыт реестром» в /list и подсказка | task/0051-denic-expiry-hidden-marker |
| TASK-0052 | done | v0.14.0 | — | code | Интеграционные тесты ARQ-тасок на реальных Postgres+Redis (pytest-docker) | task/0052-arq-integration-tests |
| TASK-0053 | done | v0.14.0 | — | docs | Доки — MIGRATIONS.md + нормы дедупликации алертов (ADR 019) | task/0053-docs-migrations-alerts |
| TASK-0054 | done | v0.14.0 | 041 | audit | Аудит v0.14 (стабилизация — FSM/Redis, html.escape, интеграц. тесты) | — |
| TASK-0055 | done | v0.14.0 | 041 | docs | Релиз v0.14.0 — стабилизация (FSM/Redis, html.escape, тех-долг) | — |
| TASK-0057 | done | v0.15.0 | 042 | code | Аудит-лог — таблица audit_log + репозиторий + helper audit() | task/0057-audit-log-schema |
| TASK-0058 | done | v0.15.0 | 042 | code | Ежечасный бекап Postgres (pg_dump, ротация 36, verify) | task/0058-postgres-hourly-backup |
| TASK-0059 | done | v0.15.0 | 042 | code | Ежечасный ops-отчёт в админ-канал (статистика + статус бекапа) | task/0059-hourly-ops-report |
| TASK-0060 | done | v0.15.0 | 042 | code | Дневной графический отчёт 21:00 МСК (matplotlib) + сохранить 06:00 | task/0060-daily-graph-report |
| TASK-0061 | done | v0.15.0 | 042 | code | Вписать audit() в инцидент-точки + retention 90 дней | task/0061-wire-audit-retention |
| TASK-0062 | done | v0.15.0 | 042 | audit | Аудит v0.15 (админ/ops-слой: бекапы, отчёты, аудит-лог) | — |
| TASK-0063 | done | v0.15.0 | 042 | docs | Релиз v0.15.0 — админ/ops-слой (бекапы, отчёты, аудит-лог) | — |
| TASK-0064 | done | v0.16.0 | 043 | docs | ADR 043 — WebApp-слой бота (дизайн-спайк, следующий этап) | — |
| TASK-0066 | done | v0.16.0 | 043 | code | WebApp backend — initData auth + read JSON API (/api/webapp) | — |
| TASK-0067 | done | v0.16.0 | 043 | code | WebApp frontend — foundation (Vite+React, токены PIN Voice, Telegram SDK, сборка+nginx) | — |
| TASK-0068 | done | v0.16.0 | 043 | code | WebApp экраны — список доменов + карточка домена | — |
| TASK-0069 | done | v0.16.0 | 043 | code | WebApp экраны — дашборд + календарь + алерты + «Ещё» | — |
| TASK-0070 | done | v0.16.0 | 043 | code | WebApp — write-действия (тогглы/add/remove/массовые/настройки/импорт/wishlist) | — |
| TASK-0071 | done | v0.16.0 | 043 | audit | Аудит v0.16 (WebApp — security-heavy: initData/CORS/CSP/PII) | — |
| TASK-0072 | done | v0.16.0 | 043 | docs | Релиз v0.16.0 — Telegram WebApp (mini-app) | — |
| TASK-0073 | done | v0.16.0 | 043 | code | Группы/теги доменов — схема + репозиторий + API/привязка (для WebApp) | task/0073-groups-tags-schema |
| TASK-0074 | done | v0.16.0 | 043 | code | WebApp — консолидация 0066–0070 в одну сборочную ветку (v0.16) | task/0074-webapp-consolidation |
| TASK-0075 | done | v0.15.1 | 040 | code | 🔴 Фикс — on-demand кнопки не досылают результат (поддомены, глубокий e-mail) | task/0075-fix-ondemand-button-delivery |
| TASK-0076 | done | v0.15.1 | 040 | code | 🔴 Фикс — инлайн MX в первом /whois не появляется (карточка не доставляет фоновые данные) | task/0076-fix-whois-card-mx-freshness |
| TASK-0077 | done | v0.15.1 | 040 | code | 🔴 Диагностика+фикс — глубокий e-mail всегда пустой | task/0077-fix-deep-email-empty |
| TASK-0078 | done | v0.15.1 | 040 | docs | Хотфикс-релиз v0.15.1 (доставка on-demand/карточка + глубокий e-mail) | task/0078-hotfix-release-v0.15.1 |
| TASK-0079 | done | v0.15.2 | 040 | code | 🔴 Email-слой — DNS-сбой молча трактуется как «нет записей» (MX/deep пусты) | task/0079-email-dns-failure-vs-norecords |
| TASK-0080 | done | v0.15.2 | 040 | docs | Хотфикс-релиз v0.15.2 (DNS-сбой ≠ «нет записей» в email-слое) | — |
| TASK-0081 | done | v0.16.0 | 043 | code | 🔴 WebApp — эндпойнты-заглушки врут об успехе (bulk/alerts-read/import) | task/0081-webapp-stub-endpoints |
| TASK-0082 | done | v0.16.0 | 043 | code | 🔴 WebApp — убрать фейковые demo-данные на фронте (error/empty-state) | task/0082-webapp-remove-demo-fallback |
| TASK-0083 | done | v0.16.0 | 043 | code | 🟠 WebApp security — initData TTL, dev-initData-в-URL, CORS-preflight, raw SQL, CSP | task/0083-webapp-security-hardening |
| TASK-0084 | done | v0.16.1 | 043 | code | 🟢 WebApp — ниты (длины полей группы, CORS Allow-Headers, доки replay-риска) | task/0084-webapp-security-nits |
| TASK-0085 | done | v0.16.1 | 043 | code | 🟢 WebApp — кнопка запуска в /start + команды /webapp + vite base '/app/' | main (прямой hotfix архитектора, по решению владельца) |
| TASK-0086 | done | v0.16.1 | 040 | code | 🟡 On-demand задачи при фейле сообщают пользователю об ошибке (не молчат) | main (прямой фикс архитектора, по решению владельца) |
| TASK-0088 | done | v0.16.1 | 040 | infra | 🔴 Прод-диагностика — email-intel/deep/поддомены не работают (worker: образ или egress) | — (диагностика на прод-машине; в git идёт только отчёт) |
| TASK-0089 | done | v0.16.1 | 040 | code | 🔴 Email-слой — несуществующий TXT.to_unicode() ронял intel/deep для доменов с TXT | main (прямой hotfix архитектора, по решению владельца) |
| TASK-0090 | done | v0.17.0 | 044 | code | 🟢 DNS-отчёт — on-demand расширенный анализ всех DNS-записей файлом | main (прямой фикс архитектора, по решению владельца) |
| TASK-0091 | done | v0.16.1 | 028 | infra | 🔴 Прод-диагностика — зарегистрированный домен 2 суток показывается «свободен» (discozavr.ru) | task/0091-prod-diagnose-stale-free |
| TASK-0092 | done | v0.16.1 | 045 | code | 🔴 «Свободен» только после RDAP-верификации + «сбой ≠ свободен» (ADR 045) | main (прямой фикс архитектора, по решению владельца) |
| TASK-0093 | done | v0.16.1 | 028 | infra | 🟡 RU-relay/VDS — выяснить, почему «No entries» для зарегистрированного домена (и кэш relay) | — (диагностика на VDS; в git идёт только отчёт) |
| TASK-0094 | done | v0.17.0 | 046 | code | 🔴 «Свободен» никогда не из кэша бота — фасад always-live (ADR 046) | main (прямой фикс архитектора, по решению владельца) |
| TASK-0095 | done | v0.17.0 | 046 | infra | 🔴 whoisd/relay — не кешировать негативные ответы: TTL 0 + дедуп 60с, включая RDAP-404 (ADR 046) | task/0095-whoisd-relay-ne-keshirovat-negativnye-otvety-ttl-0-dedup-60s-vklyuchaya-rdap-404-adr-046 |
| TASK-0096 | done | v0.17.0 | 046 | infra | 🟡 whois-proxy — upstream хостовых патчей 0095 (TTL_NEG=60, RDAP-404, BIND_ADDR_WHOIS) | — (инфра: whois-proxy 34ec1b8/5d19325 + хосты; в whois-watcher только отчёт) |
| TASK-0099 | done | operations | — | code | Ложные повторные уведомления об изменении DKIM-селекторов | task/0099-dkim-false-change |
| TASK-0100 | done | operations | — | code | WebApp: восстановить запуск и безопасное обновление статики | task/0100-webapp-launch |
| TASK-0101 | done | operations | — | code | DNS: фильтр смены IP при прежних NS и достоверные уведомления | task/0101-dns-stable-ns |
| TASK-0102 | done | operations | — | code | DNS: временный сбой не означает удаление записи | task/0102-dns-transient-failures |
| TASK-0103 | done | operations | — | code | WebApp: контроль загрузки и компактные иконки | task/0103-webapp-reliability |
| TASK-0104 | done | service-core | — | code | План развития и рабочее добавление домена в WebApp | task/0104-webapp-add-domain |
| TASK-0105 | done | service-core | — | code | WebApp: реальные настройки и профиль | task/0105-webapp-settings |
| TASK-0106 | done | service-core | — | code | WebApp: управление группами и привязкой доменов | task/0106-webapp-groups |
| TASK-0107 | done | service-core | — | code | WebApp: рабочий независимый Wishlist | task/0107-webapp-wishlist |
| TASK-0108 | done | service-core | — | code | WebApp: реальный импорт и экспорт портфеля | task/0108-webapp-import-export |
| TASK-0109 | done | service-core | — | code | WebApp: пагинация и устойчивый поиск большого портфеля | task/0109-webapp-portfolio |
| TASK-0110 | done | service-core | — | code | WebApp: реальные счётчики и статистика | task/0110-webapp-statistics |
| TASK-0113 | done | service-core | — | code | Свежесть данных отдельно для WHOIS/DNS/SSL/email | task/0113-per-subsystem-freshness |
| TASK-0114 | done | service-core | — | code | Единый выпуск backend, миграций и WebApp | task/0114-unified-release |
| TASK-0127 | done | service-core | 050 | code | Автоматическая проверка восстановления бекапов | task/0127-backup-restore-drill |
| TASK-0128 | done | service-core | — | code | Автотесты пользовательских сценариев WebApp | task/0128-webapp-e2e |
| TASK-0129 | done | audit | — | audit | Аудит завершённого WebApp и выпуска | task/0129-audit-service-core |
| TASK-0132 | done | operations | — | infra | CI: пул личных VDS runners и безопасное переключение | task/0132-vds-ci-runners |
| TASK-0133 | done | workflow | — | infra | Handoff — безопасные статусы и проверка GitHub | task/0133-handoff-verified-transitions |
| TASK-0134 | done | webapp-core-audit | — | audit | Аудит: WebApp 0104–0110 | task/0134-audit-webapp-0104-0110 |
| TASK-0135 | done | webapp-audit-followup | — | code | Runtime dependencies: security refresh и transport review | task/0135-runtime-dependencies-transport-caps |
| TASK-0136 | done | webapp-audit-followup | — | code | WebApp bulk: фактический count и строгий payload | task/0136-webapp-bulk-actual-count |
| TASK-0137 | done | webapp-audit-followup | — | code | WebApp: единая валидация диапазона domain ID | task/0137-webapp-domain-id-range |
| TASK-0138 | done | webapp-audit-followup | 047 | code | WebApp: согласовать DB и queue commit boundary | task/0138-webapp-queue-commit-boundary |
| TASK-0139 | done | webapp-audit-followup | — | code | WebApp: runtime contract портфеля | task/0139-webapp-portfolio-runtime-contract |
| TASK-0140 | done | webapp-audit-followup | — | code | WebApp import: пакетные SQL операции | task/0140-webapp-import-batch-sql |
| TASK-0141 | done | webapp-audit-followup | — | infra | WebApp: восстановить ESLint gate | task/0141-webapp-eslint-gate |
| TASK-0142 | done | webapp-audit-followup | — | code | WebApp API: серверные rate limits по ADR 043 | task/0142-webapp-api-rate-limits |
| TASK-0144 | done | webapp-audit-followup | — | infra | Python dev tooling: security refresh и compatibility | task/0144-python-dev-tooling-security-refresh |
| TASK-0145 | done | webapp-audit-followup | — | infra | Node dev tooling: security refresh и compatibility | task/0145-node-dev-tooling-security-refresh |
| TASK-0146 | done | webapp-audit-followup | — | audit | Audit WebApp remediation and tooling | task/0146-audit-webapp-remediation-tooling |
| TASK-0148 | done | webapp-audit-followup | — | code | Settings: использовать активные Limits приложения | task/0148-settings-active-limits |
| TASK-0149 | done | webapp-audit-followup | — | code | Telegram SDK: cleanup theme и BackButton subscriptions | task/0149-telegram-sdk-subscription-cleanup |
| TASK-0150 | done | service-core-remediation | 049 | code | Учитывать восстановление и браузерные тесты при допуске к выпуску | task/0150-release-required-checks |
| TASK-0151 | done | service-core-remediation | 049 | docs | Привести инструкции обновления и отката к принятому порядку выпуска | task/0151-release-operator-guide |
| TASK-0152 | done | service-core-remediation | — | code | Удалить неиспользуемую зависимость orjson из окружения приложения | task/0152-remove-unused-orjson |
| TASK-0153 | done | service-core-remediation | — | code | Ограничить запрос подписок отображаемыми поддоменами карточки | task/0153-bound-detail-subdomain-lookup |
| TASK-0154 | done | service-core-remediation | — | infra | Разобрать периодические отказы репетиции выпуска в CI | task/0154-release-ci-intermittent-failures |
| TASK-0155 | done | email-reliability | — | code | Свежие MX в ответах бота и суточном мониторинге | task/0155-email-mx-freshness |
| TASK-0156 | done | email-reliability | — | code | Доставка нового глубокого email-отчёта после commit | task/0156-deep-email-post-commit-delivery |
| TASK-0157 | done | release-reliability | — | infra | Стабилизировать получение BuildKit и диагностику отказов Release contract | task/0157-release-ci-download-readiness |
