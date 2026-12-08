# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-12-08

### Changed

- Додано примітки про походження коду веб-інтерфейсу (Antigravity/Gemini) та його верифікацію у файлах `src/api/web/`, тестах (`test_web.py`, `test_web_app_js.py`, `node_harness.py`), `README.md` і `docs/testing/usability-test.md`.
- Оновлено веб-інтерфейс (`src/api/web/`) за макетами Figma: токени кольорів і типографіки Inter у `:root`, адаптивна шапка з бейджем ролі, сторінки списку ігор (фільтри, вкладки, сітка карток), деталей гри (картка «Про гру», лічильник місць, таблиця керування), створення/редагування гри (двоколонковий макет, тривалість у годинах, підказка часу завершення), календаря кімнат (тижнева стрічка, шкала 12:00–22:00 із авторозширенням, мобільні картки) та спільне оформлення решти сторінок.

### Added

- Задокументовано ручне тестування зручності USAB-001 на трьох учасниках; результати та обмеження вибірки наведено в `docs/testing/usability-test.md` (U5).
- Оновлено README та `docs/code-quality/progress.md` з описом десяти сторінок вебінтерфейсу й результатів тестування зручності (U7).
- Розширені демо-дані в `src/api/seed.py` (кімнати `room_4`–`room_5`, 12 користувачів із паролем `demo-pass-1`, 8 ігор, блокування `room_3` і 2 сповіщення для `player@club.test`) та скрипт скидання БД `scripts/reset_demo_data.py` (працює з поточним `DATABASE_URL`, очищає таблиці у порядку FK без `alembic_version`, вимагає `--yes` і друкує кількість рядків; тести в `test_reset_demo_data.py`).
- Завантаження й видалення аватара в інтерфейсі (X5, FR-012): на `profile.html` вибір PNG/JPEG/WebP до 1 МБ, попередній перегляд через `URL.createObjectURL`, кнопки «Завантажити» і «Видалити»; `App.api` приймає `FormData` без `Content-Type: application/json` та `{blob: true}`, зображення отримується через `fetch` із Bearer; помилки 413, 415 і 403 показує `App.showError`. Тести: `test_web_app_js.py`, `test_web.py`.
- Підтримка MySQL (X2): `DATABASE_URL=mysql+pymysql://...`, явні довжини `String` у моделях і baseline-міграції, драйвер PyMySQL, `charset=utf8mb4` і перевірка з'єднань у `db.py`, повтори на помилках MySQL 1213/1205 у `resilience.py`, іменований замок кімнати `GET_LOCK` (`store.room_booking_lock`), бінарне порівняння id і токенів на MySQL під час зміни розкладу, `docker-compose.yml` з `mysql:8.0`, `TEST_DATABASE_URL` для тестів на іншій СУБД, ADR-006 і опис job для CI (`docs/ci-cd/mysql-ci-job.md`). SQLite лишається значенням за замовчуванням.
- Міграції схеми БД через Alembic (X1): `src/api/alembic.ini`, `src/api/migrations/`, початкова (baseline) ревізія `0001`. Сервер при старті виконує `alembic upgrade head` замість `create_all`; уже наявну базу без таблиці `alembic_version` позначає baseline-ревізією без втрати даних. Тести в `test_migrations.py` перевіряють порожню й стару базу та збіг міграцій з моделями.
- Зміна назви та місткості кімнати без передеплою (MAINT-001, D3): `PATCH /api/v1/rooms/{room_id}` приймає необов'язкові `name`, `capacity` та `is_blocked` (потрібне хоча б одне поле); лише власник клубу. Зменшити місткість нижче `max_players` будь-якої гри в кімнаті не можна (409 `ROOM_CAPACITY_BELOW_GAMES`). Старий виклик лише з `is_blocked` працює без змін.
- Додано форму адміністрування (U9) для зміни назви й місткості наявної кімнати; зміни надсилаються через `PATCH /api/v1/rooms/{room_id}`.
- Додано API аватарів користувача (X4): завантаження, перегляд і видалення PNG, JPEG та WebP до 1 МБ із перевіркою доступу за SEC-002.
- Зрозумілі повідомлення про помилки API та тайм-аути/мережеві збої через `App.describeError`, оновлення лічильника вільних місць без перезавантаження (PERF-001) та розмежування перегляду списку гравців за ролями (U2, `game.html`).
- Перенаправлення 401 при наявній сесії на `login.html?next=...` з підтримкою безпечного повернення до поточної сторінки (U2).
- Інтерфейс редагування гри у веб-клієнті (FR-002, U1): підтримка режиму редагування на `create-game.html` через PATCH-запити зі збереженням лише змінених полів, перевірка прав майстра/власника та кнопка «Редагувати» на `game.html`.
- Додано скрипт `scripts/dora_metrics.py` для автоматичного розрахунку метрик DORA за історією запусків GitHub Actions і знеособленого експорту JSON.
- Додано ручний workflow `Flaky tests` для повторного запуску тестів і звітування про нестабільні результати.
- Bounded retries with exponential backoff and full jitter for idempotent credentials lookup in `resilience.py` and `store.py`.
- Reliability test suite covering backoff, full jitter bounds, and fast fail HTTP 503 response (`test_reliability_retry.py`).
- SMTP-листи записаним гравцям при скасуванні гри та автоматичному скасуванні перетинних ігор через блокування кімнати: конфігурація через `SMTP_*`, вимкнені за замовчуванням (`SMTP_ENABLED=false`); збій пошти не відкочує операцію.

