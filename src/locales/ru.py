"""Русская локаль. Ключи — `dot.case.path`.

Все пользовательские тексты бота — отсюда. Не хардкодить строки в хэндлерах.
Тон умеренный, эмодзи только как индикаторы статусов (ADR 021).
"""

from __future__ import annotations

from typing import Literal

# Severity статуса домена — определяет цвет/эмодзи в карточке и сортировку.
StatusSeverity = Literal["normal", "info", "warning", "critical"]


# Перевод WHOIS-статусов: код → (severity, человеческий текст, emoji_override).
# ``emoji_override=None`` → форматтер использует дефолтный эмодзи по severity.
#
# Перекрывает три семейства:
#   • EPP (RFC 5731) gTLD-статусы — самая частая категория
#   • TCINET (.ru / .рф) — английскими словами, но другой набор
#   • DENIC (.de), AFNIC (.fr) — нестандартные служебные ярлыки
WHOIS_STATUSES: dict[str, tuple[StatusSeverity, str, str | None]] = {
    # ---- EPP gTLD -----------------------------------------------------
    "ok": ("normal", "Активен", "🟢"),
    "active": ("normal", "Активен", "🟢"),
    "inactive": ("warning", "Не активен", "🟡"),
    "clientTransferProhibited": ("info", "Защищён от трансфера", "🔒"),
    "clientUpdateProhibited": ("info", "Защищён от изменений", "🔒"),
    "clientDeleteProhibited": ("info", "Защищён от удаления", "🔒"),
    "clientHold": ("critical", "Заблокирован регистратором", "🚨"),
    "clientRenewProhibited": ("info", "Защищён от автопродления", "🔒"),
    "serverTransferProhibited": ("info", "Защищён от трансфера (реестр)", "🔒"),
    "serverUpdateProhibited": ("info", "Защищён реестром от изменений", "🔒"),
    "serverDeleteProhibited": ("info", "Защищён реестром от удаления", "🔒"),
    "serverRenewProhibited": ("info", "Реестр запрещает продление", "🔒"),
    "serverHold": ("critical", "Заблокирован реестром", "🚨"),
    "pendingCreate": ("info", "Регистрация в процессе", "🕘"),
    "pendingDelete": ("critical", "Скоро будет удалён", "⏳"),
    "pendingTransfer": ("warning", "В процессе трансфера", "🔄"),
    "pendingUpdate": ("info", "В процессе изменения", "🕘"),
    "pendingRenew": ("info", "В процессе продления", "🕘"),
    "pendingRestore": ("warning", "В процессе восстановления", "🔄"),
    "redemptionPeriod": ("warning", "В периоде восстановления", "⚠️"),
    "addPeriod": ("info", "Период добавления", "📅"),
    "autoRenewPeriod": ("info", "Период автопродления", "📅"),
    "renewPeriod": ("info", "Период продления", "📅"),
    "transferPeriod": ("info", "Период трансфера", "📅"),
    # ---- TCINET (.ru / .рф / .su) ------------------------------------
    "REGISTERED": ("normal", "Зарегистрирован", None),
    "DELEGATED": ("normal", "Делегирован", None),
    "VERIFIED": ("normal", "Верифицирован", None),
    "NOT DELEGATED": ("warning", "Не делегирован", "⚠️"),
    "BLOCKED": ("critical", "Заблокирован", "🚨"),
    # ---- DENIC (.de) -------------------------------------------------
    "connect": ("normal", "Подключён", "🟢"),
    "failed": ("critical", "Ошибка делегирования", "🚨"),
    "free": ("info", "Свободен", None),
    # ---- AFNIC (.fr) -------------------------------------------------
    "ACTIVE": ("normal", "Активен", "🟢"),
    "REDEMPTION": ("warning", "В периоде восстановления", "⚠️"),
    "FROZEN": ("warning", "Заморожен", "⚠️"),
}


