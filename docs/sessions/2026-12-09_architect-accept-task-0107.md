# Приёмка TASK-0107 после исправлений и назначение TASK-0108

**Дата:** 2026-12-09 · **Роль:** архитектор · **PR:** #76 · **Issue:** #75.
Проверен конечный head `c04368eade40676959a65c46b105eb63c8f30e0f`.
[Повторное review](https://github.com/nmetluk/whois-watcher/pull/76#pullrequestreview-6252889142)
фиксирует принятие. Блокирующих замечаний в scope TASK-0107 не осталось.

## Оба P2 закрыты

Первое review и воспроизведения сохранены в
`docs/sessions/2026-12-09_architect-review-task-0107.md`.
Повторно рассмотрены исходная реализация и diff исправлений, тесты и новый
session `docs/sessions/2026-12-09_task-0107-review-fixes.md`.

DENIC fixture → реальный parser → ORM cache → DTO/оба GET теперь сохраняют
unknown/null. Synthetic free заменён на ambiguous_success. Успешный timestamp
не становится доказательством отсутствия регистрации; в текущей схеме нет
persisted negative-признака. PostgreSQL commit/new AsyncSession и RU/EN
frontend защищают этот контракт; общая WHOIS-семантика/схема не менялась.

Реальный pack проверяется для track И dismiss. Для длинного ASCII/IDN sender
использует короткий dismiss и полный локализованный /add в тексте. Исходный
domain остаётся в exists/record_sent/mark_notified. Sender tests не мокают
клавиатуру, проверяют оба action на границе domain 51/52 байта (dismiss 64/65),
все callback lengths, success/failure/forbidden/blocked и точное удаление
после успешной отправки. Обычная короткая клавиатура сохранена.
Оба inline review threads отмечены resolved после проверки.

## Проверки и merge

Независимо повторены локально **96 Wishlist/backend/lifecycle tests** и
все **94 frontend tests** (10 файлов). Локальный повтор PostgreSQL/мутаций
не заявляется: CI и evidence mutation-проверок исполнителя сверены отдельно.
[CI точного SHA](https://github.com/nmetluk/whois-watcher/actions/runs/48208668946)
подтверждён по GitHub checks и логам: **1601 backend passed**, включая новую
PostgreSQL DENIC committed-cache→оба GET regression, **94 frontend passed**,
Ruff/Black/mypy (169 source files), build/icon budget.
[Handoff validation](https://github.com/nmetluk/whois-watcher/actions/runs/48208668983)
зелёный; локально validate — 130 задач.

PR #76 слит с --match-head-commit проверенного head.
Merge commit — `5d0edf3394829ea38702716f8612cfe9ab92918f`.
После fetch/fast-forward main `scripts/handoff.py done TASK-0107` подтвердил
настоящий merge через GitHub, записал done/merge_commit и пересобрал INDEX.
Issue #75 закрывается после публикации итогового состояния.
Schema/workflows/lockfiles/auth не менялись, add/settings/groups/handoff и
VDS CI сохранены. Миграций и production deploy нет; реальный мобильный
Telegram smoke и новая production/browser-проверка не заявляются.

## Следующее назначение

**TASK-0108 — импорт файлов и экспорт CSV**,
[Issue #77](https://github.com/nmetluk/whois-watcher/issues/77).
Спецификация дополнена после чтения csv_io, /csv/download и WebApp import,
лимитов, API helpers, экрана-заглушки и прежних регрессий TASK-0104.

Нужны реальный file upload с byte/record caps до записи, корректный CSV/TXT
parser (в том числе quoted multiline), отдельные AddStatus/counters с legacy
imported, контролируемый rollback при неожиданном сбое. Экспорт — настоящий
auth CSV attachment собственного полного tracked-портфеля, общий renderer
с защитой текстовых ячеек от формул и корректным import/export round-trip.
UI использует настоящий File и response bytes, сохранённый RU/EN, ошибки,
retry и pending; toast без файла не считается экспортом. Root/subapp body cap,
PostgreSQL ownership/commit/rollback и App-level тесты входят в приёмку.
Расширенные preview/undo/group assignment остаются TASK-0124.

Новая ветка/PR после claim актуального main; merge/deploy и следующие фичи
исполнителю не поручены. STATE/ACTIVE/TODO/план синхронизированы; оставшиеся
рекомендации и аудит 0129 сохранены. Проверки документов: handoff validate,
INDEX, локальные Markdown-ссылки, git diff --check и hooks при коммите.