### Fixed

- Виправлено позиціювання першої та останньої міток годин у десктопному календарі (`calendar.html`, `style.css`), щоб підписи не налізали на шапку й не обрізалися знизу, та прибрано блок легенди під календарем.
- Обмежено перегляд списку гравців у грі майстром цієї гри та власником клубу (виправлення D-1, PR #246).
- Виправлено повідомлення після запису на гру: після успішного запису показується одне підтвердження, а стан запису не лишає застарілого повідомлення (PR #267).
- Підключено відображення помилок через `App.showError` для раніше проковтнутих catch-блоків на сторінках `games.html`, `index.html` та `game.html` (U2).
- Обмежено аргументи GitHub CLI, нормалізовано дати перед API-викликом і дозволено лише фіксовані шляхи звітів, щоб недовірені значення не ставали аргументами команд чи шляхами запису.
- Секція керування грою на game.html більше не показується гравцям (атрибут hidden перебивався стилями .manage-card).
- Remove duplicate definitions and redundant initial engine in `db.py` (R-05).
- Run route handlers in the thread pool instead of the event loop: `async def` without `await` replaced with `def` (R-08).
- Store failed-login counters in the database (`login_failures` table) and record them atomically under `db_lock`, so the lockout survives restarts and parallel attempts (R-09).
- Add a 15 s request timeout (`AbortController`) to `App.api` in the web client; the error code is `TIMEOUT` (R-12).
- `App.getMe` returns `null` only without a session or on 401; server and network failures are logged and rethrown (R-13).
- Filter, order and paginate games in SQL (`store.query_games`, `find_busy_game`, `room_has_games`) instead of scanning all games in Python (R-14).
- Bound the proxy cache (LRU, 1024 entries) and rebuild cached values from the database row, which removes manual invalidation and stale reads (R-15).

### Tests

- Node.js-тести для `app.js` (U4): `App.showError` для 409 (з `details`), 429 і 503 (з `Retry-After` і без нього), `TIMEOUT`, `NETWORK_ERROR`, 401-редирект за наявної сесії та очищення контейнера (`test_web_app_js.py`, спільний харнес `node_harness.py`); перевірка посилань та PATCH-режиму в `create-game.html` (`test_web.py`).
- Тести опису помилок, 401-редиректу, оптимістичного лічильника місць та обмеження списку гравців за ролями (`test_web.py`).
- Тести розмітки, прав доступу, валідації та оновлення календаря для редагування гри в інтерфейсі (FR-002) у `test_web.py`.
- Reliability tests for R-08, R-09, R-12, R-13, R-14 and R-15: `test_reliability_sync_handlers.py`, `test_reliability_login_lockout.py`, `test_reliability_frontend.py`, `test_reliability_game_queries.py`, `test_reliability_cache.py`.
- Reliability-тести D7 підтверджують відкат блокування кімнати й скасування гри при збоях під час запису сповіщень або `commit`, а також успішне повторення блокування після усунення помилки запису (`test_reliability_atomic_cancellation.py`).

## [0.1.1] - 2026-11-05

### Added

- Add a characterization test for the OpenAPI generator CLI entry point.

### Refactoring

- Replace global `isNaN` and `parseInt` with `Number.isNaN` and `Number.parseInt` in shared web-client helpers (Substitute Algorithm).
- Pin the GitHub Pages action to a full commit SHA and install CI dependencies from wheels only (CI supply-chain hardening, not a Fowler refactoring).
- Replace `[` with `[[` in the mutation-test script (Bash correctness fix, not a Fowler refactoring).
- Add a language attribute to the API documentation page and fallback text to the game-page title (accessibility/usability improvement, not a Fowler refactoring).

## [0.1.0] - 2026-11-04

### Baseline

- Mark the project state before the Lab 8 refactoring.

[Unreleased]: https://github.com/ukma-fin-ssdm-2026/vibecoders/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/ukma-fin-ssdm-2026/vibecoders/compare/v0.1.1...v1.0.0
[0.1.1]: https://github.com/ukma-fin-ssdm-2026/vibecoders/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/ukma-fin-ssdm-2026/vibecoders/tree/v0.1.0

## Використання ШІ

Запис у `[1.0.0] → Added` про розширені демо-дані та `scripts/reset_demo_data.py` сформовано за допомогою ШІ та звірено з `src/api/seed.py`, `scripts/reset_demo_data.py` і `src/api/tests/test_reset_demo_data.py` (повний прогін `pytest`: 539 passed, 1 skipped). Увесь код веб-інтерфейсу (`src/api/web/`) написано ШІ-агентом Antigravity (Gemini); його верифіковано автоматичними тестами (`test_web.py`, `test_web_app_js.py`, `test_reliability_frontend.py`) і переглядом у pull request. Роботу сторінок у браузері команда перевіряла вручну.