LOCALE: dict[str, str] = {
    "freshness.title": "Свежесть сохранённых данных",
    "freshness.missing": "время не записано",
    "freshness.card_file": "Полная карточка сохранена в HTML-файл: данные превышают лимит сообщения. Кнопки доступны ниже.",
    "freshness.row": "{subsystem} · {target}: {state}\n  Данные: {success}; попытка: {attempt}; следующая: {next} ({schedule})",
    "freshness.origin.cache": "Результат из сохранённого кэша",
    "freshness.origin.live": "Результат текущего запроса не сохранён; даты ниже относятся к кэшу",
    "freshness.origin.stale_cache": "Ошибка запроса; показан прежний кэш",
    "freshness.origin.unknown": "Источник результата неизвестен; ниже сохранённая свежесть",
    "freshness.state.never": "ещё не проверено",
    "freshness.state.available": "успешные данные",
    "freshness.state.stale": "последние успешные данные (устарели)",
    "freshness.state.failed": "обновление не удалось",
    "freshness.state.partial": "неполная проверка, данные сохранены",
    "freshness.state.negative": "HTTPS не обнаружен; дата данных относится к прежнему сертификату",
    "freshness.state.unknown": "состояние неизвестно",
    "freshness.schedule.scheduled": "плановая дата, без гарантии завершения",
    "freshness.schedule.due": "ожидает плановой проверки",
    "freshness.schedule.not_scheduled": "плановая дата не назначена",
    "freshness.schedule.disabled": "ваш мониторинг выключен; общий кэш может обновляться",
    "freshness.schedule.unknown": "расписание неизвестно",
    "freshness.error.timeout": "Истекло время ожидания",
    "freshness.error.rate_limited": "Источник ограничил запросы",
    "freshness.error.unavailable": "Источник недоступен",
    "freshness.error.invalid_response": "Некорректный ответ источника",
    "freshness.error.partial": "Неполная проверка",
    "freshness.error.disabled": "Проверка отключена",
    "freshness.error.invalid_domain": "Некорректный домен",
    "freshness.error.not_found": "Источник не вернул данные",
    "freshness.error.unknown_error": "Ошибка обновления",
    "freshness.requested": "{subsystem}: проверка запрошена; завершение не гарантировано",
    "errors.commit_unknown": "Результат сохранения неизвестен. Проверьте /list и /wishlist перед ручным повтором: данные могли сохраниться.",
    "errors.write_unavailable": "Не удалось подтвердить сохранение. Попробуйте позже вручную.",
    # ------------------------------------------------------------------
    # /start, /help, /cancel
    # ------------------------------------------------------------------
    "start.greeting": (
        "👋 Привет! Я слежу за вашими доменами и напоминаю об истечении регистрации.\n"
        "\n"
        "🔧 Что я умею:\n"
        "/whois &lt;домен&gt; — проверить WHOIS\n"
        "/add &lt;домен&gt; — добавить на слежение\n"
        "/list — список ваших доменов\n"
        "/csv — экспорт в CSV\n"
        "/download — массовый импорт\n"
        "/webapp — дашборд портфеля (WebApp)\n"
        "/settings — настройки\n"
        "/help — полная справка\n"
        "\n"
        "💡 Можно просто прислать мне домен — покажу WHOIS.\n"
        "\n"
        "🆓 Сервис полностью бесплатный."
    ),
    "help.body": (
        "📖 <b>Справка</b>\n"
        "\n"
        "<b>Проверка домена</b>\n"
        "/whois &lt;домен&gt; — показать WHOIS\n"
        "/check &lt;домен&gt; — принудительная проверка (раз в сутки)\n"
        "/subdomains &lt;домен&gt; — найти поддомены (через crt.sh)\n"
        "\n"
        "<b>Слежение</b>\n"
        "/add &lt;домен&gt; — добавить домен\n"
        "/rmv &lt;домен&gt; — удалить домен\n"
        "/list — список доменов с пагинацией и фильтрами\n"
        "/notify &lt;домен&gt; — включить уведомления\n"
        "/unnotify &lt;домен&gt; — выключить уведомления\n"
        "\n"
        "<b>Импорт / экспорт</b>\n"
        "/csv — выгрузить ваш список в CSV\n"
        "/download — массовый импорт из TXT/CSV\n"
        "\n"
        "<b>Прочее</b>\n"
        "/webapp — дашборд портфеля (WebApp в Telegram)\n"
        "/settings — часовой пояс, время напоминаний, язык\n"
        "/stats — статистика по портфелю\n"
        "/cancel — отменить текущее действие\n"
        "/delete_me — удалить все данные\n"
        "\n"
        "💡 Просто пришлите домен — покажу WHOIS без команды."
    ),
    "cancel.done": "Действие отменено.",
    "cancel.nothing": "Нечего отменять.",
    # ------------------------------------------------------------------
    # FSM-flow для команд без аргумента (ADR 033)
    # ------------------------------------------------------------------
    "commands.cmd_arg.prompt": "Введите домен для /{cmd}. /cancel — отмена.",
    "commands.cmd_arg.confirm": "Выполнить <b>/{cmd} {domain}</b>?",
    "commands.cmd_arg.yes": "✅ Да",
    "commands.cmd_arg.no": "❌ Нет",
    "commands.cmd_arg.invalid": (
        "<code>{input}</code> не похоже на домен. Попробуйте ещё раз или /cancel."
    ),
    "commands.cmd_arg.too_many": (
        "Найдено несколько доменов, возьму первый: <code>{domain}</code>. "
        "Для массового импорта — /download."
    ),
    "commands.cmd_arg.cancelled": "Отменено.",
    "commands.cmd_arg.executing": "Выполняю /{cmd} {domain}…",
    "commands.cmd_arg.stale": "Уже не актуально.",
    # ------------------------------------------------------------------
    # Inline-кнопки
    # ------------------------------------------------------------------
    "button.check_domain": "🌐 Проверить домен",
    "button.my_domains": "📋 Мои домены",
    "button.settings": "⚙️ Настройки",
    "button.webapp": "📱 Дашборд (WebApp)",
    "button.follow": "👁 Следить",
    "button.unfollow": "🗑 Снять со слежения",
    "button.refresh": "🔄 Обновить",
    "button.raw": "📄 Полный ответ",
    "button.subdomains": "🛰 Поддомены",
    "button.deep_email": "✉️ Глубокий e-mail",
    "deep_email.searching": "⏳ Ищу глубокий e-mail для {domain}…",
    "button.dns_report": "🧾 DNS-отчёт",
    "dns_report.searching": "⏳ Собираю полный DNS-отчёт для {domain} — пришлю файлом…",
    "deep_email.header": "Глубокий e-mail для {domain}",
    "deep_email.no_data": "Нет данных deep email.",
    "deep_email.section_spf": "SPF (рекурсивный)",
    "deep_email.spf_none": "нет записей",
    "deep_email.spf_stats": "lookups: {count}",
    "deep_email.exceeds_limit": "превышен лимит",
    "deep_email.section_mta_sts": "MTA-STS",
    "deep_email.mta_mode": "mode: {mode}",
    "deep_email.mta_max_age": "max-age: {seconds}s",
    "deep_email.mta_reachable": "policy reachable",
    "deep_email.section_tls_rpt": "TLS-RPT",
    "deep_email.tls_rpt_present": "запись присутствует",
    "deep_email.tls_rpt_rua": "rua: {rua}",
    "deep_email.tls_rpt_none": "нет записи",
    "deep_email.section_dane": "DANE / TLSA (по MX)",
    "deep_email.dane_none": "нет данных",
    "deep_email.section_bimi": "BIMI",
    "deep_email.bimi_present": "присутствует",
    "deep_email.bimi_none": "нет записи",
    "deep_email.fetched_at": "собрано: {date}",
    "button.notify_on": "🔔 Включить обратно",
    "button.cancel": "❌ Отмена",
    "button.back": "◀️ Назад",
    # Этап 11 — конфигуратор уведомлений
    "notify_config.button": "⚙️ Уведомления",
    "notify_config.title": "⚙️ <b>Настройки уведомлений</b> для {domain}",
    "notify_config.days_label_default": (
        "🔔 <b>Дни предупреждений:</b> {days}\n" "   <i>(используются глобальные настройки)</i>"
    ),
    "notify_config.days_label_custom": (
        "🔔 <b>Дни предупреждений:</b> {days}\n" "   <i>(per-domain override)</i>"
    ),
    "notify_config.types_label": "<b>Типы уведомлений:</b>",
    "notify_config.muted_yes": "🔇 <b>Полное отключение:</b> включено",
    "notify_config.muted_no": "🔇 <b>Полное отключение:</b> выключено",
    "notify_config.edit_days": "📅 Изменить дни предупреждений",
    "notify_config.mute_all": "🔇 Заглушить всё",
    "notify_config.unmute_all": "🔔 Снять заглушение",
    "notify_config.toggle.on": "✅",
    "notify_config.toggle.off": "❌",
    "notify_config.type.expiry": "Истечение срока",
    "notify_config.type.registrar_change": "Смена регистратора",
    "notify_config.type.ns_change": "Смена NS-серверов",
    "notify_config.type.status_change": "Смена статусов",
    "notify_config.type.registrant_change": "Смена владельца",
    "notify_config.type.problem": "Проблемы с проверкой",
    "notify_config.feedback_on": "✅ Включено: {type}",
    "notify_config.feedback_off": "❌ Отключено: {type}",
    "notify_config.feedback_muted": "🔇 Все уведомления заглушены",
    "notify_config.feedback_unmuted": "🔔 Заглушение снято",
    "notify_config.not_tracked": (
        "❌ Этот домен не отслеживается. Добавьте его через /add или кнопку «👁 Следить»."
    ),
    "notify_config.days_prompt": (
        "Введите дни через запятую (например: <code>60,30,14,7,3,1</code>).\n\n"
        "/default — использовать глобальные настройки\n"
        "/cancel — оставить как есть"
    ),
    "notify_config.days_invalid": (
        "❌ Неверный формат. Используйте числа через запятую (1–365, "
        "не более 10 значений). Например: <code>30,7,1</code>"
    ),
    "notify_config.days_saved_override": "✅ Сохранено: за {days}",
    "notify_config.days_saved_default": "✅ Возвращены глобальные настройки",
    "notify_config.days_unchanged": "Дни предупреждений оставлены без изменений.",
    # SSL (Этап 12, ADR 030)
    "notify_config.ssl_days_label_default": (
        "🔒 <b>SSL — дни предупреждений</b> (глобальные): за {days} дн. до истечения"
    ),
    "notify_config.ssl_days_label_custom": (
        "🔒 <b>SSL — дни предупреждений</b> (для домена): за {days} дн."
    ),
    "notify_config.edit_ssl_days": "🔒 Изменить дни SSL-предупреждений",
    "notify_config.ssl_days_prompt": (
        "Введите дни через запятую для SSL-сертификата (например: "
        "<code>14,7,3,1</code>).\n\n"
        "/default — использовать глобальные настройки\n"
        "/cancel — оставить как есть"
    ),
    "notify_config.ssl_days_saved_override": "✅ SSL-дни сохранены: за {days}",
    "notify_config.ssl_days_saved_default": "✅ SSL: возвращены глобальные настройки",
    "notify_config.type.track_ssl": "Мониторинг SSL",
    "notify_config.type.ssl_expiry": "Истечение SSL",
    "notify_config.type.ssl_change_issuer": "Смена SSL-сертификата",
    # DNS (Этап 14, ADR 032)
    "notify_config.type.track_dns": "Отслеживать DNS",
    "notify_config.type.dns_a_change": "Смена A-записей",
    "notify_config.type.dns_aaaa_change": "Смена AAAA-записей",
    "notify_config.type.mute_ip_same_ns": "Не сообщать о смене IP при прежних NS",
    "notify_config.type.dns_ns_change": "Смена NS (включая mismatch с WHOIS)",
    "notify_config.type.dns_unreachable": "DNS недоступен",
    # Email-intel (ADR 036)
    "notify_config.type.track_email": "Мониторинг email",
    "notify_config.type.email_change": "Смена email-записей (MX/SPF/DMARC/DKIM)",
    "notify_config.type.email_mx": "Смена MX-записей",
    # Subdomain monitoring (TASK-0029, ADR 038)
    "notify_config.type.track_subdomains": "Мониторинг поддоменов",
    "notify_config.type.subdomain_new": "Новые поддомены",
    "notify_config.type.subdomain_removed": "Исчезнувшие поддомены",
    "notify_config.edit_subdomain_interval": "🌐 Изменить интервал проверки поддоменов",
    "notify_config.subdomain_interval_prompt": (
        "Введите интервал проверки поддоменов (дни). "
        "Минимум — 1 день.\n\n"
        "/default — использовать глобальные настройки (7 дней)\n"
        "/cancel — оставить как есть"
    ),
    "notify_config.subdomain_interval_saved_override": "✅ Интервал поддоменов: каждые {days} дн.",
    "notify_config.subdomain_interval_saved_default": "✅ Поддомены: возвращены глобальные настройки",
    "notify_config.subdomain_interval_invalid": (
        "❌ Неверный формат. Введите целое число от 1 до 365 (например: <code>7</code>)."
    ),
    "notify_config.type.email_spf": "Смена SPF",
    "notify_config.type.email_dmarc": "Смена DMARC",
    "notify_config.type.email_dkim": "Смена DKIM",
    "button.privacy": "📜 Политика конфиденциальности",
    "button.github": "💻 GitHub",
    "button.list_prev": "◀️ Назад",
    "button.list_next": "Вперёд ▶️",
    "button.list_filter": "🔍 Фильтр",
    "button.list_csv": "📥 CSV",
    "button.filter_all": "Все",
    "button.filter_expiring": "Истекающие (<30 дней)",
    "button.filter_no_data": "Без данных",
    "button.filter_muted": "Без уведомлений",
    "button.settings_timezone": "🌍 Часовой пояс",
    "button.settings_time": "🕘 Время",
    "button.settings_days": "🔔 Дни напоминаний",
    "button.settings_language": "🌐 Язык",
    "button.tz_custom": "✏️ Ввести вручную",
    "button.days_standard": "Стандартно (30, 7, 1)",
    "button.days_often": "Часто (60, 30, 14, 7, 3, 1)",
    "button.days_last": "Только за день (1)",
    "button.days_custom": "✏️ Ввести свои",
    "button.lang_ru": "🇷🇺 Русский",
    "button.lang_en": "🇬🇧 English",
    "button.confirm_yes": "✅ Да",
    "button.confirm_no": "❌ Отмена",
    "button.delete": "🗑 Удалить",
    "button.notify_settings": "⚙️ Настроить уведомления",
    "button.wishlist_add": "🎯 Хочу когда освободится",
    "button.wishlist_remove": "❌ Убрать из wishlist",
    "button.download_add": "✅ Добавить {count}",
    "button.download_show_invalid": "📄 Показать невалидные",
    # ------------------------------------------------------------------
    # Ошибки
    # ------------------------------------------------------------------
    "errors.no_domain": "❌ Укажите домен. Пример: /whois example.com",
    "errors.no_domain_with_list": (
        "❌ Укажите домен. Пример: /unnotify example.com\nЧтобы посмотреть домены: /list"
    ),
    "errors.invalid_domain": "❌ Не похоже на домен. Пример: example.com",
    "errors.public_suffix_not_domain": "❌ Это публичный суффикс (co.uk, .ru и т.п.), а не домен.",
    "errors.not_in_list": "❌ Этот домен не отслеживается",
    "errors.limit_reached": (
        "❌ Достигнут лимит {limit} доменов. Удалите ненужные через /rmv или /list."
    ),
    "errors.rate_limit": "❌ Слишком много запросов. Попробуйте через {seconds} сек.",
    "errors.rate_limit_add": (
        "❌ Слишком много запросов. Попробуйте через {minutes} минут или используйте /download."
    ),
    "errors.force_refresh_cooldown": (
        "⏱ Этот домен можно обновить вручную раз в {hours} часа. "
        "Авто-проверка идёт по расписанию."
    ),
    "errors.whois_unavailable": "❌ Не удалось получить данные. Попробуйте позже.",
    "errors.whois_failed": "❌ Не удалось проверить {domain}: {reason}",
    "errors.whois_stale": "⚠️ Данные могут быть устаревшими (последнее обновление {days} дн. назад)",
    "errors.invalid_timezone": "❌ Не распознал часовой пояс. Пример: Europe/Moscow",
    "errors.invalid_notify_days": (
        "❌ Не понял формат. Введите дни через пробел или запятую, например: 30 7 1"
    ),
    "errors.blocked": "❌ Доступ к боту ограничен.",
    # ------------------------------------------------------------------
    # Заглушки (этапы 3-4)
    # ------------------------------------------------------------------
    "stubs.coming_soon": (
        "🛠 Команда {command} временно недоступна.\n"
        "WHOIS-логика появится в ближайших обновлениях бота."
    ),
    "stubs.coming_soon_download": (
        "🛠 Массовый импорт временно недоступен.\nПоявится после подключения WHOIS-логики."
    ),
    "stubs.coming_soon_text": (
        "💡 Похоже на домен, но WHOIS-логика ещё не подключена.\n"
        "Используйте /help, чтобы посмотреть доступные команды."
    ),
    # ------------------------------------------------------------------
    # /add
    # ------------------------------------------------------------------
    "commands.add.success": (
        "✅ {domain} добавлен на слежение\n"
        "\n"
        "📅 Истекает: {expires} ({days_left})\n"
        "🏢 Регистратор: {registrar}\n"
        "🔔 Уведомлю за {notify_days}"
    ),
    "commands.add.success_no_data": (
        "✅ {domain} добавлен на слежение\n"
        "\n"
        "Подписка сохранена. WHOIS-проверка ожидает выполнения в фоне."
    ),
    "commands.add.promoted_from_wishlist": "✅ {domain} перенесён из wishlist в обычное отслеживание",
    "commands.add.already_tracked": "ℹ️ {domain} уже у вас в списке",
    "commands.add.subdomain_added": "✅ {domain} добавлен на слежение (поддомен {parent})",
    # ------------------------------------------------------------------
    # /whois
    # ------------------------------------------------------------------
    "commands.whois.subdomain_banner": "🔎 {subdomain} — поддомен {parent}\n\nWHOIS показан для родителя.",
    # ------------------------------------------------------------------
    # /rmv
    # ------------------------------------------------------------------
    "commands.rmv.success": "🗑 {domain} удалён из вашего списка",
    "commands.rmv.not_found": "❌ Этот домен не отслеживается",
    # ------------------------------------------------------------------
    # /list
    # ------------------------------------------------------------------
    "commands.list.header": "📋 Ваши домены ({total})\n\nСтраница {page}/{total_pages}",
    "commands.list.empty": "У вас пока нет доменов. Используйте /add чтобы добавить.",
    # ------------------------------------------------------------------
    # /notify, /unnotify (ADR 015)
    # ------------------------------------------------------------------
    "commands.notify.success": (
        "🔔 Уведомления для {domain} включены\nНапомню за {notify_days} до истечения."
    ),
    "commands.unnotify.success": (
        "🔕 Уведомления для {domain} выключены\nДомен остаётся в списке, напоминаний не будет."
    ),
    # ------------------------------------------------------------------
    # /delete_me, /delete_me_confirm (ADR 017)
    # ------------------------------------------------------------------
    "commands.delete_me.warning": (
        "⚠️ Удаление всех данных\n"
        "\n"
        "Это удалит:\n"
        "• Ваш профиль и настройки\n"
        "• {domains_count} отслеживаемых доменов\n"
        "• Историю уведомлений\n"
        "\n"
        "Действие необратимо. Чтобы подтвердить, отправьте:\n"
        "/delete_me_confirm"
    ),
    "commands.delete_me.need_init": "Сначала используйте /delete_me",
    "commands.delete_me.success": (
        "✅ Все ваши данные удалены.\n"
        "Если захотите вернуться — просто напишите /start.\n"
        "Спасибо, что пользовались ботом!"
    ),
    # ------------------------------------------------------------------
    # /whois — карточка домена
    # ------------------------------------------------------------------
    "commands.whois.section_expiry": "📅 Срок действия",
    "commands.whois.line_registered": "Зарегистрирован: {date}",
    "commands.whois.line_expires": "Истекает: {date} ({days_until})",
    "commands.whois.line_expires_hidden": "дата истечения скрыта реестром (DENIC и др.)",
    "commands.whois.line_updated": "Обновлён: {date}",
    "commands.whois.line_registrar": "🏢 Регистратор: {registrar}",
    "commands.whois.line_owner": "👤 Владелец: {owner}",
    "commands.whois.owner_org": "{org} ({country})",
    "commands.whois.owner_org_no_country": "{org}",
    "commands.whois.owner_name": "{name} ({country})",
    "commands.whois.owner_name_no_country": "{name}",
    "commands.whois.owner_redacted_private": "Скрыт (физ.лицо)",
    "commands.whois.owner_redacted_privacy": "Скрыт (приватность)",
    "commands.whois.section_status": "🔧 Статусы:",
    "commands.whois.section_ns": "🌍 NS-серверы:",
    # SSL (Этап 12, ADR 030)
    "commands.whois.ssl_section": "🔒 SSL-сертификат:",
    "commands.whois.ssl_line_expires": "{emoji} Действителен до: {date} ({days_until})",
    "commands.whois.ssl_line_issuer": "Издатель: {issuer}",
    "commands.whois.ssl_unreachable": "🔒 SSL-сертификат: ⚠️ HTTPS не отвечает",
    # DNS (Этап 14, ADR 032)
    "commands.whois.dns_section": "🌐 <b>DNS</b>",
    "commands.whois.dns_line_a": "A: {records}",
    "commands.whois.dns_line_aaaa": "AAAA: {records}",
    "commands.whois.dns_line_ns_ok": "NS: {records} ✓",
    "commands.whois.dns_line_ns_mismatch": "NS: {records} 🚨",
    "commands.whois.dns_line_ns_registry": "Registry: {records}",
    "commands.whois.dns_unreachable": "🌐 <b>DNS</b>: ⚠️ не отвечает",
    "commands.whois.dns_mx_only": "🌐 <b>DNS</b>: только MX (email-only домен)",
    "commands.whois.dns_no_dns": "🌐 <b>DNS</b>: записей нет",
    # Доставка фоновых обновлений карточки /whois (TASK-0076)
    "tasks.deliver.dns_update": "🌐 <b>DNS · {domain}</b> (обновление):",
    "tasks.deliver.ssl_update": "🔒 <b>SSL · {domain}</b> (обновление):",
    "tasks.deliver.email_update": "📧 <b>Email · {domain}</b> (обновление):",
    # Доставка ошибки on-demand проверки (TASK-0086) — не молчим при фейле
    "tasks.deliver.failed.subdomains": (
        "⚠️ Не удалось получить поддомены для <b>{domain}</b> — "
        "источник данных (crt.sh) недоступен. Попробуйте позже."
    ),
    "tasks.deliver.failed.email_deep": (
        "⚠️ Не удалось выполнить глубокий e-mail-разбор для <b>{domain}</b> — "
        "DNS-запросы не прошли. Попробуйте позже."
    ),
    "tasks.deliver.failed.email": (
        "⚠️ Не удалось обновить email-записи для <b>{domain}</b>. Попробуйте позже."
    ),
    "tasks.deliver.failed.dns": (
        "⚠️ Не удалось обновить DNS для <b>{domain}</b>. Попробуйте позже."
    ),
    "tasks.deliver.failed.ssl": (
        "⚠️ Не удалось проверить SSL-сертификат <b>{domain}</b>. Попробуйте позже."
    ),
    # Email-intel (TASK-0018, ADR 036)
    "commands.whois.email_section": "📧 <b>Email</b>",
    "commands.whois.email_unreachable": "📧 <b>Email</b>: ⚠️ не отвечает",
    "commands.whois.email_line_mx": "MX: {records}",
    "commands.whois.email_no_mx": "MX: не настроен",
    "commands.whois.email_line_spf": "SPF: {mode}",
    "commands.whois.email_no_spf": "SPF: не настроен",
    "commands.whois.email_spf_mode.fail": "строгий",
    "commands.whois.email_spf_mode.softfail": "мягкий",
    "commands.whois.email_spf_mode.neutral": "нейтральный (?all)",
    "commands.whois.email_spf_mode.pass": "разрешить всё (+all) ⚠️",
    "commands.whois.email_spf_mode.none": "нет записи",
    "commands.whois.email_line_dmarc": "DMARC: {policy}",
    "commands.whois.email_no_dmarc": "DMARC: не настроен",
    "commands.whois.email_dmarc_none_compact": "нет",
    "commands.whois.email_dmarc_policy.none": "нет",
    "commands.whois.email_dmarc_policy.quarantine": "карантин",
    "commands.whois.email_dmarc_policy.reject": "отклонять",
    "commands.whois.email_line_dkim": "DKIM: {selectors}",
    # TASK-0040 (ADR 040): компактный инлайн + pending placeholder
    "commands.whois.email_compact_status": "SPF: {spf} · DMARC: {dmarc}",
    "commands.whois.pending_collect": "⏳ Собираю {section}… Нажмите 🔄 Обновить через несколько секунд",
    "commands.whois.source_just_now": "ℹ️ Данные получены: только что",
    "commands.whois.source_cached": "ℹ️ Данные из кэша, обновлены {ago}",
    "commands.whois.free": "🌐 {domain} — не зарегистрирован\n\nДомен свободен для регистрации.",
    # TASK-0092: «свободен» по WHOIS, но RDAP-подтверждение получить не удалось
    "commands.whois.free_unverified": (
        "🌐 {domain} — записи в WHOIS не найдено\n\n"
        "Похоже, домен свободен, но подтвердить это по второму источнику "
        "(RDAP) не удалось. Если домен зарегистрирован недавно — данные "
        "реестра могли ещё не обновиться. Проверьте позже: /check {domain}"
    ),
    # ------------------------------------------------------------------
    # /list — строка
    # ------------------------------------------------------------------
    "commands.list.row_known": "{emoji} {subdomain_mark}{domain} — {days_until} ({date}){muted}",
    "commands.list.row_unknown": "{emoji} {subdomain_mark}{domain} — нет данных{muted}",
    "commands.list.row_expiry_hidden": "{emoji} {subdomain_mark}{domain} — дата скрыта реестром{muted}",
    "commands.list.row_wishlist": "🎯 {domain} — жду освобождения",
    "commands.list.muted_suffix": " 🔕",
    "commands.list.unknown_value": "—",
    # Этап 9 — поиск/фильтры/wishlist
    "list.search.placeholder": "🔍 Поиск",
    "list.search.prompt": "Введите подстроку для поиска или /cancel",
    "list.search.current": "🔍 Поиск: <code>{query}</code>",
    "list.search.clear": "❌ Сбросить поиск",
    "list.search.empty": "По запросу <code>{query}</code> ничего не найдено.",
    "list.filter.critical": "🚨 С проблемами",
    "list.filter.expired": "💀 Истёкшие",
    # ------------------------------------------------------------------
    # /stats
    # ------------------------------------------------------------------
    "commands.stats.body": (
        "📊 Ваша статистика\n"
        "\n"
        "Всего доменов: {total}\n"
        "├ С данными: {with_data}\n"
        "└ Без данных: {without_data}\n"
        "\n"
        "Истекает:\n"
        "├ За 7 дней: {exp_7}\n"
        "├ За 30 дней: {exp_30}\n"
        "└ За 90 дней: {exp_90}\n"
        "\n"
        "🔕 Без уведомлений: {muted}\n"
        "📅 Добавлено за месяц: {added_month}"
    ),
    # ------------------------------------------------------------------
    # /settings
    # ------------------------------------------------------------------
    "commands.settings.menu": (
        "⚙️ Настройки\n"
        "\n"
        "🌍 Часовой пояс: {timezone}\n"
        "🕘 Время напоминаний: {hour:02d}:00\n"
        "🔔 Дни напоминаний: {notify_days}\n"
        "🌐 Язык: {language}"
    ),
    "commands.settings.choose_timezone": "Выберите часовой пояс или введите вручную:",
    "commands.settings.tz_prompt_manual": (
        "Введите имя часового пояса в формате IANA (например, Europe/Moscow). "
        "Или /cancel чтобы отменить."
    ),
    "commands.settings.tz_saved": "✅ Часовой пояс сохранён: {timezone}",
    "commands.settings.choose_time": "Выберите час, когда отправлять напоминания:",
    "commands.settings.time_saved": "✅ Время напоминаний: {hour:02d}:00",
    "commands.settings.choose_days": (
        "За сколько дней до истечения напомнить? Выберите пресет или введите свои:"
    ),
    "commands.settings.days_prompt_custom": (
        "Введите дни через пробел или запятую, например: 60 30 14 7 3 1\n"
        "Или /cancel чтобы отменить."
    ),
    "commands.settings.days_saved": "✅ Дни напоминаний: {notify_days}",
    "commands.settings.choose_language": "Выберите язык:",
    "commands.settings.language_saved": "✅ Язык сохранён: {language}",
    "commands.settings.lang_ru_name": "Русский",
    "commands.settings.lang_en_name": "English",
    # ------------------------------------------------------------------
    # /csv
    # ------------------------------------------------------------------
    "csv.empty": "У вас нет доменов для экспорта.",
    "csv.generating": "Готовлю файл с {count} доменами…",
    "csv.ready": "Файл готов: {count} доменов",
    # ------------------------------------------------------------------
    # /download
    # ------------------------------------------------------------------
    "download.intro": (
        "📥 Импорт доменов\n"
        "\n"
        "Пришлите файл TXT или CSV со списком доменов "
        "(по одному на строку или в первой колонке).\n"
        "\n"
        "Лимит: {limit} доменов за раз. Используйте /cancel чтобы отменить."
    ),
    "download.cancel": "Импорт отменён.",
    "download.timeout": "Время ожидания истекло, начните /download заново.",
    "download.no_file": "Пришлите файл или /cancel.",
    "download.too_large": "❌ Файл слишком большой, максимум {max_mb} МБ.",
    "download.parse_failed": "❌ Не удалось разобрать файл.",
    "download.rate_limit": "❌ Импорт можно делать не чаще {limit} раз в сутки.",
    "download.preview": (
        "📋 Найдено {total} доменов\n"
        "\n"
        "✅ Валидных и новых: {new}\n"
        "⚠️ Уже отслеживается: {already}\n"
        "❌ Невалидных: {invalid}"
    ),
    "download.preview_truncated": (
        "\n\n⚠️ Лимит {limit} доменов на один импорт. Остальное в файле проигнорировано."
    ),
    "download.confirm_button": "✅ Добавить {count}",
    "download.cancel_button": "❌ Отмена",
    "download.success": (
        "✅ Добавлено {count} доменов.\n"
        "Подписки сохранены. Недостающие WHOIS-данные ожидают проверки в фоне."
    ),
    "download.limit_exceeded": (
        "⚠️ Можно добавить только {fits} из {requested} — у вас лимит {limit} доменов.\n"
        "Удалите ненужные через /rmv или /list."
    ),
    "download.nothing_to_add": "Все домены из файла уже отслеживаются.",
    # ------------------------------------------------------------------
    # /admin
    # ------------------------------------------------------------------
    "admin.forbidden": "❌ Команда доступна только администраторам.",
    "admin.stats": (
        "📊 Статус системы\n"
        "\n"
        "👤 Пользователей: {users}\n"
        "🌐 Доменов в кэше: {cached_domains}\n"
        "📌 Подписок (user_domains): {tracked}\n"
        "⏳ Ожидают проверки: {due_checks}"
    ),
    "admin.alert_sent": "✅ Алерт отправлен.",
    "admin.alert_no_text": "Использование: /admin alert <текст>",
    "admin.alert_no_channel": "❌ ADMIN_CHANNEL_ID не настроен.",
    "admin.unknown": (
        "Доступные команды:\n"
        "/admin stats — текущая статистика\n"
        "/admin alert <текст> — тестовая отправка в канал"
    ),
    # ------------------------------------------------------------------
    # /download (старые ключи, использовались заглушкой)
    # ------------------------------------------------------------------
    "commands.download.prompt": (
        "📥 Импорт доменов\n"
        "\n"
        "Пришлите файл TXT или CSV со списком доменов "
        "(по одному на строку или в первой колонке).\n"
        "\n"
        "Лимит: {limit} доменов за раз."
    ),
    "commands.download.send_file_or_cancel": "Пришлите файл или /cancel",
    "commands.download.parse_failed": "❌ Не удалось разобрать файл.",
    "commands.download.preview": (
        "📋 Найдено {total} доменов\n"
        "\n"
        "✅ Валидных и новых: {new}\n"
        "⚠️ Уже отслеживается: {already}\n"
        "❌ Невалидных: {invalid}"
    ),
    "commands.download.done": (
        "✅ Добавлено {count} доменов.\n"
        "Подписки сохранены. Недостающие WHOIS-данные ожидают проверки в фоне."
    ),
    # ------------------------------------------------------------------
    # Уведомления (Этап 5)
    # ------------------------------------------------------------------
    "notifications.expiry.title": "⏰ Скоро истечёт регистрация",
    "notifications.expiry.body": (
        "⏰ <b>{domain}</b>\n"
        "\n"
        "📅 Истекает: {expires_at} (через {days_left})\n"
        "🏢 Регистратор: {registrar}\n"
        "\n"
        "Не забудьте продлить."
    ),
    "notifications.expiry.button_renewed": "✅ Уже продлил",
    "notifications.expiry.button_mute": "🔕 Не напоминать про этот домен",
    "notifications.change.registrar": (
        "🏢 <b>{domain}</b> — сменился регистратор\n\nБыло: {old}\nСтало: {new}"
    ),
    "notifications.change.ns": (
        "🌍 <b>{domain}</b> — сменились NS-серверы\n\nБыло: {old}\nСтало: {new}"
    ),
    "notifications.change.status": (
        "🔧 <b>{domain}</b> — изменились статусы\n\nБыло: {old}\nСтало: {new}"
    ),
    "notifications.change.expires_at": (
        "📅 <b>{domain}</b> — изменилась дата истечения\n\nБыло: {old}\nСтало: {new}"
    ),
    "notifications.change.registrant": (
        "👤 <b>{domain}</b> — изменился владелец\n\nБыло: {old}\nСтало: {new}"
    ),
    "notifications.change.privacy_revealed": (
        "👤 <b>{domain}</b> — владелец раскрыл данные\n\nТеперь: {new}"
    ),
    "notifications.change.privacy_hidden": (
        "👤 <b>{domain}</b> — владелец скрыл данные\n\nБыло: {old}"
    ),
    "notifications.change.button_open": "🌐 Открыть домен",
    "notifications.change.unknown": "—",
    "notifications.problem.title": "⚠️ Не удаётся проверить {domain}",
    "notifications.problem.body": (
        "⚠️ <b>{domain}</b>\n"
        "\n"
        "Не получается обновить WHOIS-данные.\n"
        "Последняя успешная проверка: {last_ok}\n"
        "Известная дата истечения: {expires_at}\n"
        "\n"
        "Попробуйте ещё раз вручную или проверьте, что домен ещё активен."
    ),
    "notifications.problem.button_retry": "🔄 Попробовать сейчас",
    "notifications.problem.button_mute": "🔕 Не уведомлять о проблемах",
    # ------------------------------------------------------------------
    # Уведомления — SSL (Этап 12, ADR 030)
    # ------------------------------------------------------------------
    "notifications.ssl_expiry.body": (
        "🔒 <b>{domain}</b> — скоро истечёт SSL-сертификат\n"
        "\n"
        "📅 Действителен до: {not_after} ({days_left})\n"
        "🏛️ Издатель: {issuer}\n"
        "\n"
        "Если у вас auto-renewal — проверьте, что он отрабатывает."
    ),
    "notifications.ssl_expiry.button_renewed": "✅ Обновил",
    "notifications.ssl_expiry.button_mute": "🔕 Не напоминать про этот сертификат",
    "notifications.ssl_change.issuer": (
        "🏛️ <b>{domain}</b> — сменился издатель SSL-сертификата\n\nТеперь: {issuer}"
    ),
    "notifications.ssl_change.not_after": (
        "🔒 <b>{domain}</b> — SSL-сертификат перевыпущен\n\nНовая дата истечения: {not_after}"
    ),
    "notifications.ssl_change.unreachable": (
        "⚠️ <b>{domain}</b> — HTTPS не отвечает\n\n"
        "Сайт перестал отдавать SSL-сертификат. Проверьте, что веб-сервер работает."
    ),
    "notifications.ssl_change.reachable": ("✅ <b>{domain}</b> — HTTPS снова работает"),
    # DNS (Этап 14, ADR 032)
    "notifications.dns_change.ns_unchanged": "NS-серверы не изменились: {records}",
    "notifications.dns_change.a_changed": (
        "🟠 <b>{domain}</b> — изменились A-записи\n\nТеперь: {records}"
    ),
    "notifications.dns_change.aaaa_changed": (
        "🟠 <b>{domain}</b> — изменились AAAA-записи\n\nТеперь: {records}"
    ),
    "notifications.dns_change.ns_changed": (
        "🟠 <b>{domain}</b> — изменились NS-серверы\n\nТеперь: {records}"
    ),
    "notifications.dns_change.ns_mismatch_detected": (
        "🚨 <b>КРИТИЧНО: {domain}</b>\n\n"
        "DNS отдаёт NS-серверы, отличные от тех что в registry (WHOIS). "
        "Это классический признак угона домена или незавершённой "
        "миграции DNS. Проверь /whois и убедись что NS-записи в "
        "registry соответствуют тому что ты ожидаешь.\n\n"
        "DNS-NS: {records}"
    ),
    "notifications.dns_change.ns_mismatch_resolved": (
        "✅ <b>{domain}</b> — расхождение DNS-NS и registry-NS устранено"
    ),
    "notifications.dns_change.unreachable": (
        "🚨 <b>{domain}</b> — DNS перестал отвечать\n\n"
        "Домен может быть истёкшим, удалённым или временно недоступен. "
        "Если ты не вносил изменений — это срочно."
    ),
    "notifications.dns_change.reachable": ("✅ <b>{domain}</b> — DNS снова работает"),
    # Email-intel (ADR 036)
    "notifications.email_change.mx": (
        "📧 <b>{domain}</b> — изменились MX-записи\n\n"
        "Список почтовых серверов изменился. Проверьте, что изменения ожидаемые."
    ),
    "notifications.email_change.spf": (
        "📧 <b>{domain}</b> — изменилась SPF-запись\n\n"
        "SPF-политика изменилась. Проверьте, что изменения ожидаемые."
    ),
    "notifications.email_change.dmarc": (
        "📧 <b>{domain}</b> — изменился DMARC\n\n"
        "DMARC-политика изменилась. Проверьте, что изменения ожидаемые."
    ),
    "notifications.email_change.dkim": (
        "📧 <b>{domain}</b> — изменились DKIM-селекторы\n\n"
        "Список DKIM-селекторов изменился. Проверьте, что изменения ожидаемые."
    ),
    "notifications.email_change.unreachable": (
        "⚠️ <b>{domain}</b> — DNS для email-записей недоступен\n\n"
        "Не удаётся резолвить MX/SPF/DMARC. Домен может быть истёкшим или удалённым."
    ),
    "notifications.email_change.reachable": ("✅ <b>{domain}</b> — email-записи снова доступны"),
    # Subdomain monitoring (TASK-0029, ADR 038)
    "notifications.subdomain.new_header": "🆕 Обнаружены новые поддомены:",
    "notifications.subdomain.removed_header": "➖ Исчезли поддомены:",
    "notifications.subdomain.and_more": "… и ещё {count} шт.",
    "notifications.ack.muted": "🔕 Уведомления для этого домена выключены",
    "notifications.ack.refresh_started": "🔄 Запустил повторную проверку",
    "notifications.ack.no_access": "❌ Этот домен не в вашем списке",
    "notifications.value.unknown": "—",
    "notifications.value.never": "никогда",
    "notifications.wishlist.available.subdomain": "Подписка на <b>{domain}</b> наблюдает регистрацию родительского домена <b>{parent}</b>, а не отдельную регистрацию поддомена.",
    "notifications.wishlist.available.add_command": "Чтобы начать отслеживание, отправьте боту команду <code>/add {domain}</code>.",
    "notifications.wishlist.available.title": "🎉 Домен <b>{domain}</b> освободился!",
    "notifications.wishlist.available.body": (
        "Можете зарегистрировать через любого регистратора.\n\n"
        "<i>Помните: автоматизированные drop-catchers могут оказаться быстрее "
        "ручного захвата популярных доменов.</i>"
    ),
    "notifications.wishlist.available.button_track": "📌 Начать отслеживать",
    "notifications.wishlist.available.button_dismiss": "OK",
    "notify.on": "🔔 Уведомления для {domain} включены",
    "notify.off": "🔕 Уведомления для {domain} выключены",
    # Этап 9 — /wishlist
    "commands.wishlist.empty": (
        "🎯 Wishlist пуст.\n\nДобавьте через /wishlist <code>example.com</code> "
        "или кнопку «Хочу когда освободится» в карточке /whois."
    ),
    "commands.wishlist.header": "🎯 Ваш wishlist ({total})\n\nСтраница {page}/{total_pages}",
    "commands.wishlist.added": (
        "🎯 <b>{domain}</b> добавлен в wishlist.\n"
        "Пришлю одно уведомление, когда домен освободится."
    ),
    "commands.wishlist.tracked_now": (
        "✅ <b>{domain}</b> теперь у вас в обычном /list. Удачной регистрации!"
    ),
    "commands.wishlist.already_added": (
        "⚠️ <b>{domain}</b> уже есть в wishlist. "
        "Вы получите уведомление, когда домен освободится."
    ),
    "commands.wishlist.removed": "🎯 <b>{domain}</b> убран из wishlist.",
    "commands.wishlist.not_found": "⚠️ Домен не найден в wishlist.",
    # ------------------------------------------------------------------
    # Subdomain enumeration (Этап 18, ADR 037)
    # ------------------------------------------------------------------
    "commands.subdomains.searching": (
        "🔍 Ищу поддомены <b>{domain}</b>...\n\n"
        "Запрос к crt.sh может занять время. Результат пришлю отдельно."
    ),
    "commands.subdomains.header": (
        "🔍 Поддомены <b>{domain}</b>\n\n" "Найдено: {count}\n" "Обновлено: {fetched_at}"
    ),
    "commands.subdomains.list_item": "• {subdomain}",
    "commands.subdomains.empty": (
        "🔍 Поддомены <b>{domain}</b>\n\n" "Пока ничего не найдено. Попробуйте позже."
    ),
    "commands.subdomains.no_cache": (
        "🔍 Поддомены <b>{domain}</b>\n\n" "Кэш пуст или устарел. Попробуйте команду позже."
    ),
    "commands.subdomains.unavailable": (
        "⚠️ Не удалось получить поддомены <b>{domain}</b>\n\n"
        "crt.sh временно недоступен. Попробуйте позже."
    ),
    "commands.subdomains.invalid_domain": "❌ Некорректный домен",
    "commands.subdomains.public_suffix": "❌ Это публичный суффикс, а не домен",
    "commands.subdomains.button_track": "📌 Отслеживать",
    "commands.subdomains.button_track_all": "📌 Отслеживать все",
    "commands.subdomains.button_refresh": "🔄 Обновить",
    "commands.subdomains.too_many": (
        "⚠️ Найдено {count} поддоменов.\n\n"
        "Лимит отображения: {max}.\n"
        "Попробуйте выбрать конкретный поддомен или воспользуйтесь фильтром."
    ),
    "commands.subdomains.track_all_result": (
        "✅ Добавлено: {added}\n" "⏭ Уже отслеживается: {skipped}\n" "{errors_msg}"
    ),
    "commands.subdomains.track_all_result_errors": "❌ Ошибок: {errors}",
    # ------------------------------------------------------------------
    # Inline-кнопки приветствия (callbacks из start_keyboard)
    # ------------------------------------------------------------------
    "start.check_prompt": (
        "🌐 Пришлите домен сообщением — покажу WHOIS.\n"
        "Или используйте команду: /whois example.com"
    ),
    # ------------------------------------------------------------------
    # WebApp (mini-app, ADR 043)
    # ------------------------------------------------------------------
    "webapp.open_prompt": (
        "📱 Дашборд портфеля: здоровье доменов, календарь истечений, "
        "алерты и группы — по кнопке ниже."
    ),
    "webapp.journal.expiry": "Срок WHOIS",
    "webapp.journal.ssl_expiry": "Срок SSL",
    "webapp.journal.ssl_issuer_change": "Изменился издатель SSL",
    "webapp.journal.ssl_not_after_change": "Изменился срок SSL",
    "webapp.journal.ssl_unreachable": "SSL недоступен",
    "webapp.journal.ssl_reachable": "SSL доступен",
    "webapp.journal.ns_change": "Изменились NS",
    "webapp.journal.registrar_change": "Изменился регистратор",
    "webapp.journal.status_change": "Изменился статус WHOIS",
    "webapp.journal.expiry_change": "Изменился срок WHOIS",
    "webapp.journal.registrant_change": "Изменились данные владельца",
    "webapp.journal.problem": "Проблема домена",
    "webapp.journal.dns_a_change": "Изменились A-записи",
    "webapp.journal.dns_aaaa_change": "Изменились AAAA-записи",
    "webapp.journal.dns_ns_change": "Изменились DNS NS",
    "webapp.journal.dns_ns_mismatch_detected": "Обнаружено расхождение NS",
    "webapp.journal.dns_ns_mismatch_resolved": "Расхождение NS устранено",
    "webapp.journal.dns_unreachable": "DNS недоступен",
    "webapp.journal.dns_reachable": "DNS доступен",
    "webapp.journal.email_mx_change": "Изменились MX",
    "webapp.journal.email_spf_change": "Изменился SPF",
    "webapp.journal.email_dmarc_change": "Изменился DMARC",
    "webapp.journal.email_dkim_change": "Изменился DKIM",
    "webapp.journal.email_unreachable": "Email-проверка недоступна",
    "webapp.journal.email_reachable": "Email-проверка доступна",
    "webapp.journal.subdomain_new": "Обнаружен поддомен",
    "webapp.journal.subdomain_removed": "Поддомен исчез",
    "webapp.journal.wishlist_available": "Wishlist: возможное освобождение",
    "webapp.journal.unknown": "Уведомление",
    "webapp.journal.days": "Дней до истечения: {days}",
    "restore.ops.none": "нет",
    "restore.alert.title": "Проверка восстановления",
    "restore.alert.failure": "Класс: {kind}; профиль: {profile}. Успех восстановления не подтверждён.",
    "restore.alert.recovery": "Проверка восстановления снова подтверждена; профиль: {profile}.",
    "restore.ops.disabled": "♻️ Проверка восстановления: выключена",
    "restore.ops.unavailable": "♻️ Проверка восстановления: недоступна · последнее подтверждение {verified}",
    "restore.ops.never": "♻️ Проверка восстановления: ещё не выполнялась",
    "restore.ops.running": "♻️ Проверка восстановления: выполняется (попытка {attempt}) · последнее подтверждение {verified}",
    "restore.ops.verified": "♻️ Проверка восстановления: подтверждена {verified}",
    "restore.ops.failed": "♻️ Проверка восстановления: ошибка (попытка {attempt}) · последнее подтверждение {verified}",
    "restore.ops.unknown": "♻️ Проверка восстановления: UNKNOWN (попытка {attempt}) · последнее подтверждение {verified}",
    "restore.ops.stale": "♻️ Проверка восстановления: устарела · последнее подтверждение {verified}",
    "history.notice.title": "Изменение домена: {domain}",
    "history.notice.event": "{subsystem}: {kind}",
    "history.notice.time": "Наблюдалось: {time}",
    "history.notice.parent": "WHOIS регистрируемого родителя: {domain}",
    "history.notice.same_ns": "NS не изменились: {names}.",
    "history.notice.ns_unavailable": "имена не вошли в краткий снимок",
    "history.notice.details": "Полный снимок: WebApp → домен → История. Текущая карточка: /whois {domain}",
    "history.notice.value": "{side} · {field}: {value}",
    "history.notice.preview": "Краткий снимок; пропущенные, приватные и неизвестные значения не доказывают удаление.",
    "history.side.old": "Было",
    "history.side.new": "Стало",
    "history.side.context": "Контекст",
    "history.subsystem.whois": "WHOIS",
    "history.subsystem.dns": "DNS",
    "history.subsystem.ssl": "SSL",
    "history.subsystem.email": "Почта",
    "history.field.expires_at": "Срок регистрации",
    "history.field.registrar": "Регистратор",
    "history.field.name_servers": "NS WHOIS",
    "history.field.status": "Статус",
    "history.field.is_redacted": "Владелец скрыт",
    "history.field.a_records": "IPv4",
    "history.field.aaaa_records": "IPv6",
    "history.field.ns_records": "NS DNS",
    "history.field.asn_set": "ASN",
    "history.field.is_reachable": "Доступность",
    "history.field.resolution_state": "Результат DNS",
    "history.field.ns_mismatch_active": "Расхождение NS",
    "history.field.not_after": "Срок сертификата",
    "history.field.issuer_cn": "Издатель CN",
    "history.field.issuer_o": "Организация издателя",
    "history.field.mx_records": "MX",
    "history.field.spf_mode": "Режим SPF",
    "history.field.spf_is_multiple": "Несколько SPF",
    "history.field.dmarc_policy": "Политика DMARC",
    "history.field.dmarc_subpolicy": "Политика DMARC поддоменов",
    "history.field.dmarc_pct": "Процент DMARC",
    "history.field.dkim_selectors": "Селекторы DKIM",
    "history.field.ns_unchanged": "NS прежние",
    "history.field.old_ns": "Прежние наблюдавшиеся NS",
    "history.field.new_ns": "Новые наблюдавшиеся NS",
    "history.field.whois_ns": "Сравниваемые NS WHOIS",
    "history.field.error_code": "Категория результата",
    "history.field.incomplete": "Неполное наблюдение",
    "history.field.content_changed": "Содержимое изменилось",
    "history.field.values_not_stored": "Приватные значения не сохранены",
    "history.certificate.issuer": "Издатель сертификата",
    "history.field.changed_keys": "Изменённые поля сертификата",
    "history.field.legacy_type": "Тип уведомления",
    "history.kind.expires_at": "Изменился срок регистрации",
    "history.kind.registrar": "Изменился регистратор",
    "history.kind.ns": "Изменились NS WHOIS",
    "history.kind.status": "Изменился статус",
    "history.kind.registrant_changed": "Изменился владелец",
    "history.kind.privacy_changed": "Изменилась приватность владельца",
    "history.kind.a_changed": "Изменился IPv4",
    "history.kind.aaaa_changed": "Изменился IPv6",
    "history.kind.ns_changed": "Изменились NS DNS",
    "history.kind.ns_mismatch_detected": "Обнаружено расхождение NS",
    "history.kind.ns_mismatch_resolved": "Расхождение NS устранено",
    "history.kind.became_unreachable": "Проверка не удалась после успешного наблюдения",
    "history.kind.became_reachable": "Доступность восстановилась",
    "history.kind.certificate_changed": "Изменился сертификат",
    "history.kind.mx_changed": "Изменились MX",
    "history.kind.spf_changed": "Изменился SPF",
    "history.kind.dmarc_changed": "Изменился DMARC",
    "history.kind.dkim_changed": "Изменился набор селекторов DKIM",
}
