# TASK-0155 — свежесть MX

Исполнитель codex. Clean clone main e043605f2421fb5fdea6960e3ffbd64222fe468d,
frozen Python3.12 environment, hooks installed. Claim9706fcb опубликован в
ветке task/0155-email-mx-freshness. Scope — Issue133/task;0156 отдельно после
приёмки. Production/пользовательские данные/DNS/Telegram network не читались.

## Исходное наблюдение

whois._send_whois_card проверяет только email_cache is None, deep callback
только next_check_at, check_email_deep читает mx_records без возраста,
calculate_next_email_check при SPF+DMARC возвращает7days. Due repository
учитывает только сохранённый next_check_at. Граница принята строгой24h.

Первый компонент: общий UTC predicate,7tests passed (Python3.12):0,
24h−1us,24h,24h+1us,7days,future,unknown/naive/timezone equivalence.
Пока не интегрирован в пользовательские/worker пути; это НЕ сдача.

## Выбранное направление

Использовать существующий basic worker/resolver и repository для refresh,
исходное время успешного MX snapshot; attempt/next/deep fetched не заменяют его.
Описать provenance в existing JSONB dane под отдельным versioned ключом
(все найденные readers используют отдельные known fields), включая source
observed_at,domain и MX host+priority. Старые deep без provenance пересобрать;
проверять own10min и исходные24h/совпадение актуального набора.
SQL migration не предполагается; до реализации проверить все callers.
Для concurrency требуется проверка владения existing Redis lease после
scoped cache row lock перед принятием результата, token-safe unlock; diff
вычислять по актуальной locked строке. Это отдельное пересечение для будущего
merge с ordering fence PR132, не перенос всей незавершённой истории в main.
Планировщик: daily success, override старого weekly с сохранением failure
backoff и bounded batch/dedup. Реальные PG/ARQ и bot paths ещё предстоят.
Доставку нового deep snapshot после commit не объявлять исправленной:0156.

## Сохранение PR132

При смене окружения прежний /tmp/ww-task-0111-executor недоступен. Remote
757fd218d882a0a51e5485a006e9dd0b6ecd84ac/draft PR132 не изменялся/не отменялся.
Создан отдельный preserved worktree от этой ветки с двумя восстановленными
незапушенными изменениями: R11107 positive due score/exact expected Redis
close warning и SOURCE reference из accepted job151573447817. Resume notes
содержат proof12PG/Redis/HTTP passed обеPython и8ADR047receipt cases. TARGET
observations старые намеренно: нужен actual target и возврат ci_restore order.
Не сигналить старые PID/ports из прежней среды: ownership сейчас не подтверждён.
