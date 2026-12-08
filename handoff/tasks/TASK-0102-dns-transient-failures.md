---
id: TASK-0102
title: DNS: временный сбой не означает удаление записи
status: done
milestone: operations
adr: ""
area: code
depends_on: []
branch: task/0102-dns-transient-failures
owner: Codex
session: docs/sessions/2026-12-06_task-0102-dns-transient-failures.md
pr: https://github.com/nmetluk/whois-watcher/pull/64
created: 2026-12-06
merge_commit: 4005fdff0788b4b6ebae1d83a16dc27a6337dbaf
---

# TASK-0102 — Сбой DNS не равен удалению записи

## Цель

Не публиковать частично полученный DNS/email snapshot как достоверные
пустые записи и не отправлять ложные уведомления об их удалении.

## Реализация

- DNS monitor: любой Timeout/SERVFAIL/другой DNSException отдельного типа
  отклоняет весь snapshot данного resolver; fallback пробует следующий.
  Только полноценные ответы или NoAnswer подтверждают пустые списки.
- Email monitor: TXT/SPF/DMARC/DKIM сетевые ошибки возвращают
  EmailIntelError(dns_unreachable); прежние записи остаются в БД.
  Каждый DKIM selector отличает NoAnswer/NXDOMAIN от сетевого сбоя;
  один failed selector отклоняет частичный набор остальных селекторов.
- NS mismatch не считается устранённым при ошибке/неизвестных NS.
- Сохранённый email snapshot не вызывает повторное unreachable-уведомление
  на каждом retry: fail_count фиксирует полосу последовательных ошибок.
- Cancellation остаётся cancellation, не превращается в пустые данные.

## Проверки

Матрицы A/AAAA/NS/MX и Timeout/NoNameservers/прочих DNSException, fallback,
TXT/DMARC/DKIM, подтверждённое отсутствие, один failed DKIM selector,
NS-mismatch и повторный email failure. Моки spec/autospec; без сети.
Старые MX-тесты теперь мокают NoAnswer для отсутствующих остальных типов,
а не generic Exception, который больше не означает отсутствие записей.

## Миграции

Не требуются. Код независим от TASK-0101 и применяется поверх main.

## Приёмка

Unit-тесты, Ruff/Black/mypy и полный CI зелёные; отчёт создан.
Деплой и real-world Telegram тест отражаются отдельно, если выполнены.
