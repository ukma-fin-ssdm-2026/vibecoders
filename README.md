# 🎲 Організатор Настільних Рольових Ігор (НРІ)

[![CI Test](https://github.com/ukma-fin-ssdm-2026/vibecoders/actions/workflows/ci.yml/badge.svg)](https://github.com/ukma-fin-ssdm-2026/vibecoders/actions/workflows/ci.yml)

Вітаємо у репозиторії команди **VIBECODERS**! 
Цей проєкт розробляється в рамках курсу "Методи розробки програмних систем". 
Наша система дозволяє майстрам організовувати ігри та бронювати кімнати в ігровому клубі, а гравцям — записуватися на сесії через зручний календар.

## Наша команда

Проєкт виконує команда з трьох осіб. Ролі взято з розділу 2 [Командного статуту](./TeamCharter.md#2-ролі-та-відповідальності); документацію ведемо спільно. Ігор Хамаза (@reonor) брав участь лише на старті проєкту, див. примітку в розділі 1 статуту.

| Учасник | GitHub | Напрям | Ролі |
|---|---|---|---|
| Катерина Спис | @katespys2006 | Backend | Backend Lead; Керівник вимог; Керівник архітектури; Супроводжувач репозиторію; Рецензент коду; Стратег тестування |
| Софія Захарук | @Sonafi3 | БД | Керівник моделі даних і загроз; Керівник якості (Quality Lead); Супроводжувач CI; Аналітик безпеки |
| Ірина Голдинська | @iraholdynska | Інтерфейс | Керівник веб-інтерфейсу; Керівник трекера завдань; Керівник простежуваності; Керівник інтеграції (Integration Lead) |

## Поточний стан реалізації

- **REST API** на FastAPI: 27 операцій у згенерованій OpenAPI-специфікації під `/api/v1` (вхід і реєстрація, ігри, запис гравців, кімнати, календар і блокування кімнат, користувачі: профіль, список і блокування акаунтів, завантаження, перегляд і видалення файлів аватарів, сповіщення). У `src/api/routes/` є 28 маршрутних декораторів: `/api/v1/health` має `include_in_schema=False`, тому це єдиний маршрут, який не входить до специфікації. Специфікація: [openapi-generated.yaml](./docs/api/openapi-generated.yaml).
- **Веб-інтерфейс** на `/app/`: 10 сторінок (головна, вхід, реєстрація, список ігор, сторінка гри, створення й редагування гри, календар кімнат, сповіщення, профіль, адміністрування). Це статичні HTML і JavaScript, що звертаються до API. Редагування гри (FR-002) і завантаження аватара (FR-012) доступні й в інтерфейсі; зручність реєстрації та першого запису перевірено на трьох учасниках, див. [usability-test.md](./docs/testing/usability-test.md).
- **Дані** за замовчуванням зберігаються в SQLite (`club.db`, SQLAlchemy), за `DATABASE_URL` можна підключити MySQL. При старті сервер додає демо-кімнати, користувачів і ігри. Рішення задокументовано в [ADR-004](./docs/architecture/decisions/ADR-004.md), [ADR-002](./docs/architecture/decisions/ADR-002.md) і [ADR-006](./docs/architecture/decisions/ADR-006.md).
- **Тести**: D-1 виправлено в PR #246; `test_list_players_forbidden_for_player_who_does_not_run_the_game` перевіряє 403 для гравця, який не веде цю гру. Актуальні результати запуску тестів перевіряйте в CI.
- **SMTP-листи**: надсилаються записаним гравцям після скасування гри або автоматичного скасування ігор, що перетинають період блокування кімнати; вимкнені за замовчуванням і вмикаються змінною `SMTP_ENABLED`. На Render змінні `SMTP_*` потрібно задати в налаштуваннях сервісу.
- **Не реалізовано**: створення нових кімнат (кімнати додає лише `seed.py`; назву й місткість наявної кімнати власник змінює в `admin.html` через `PATCH /api/v1/rooms/{room_id}`); вимір доступності (REL-003); перевірка зручності на групі 8–10 людей (проведено з трьома). Повний перелік обмежень: [progress.md](./docs/code-quality/progress.md), розділ 5.

## Запуск

### Вимоги до середовища

- **Python 3.9 або новіший.** CI працює на Python 3.9. Мутаційне тестування (`mutmut`) потребує Python 3.10+ і ставиться лише там автоматично. Docker-образ збирається на Python 3.13, публікація документації API на Pages працює на 3.12.
- Git і доступ до інтернету для `pip install`.

### Кроки

Усі команди виконуються з кореня репозиторію.

1. Клонуйте репозиторій і створіть віртуальне середовище:

   ```
   git clone https://github.com/ukma-fin-ssdm-2026/vibecoders.git
   cd vibecoders
   python -m venv .venv
   ```

2. Активуйте його:

   ```
   # Linux або macOS
   source .venv/bin/activate

   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   ```

3. Встановіть залежності:

   ```
   python -m pip install --upgrade pip
   pip install -r src/api/requirements.txt
   ```

4. Запустіть сервер:

   ```
   cd src/api
   python main.py
   ```

Сервер стартує на `http://127.0.0.1:3000`:

| Що | Адреса |
|---|---|
| Веб-інтерфейс | `http://127.0.0.1:3000/app/` |
| Swagger UI | `http://127.0.0.1:3000/api-docs` |
| ReDoc | `http://127.0.0.1:3000/redoc` |

У Swagger UI для захищених операцій натисніть Authorize і введіть демо-токен. Щоб слухати не лише localhost, задайте змінну середовища `API_HOST`.

При кожному запуску сервер перезаписує `docs/api/openapi-generated.yaml`. Специфікацію можна згенерувати й окремо: `python generate_openapi.py` (з `src/api`).

### Демо-акаунти

| Роль | Пошта | Пароль | Токен для Swagger UI |
|---|---|---|---|
| Майстер | `master@club.test` | `master-pass-1` | `master-token` |
| Гравець | `player@club.test` | `player-pass-1` | `player-token` |
| Власник клубу | `owner@club.test` | `owner-pass-1` | `owner-token` |

Додаткові демо-акаунти з `src/api/seed.py` мають пароль `demo-pass-1`:

- **Майстри:** `taras@club.test`, `solomiya@club.test`, `bohdan@club.test`.
- **Гравці:** `daryna@club.test`, `maksym@club.test`, `sofiya@club.test`, `nazar@club.test`, `oksana@club.test`, `yaroslav@club.test`, `khrystyna@club.test`, `vlad@club.test`.
- **Заблокований гравець:** `blocked@club.test`.

Це навчальні дані. Нового гравця можна зареєструвати на сторінці `/app/register.html`.

### Скидання демо-даних

- **Локально (SQLite за замовчуванням):** зупиніть сервер і видаліть файл `club.db` (після повторного запуску сервер створить базу заново і засіє демо-дані).
- **З `DATABASE_URL` (наприклад, MySQL):** запустіть скрипт скидання з кореня репозиторію:

```
python scripts/reset_demo_data.py --yes
```

Скрипт очищає всі таблиці даних (окрім `alembic_version`) у порядку зовнішніх ключів і повторно викликає `seed_db()`. Без прапора `--yes` дані не видаляються.

### Змінні середовища

Застосунок сам не читає файл `.env`: [.env.example](./.env.example) лише перелічує змінні, їх треба задати в оточенні.

| Змінна | За замовчуванням | Призначення |
|---|---|---|
| `APP_ENV` | `development` | Режим запуску; `production` вимагає заданої змінної `PASSWORD_SALT` |
| `API_HOST` | `127.0.0.1` | Адреса, на якій слухає `python main.py` |
| `DATABASE_URL` | `sqlite:///club.db` | Адреса бази; файл SQLite лежить у корені репозиторію. Для MySQL: `mysql+pymysql://користувач:пароль@хост:3306/база` |
| `TEST_DATABASE_URL` | тимчасовий SQLite | Лише для тестів: адреса порожньої тестової бази (наприклад, MySQL) |
| `DATA_DIR` | корінь репозиторію | Каталог для `club.db` |
| `PASSWORD_SALT` | небезпечне dev-значення | Сіль для хешування паролів. У development відсутність змінної логується; у production без неї застосунок не стартує. Зберігайте одне значення між перезапусками: зміна солі інвалідує наявні хеші |
| `MASTER_TOKEN`, `PLAYER_TOKEN`, `OWNER_TOKEN` | `master-token`, `player-token`, `owner-token` | Демо-токени |
| `API_CORS_ORIGINS` | `https://ukma-fin-ssdm-2026.github.io` | Дозволені origin для Swagger UI на GitHub Pages, через кому |
| `SMTP_ENABLED` | `false` | Увімкнути надсилання листів після скасування гри або блокування періоду кімнати |
| `SMTP_HOST`, `SMTP_PORT` | порожнє значення, `587` | SMTP-сервер і порт; для порту 587 використовується STARTTLS |
| `SMTP_USER`, `SMTP_PASSWORD` | порожнє значення | Облікові дані SMTP; задаються разом, пароль не журналюється |
| `SMTP_FROM` | порожнє значення | Адреса відправника листів |

Для Render значення `SMTP_*`, зокрема пароль, задаються в environment variables налаштувань сервісу, а не зберігаються в репозиторії. SMTP має бути ввімкнений окремо через `SMTP_ENABLED=true`.

### Запуск у Docker

```
docker build -t vibecoders .
docker run --rm -p 8000:8000 -e PASSWORD_SALT=change-me vibecoders
```

Інтерфейс: `http://localhost:8000/app/`. Контейнер слухає порт із змінної `PORT` (за замовчуванням 8000).

### Запуск на MySQL

SQLite лишається значенням за замовчуванням. Щоб запустити застосунок на MySQL, підніміть локальний сервер (потрібен Docker) і вкажіть адресу бази:

```
docker compose up -d

# Linux або macOS
export DATABASE_URL="mysql+pymysql://club:club-password@127.0.0.1:3306/club"

# Windows (PowerShell)
$env:DATABASE_URL = "mysql+pymysql://club:club-password@127.0.0.1:3306/club"

cd src/api
python main.py
```

При старті Alembic створить таблиці (див. наступний розділ). Облікові дані з `docker-compose.yml` призначені лише для локальної розробки. Запис `mysql://` автоматично замінюється на `mysql+pymysql://`.

Щоб прогнати тести на MySQL, задайте `TEST_DATABASE_URL` на порожню тестову базу (тести очищають її таблиці) і запустіть `python -m pytest`. Основний набір тестів, як і раніше, виконується на SQLite. Окремий job для CI описано в [mysql-ci-job.md](./docs/ci-cd/mysql-ci-job.md).

Безкоштовний тариф Render не надає MySQL: для розгортання потрібен зовнішній сервер БД (умови безкоштовних рівнів у провайдерів слід перевірити окремо). Обмеження підтримки описані в [ADR-006](./docs/architecture/decisions/ADR-006.md).

### Міграції схеми (Alembic)

Схемою БД керує [Alembic](https://alembic.sqlalchemy.org/) (конфігурація: [alembic.ini](./src/api/alembic.ini), ревізії: [src/api/migrations/versions/](./src/api/migrations/versions/)). При старті сервер сам виконує `alembic upgrade head`. Базу, створену раніше без Alembic (наприклад, старий `club.db`), він позначає початковою ревізією `0001` і далі застосовує лише нові ревізії, тож дані зберігаються.

Адреса бази береться зі змінної `DATABASE_URL`, як і в застосунку. Ручні команди (з кореня репозиторію):

```
alembic -c src/api/alembic.ini upgrade head                       # застосувати всі міграції
alembic -c src/api/alembic.ini current                            # поточна ревізія бази
alembic -c src/api/alembic.ini history                            # список ревізій
alembic -c src/api/alembic.ini downgrade -1                       # відкотити одну ревізію
alembic -c src/api/alembic.ini revision --autogenerate -m "опис"  # нова ревізія за змінами в models.py
```

Після `--autogenerate` обов'язково перегляньте згенерований файл: Alembic не бачить перейменувань колонок, а для SQLite змінювати колонки треба пакетними операціями (`op.batch_alter_table`). Кожна зміна `models.py` потребує своєї ревізії; тест `test_migrated_schema_matches_models` падає, якщо ревізії не збігаються з моделями. Не редагуйте ревізії, які вже злито в `main`: додавайте нову.

### Тести та перевірки якості

```
python -m pytest
```

Те саме, що виконує CI (з покриттям, порогом 95% та перевірками стилю й безпеки):

```
python -m black --check src/api
python -m flake8
python -m bandit -x src/api/tests -r src/api
python scripts/check_traceability.py
python -m pytest src/api/tests --cov=src/api --cov-report=term-missing --cov-fail-under=95
```

У `requirements.txt` закріплено `pytest<9`: pytest 9.2 несумісний з `pytest-benchmark`, і тест продуктивності PERF-001 падає.

## Розгортання

API і веб-інтерфейс розгортаються на Render з [Dockerfile](./Dockerfile) за конфігурацією [render.yaml](./render.yaml) (безкоштовний тариф).

- **Адреса розгорнутого API:** https://vibecoders-api.onrender.com (та сама адреса вказана в `servers` у [main.py](./src/api/main.py) і в `openapi-generated.yaml`). Веб-інтерфейс: `/app/`, Swagger UI: `/api-docs`.
- **Swagger UI на GitHub Pages** ([відкрити](https://ukma-fin-ssdm-2026.github.io/vibecoders/)) виконує запити до цього сервера: адреса береться з `servers`, а API дозволяє origin Pages через CORS.
- Безкоштовний тариф Render засинає після 15 хвилин без запитів; перший запит після простою триває близько хвилини. Перед демонстрацією розбудіть сервіс GET-запитом: `curl https://vibecoders-api.onrender.com/api/v1/health`.
- База даних лежить на тимчасовому диску й скидається при перезапуску та новому деплої, після чого відновлюються демо-дані.
- Демо-токени й демо-паролі публічні, розгортання призначене лише для показу. Ризик прийнято і описано в [static-analysis.md](./docs/code-quality/static-analysis.md), розділ 4.

## Артефакти вимог

- [Опис проєкту, міні-ТЗ (Project-Description.md)](./Project-Description.md)
- [Користувацькі історії (user-stories.md)](./docs/requirements/user-stories.md)
- [Функціональні та нефункціональні вимоги (requirements.md)](./docs/requirements/requirements.md)
- [Матриця простежуваності (rtm.md)](./docs/requirements/rtm.md)

## Дизайн і архітектура

- [High level design](./docs/architecture/high-level-design.md)
- [Матриця простежуваності дизайну (traceability-matrix.md)](./docs/architecture/traceability-matrix.md)
- [Модель даних (data-model.md)](./docs/architecture/data-model.md)
- [Модель загроз STRIDE (threat-model.md)](./docs/architecture/threat-model.md)
- [UML-діаграми](./docs/architecture/uml/): [компонентів](./docs/architecture/uml/component-diagram.puml), [розгортання](./docs/architecture/uml/deployment-diagram.puml), [послідовності](./docs/architecture/uml/sequence-diagram.puml), [моделі даних](./docs/architecture/uml/data-model.puml) ([PNG](./docs/architecture/uml/data-model.png))
- Архітектурні рішення: [ADR-001](./docs/architecture/decisions/ADR-001.md), [ADR-002](./docs/architecture/decisions/ADR-002.md), [ADR-003](./docs/architecture/decisions/ADR-003.md), [ADR-004](./docs/architecture/decisions/ADR-004.md), [ADR-005](./docs/architecture/decisions/ADR-005.md), [ADR-006](./docs/architecture/decisions/ADR-006.md)
- Уся тека: [docs/architecture/](./docs/architecture/)

## Документація за лабораторними

| Лаб | Тема | Файли | Відео Loom |
|---|---|---|---|
| 1 | Репозиторій, статут, CI | [TeamCharter.md](./TeamCharter.md), [README.md](./README.md), [Project-Description.md](./Project-Description.md), [ci.yml](./.github/workflows/ci.yml), [deploy-api-docs.yml](./.github/workflows/deploy-api-docs.yml), [.pre-commit-config.yaml](./.pre-commit-config.yaml) | [Labs/Lab01](./Labs/Lab01/) |
| 2 | Вимоги | [user-stories.md](./docs/requirements/user-stories.md), [requirements.md](./docs/requirements/requirements.md), [rtm.md](./docs/requirements/rtm.md) | [Labs/Lab02](./Labs/Lab02/) |
| 3 | Архітектура | [high-level-design.md](./docs/architecture/high-level-design.md), [traceability-matrix.md](./docs/architecture/traceability-matrix.md), [data-model.md](./docs/architecture/data-model.md), [threat-model.md](./docs/architecture/threat-model.md), [uml/](./docs/architecture/uml/), [decisions/](./docs/architecture/decisions/) | [Labs/Lab03](./Labs/Lab03/) |
| 4 | API | [api-design.md](./docs/api/api-design.md), [openapi-generated.yaml](./docs/api/openapi-generated.yaml), [quality-attributes.md](./docs/api/quality-attributes.md), [index.html](./docs/api/index.html), [mocks/users.json](./docs/api/mocks/users.json) | [Labs/Lab04](./Labs/Lab04/) |
| 5 | Якість коду | [review-report.md](./docs/code-quality/review-report.md), [static-analysis.md](./docs/code-quality/static-analysis.md), [progress.md](./docs/code-quality/progress.md) | [Labs/Lab05](./Labs/Lab05/) |
| 6 | Тестування й налагодження | [testing-strategy.md](./docs/testing/testing-strategy.md), [debugging-log.md](./docs/testing/debugging-log.md), [usability-test.md](./docs/testing/usability-test.md), [Веб-інтерфейс](#веб-інтерфейс) | [Labs/Lab06](./Labs/Lab06/) |
| 7 | План тестування й взаємні огляди | [test-plan.md](./docs/validation/test-plan.md), [review-log.md](./docs/validation/review-log.md) | [Labs/Lab07](./Labs/Lab07/) |
| 8 | Рефакторинг і аналіз SonarCloud | [sonarcloud-report.md](./docs/refactoring/sonarcloud-report.md), [CHANGELOG.md](./CHANGELOG.md) | [Labs/Lab08](./Labs/Lab08/) |
| 9 | Надійність | [reliability-report.md](./docs/reliability/reliability-report.md), [scavenger-hunt.md](./docs/reliability/scavenger-hunt.md) | [Labs/Lab09](./Labs/Lab09/) |
| 10 | CI/CD і метрики DORA | [dora-summary.md](./docs/ci-cd/dora-summary.md), [dora-auto.md](./docs/ci-cd/dora-auto.md), [metrics-raw.md](./docs/ci-cd/metrics-raw.md), [bonus-improvement.md](./docs/ci-cd/bonus-improvement.md), [bonus-release-artifact.md](./docs/ci-cd/bonus-release-artifact.md), [mysql-ci-job.md](./docs/ci-cd/mysql-ci-job.md) | [Labs/Lab10](./Labs/Lab10/) |
| 11 | Фінальний захист: есе-рефлексії | [reflection_Holdynska_Iryna.md](./Labs/reflection_Holdynska_Iryna.md), [reflection_Spys_Kateryna.md](./Labs/reflection_Spys_Kateryna.md), [reflection_Zakharuk_Sofiia.md](./Labs/reflection_Zakharuk_Sofiia.md) | виступ наживо на Занятті 11 |
| — | Фактична архітектура (замінює ADR-001 і ADR-003) | [ADR-005.md](./docs/architecture/decisions/ADR-005.md), [ADR-006.md](./docs/architecture/decisions/ADR-006.md) | — |

Усі відео лежать у теці [Labs/](./Labs/) за шаблоном `Labs/LabNN/video_<Прізвище>.txt`.

## Веб-інтерфейс

Інтерфейс доступний за адресою `/app/`; локально після запуску сервера — [http://127.0.0.1:3000/app/](http://127.0.0.1:3000/app/). Це статичні сторінки HTML і JavaScript без фронтенд-фреймворків; клієнт надсилає запити до JSON API під `/api/v1`.

Увесь код веб-інтерфейсу (`src/api/web/`) написано ШІ-агентом Antigravity (Gemini); його верифіковано автоматичними тестами (`test_web.py`, `test_web_app_js.py`, `test_reliability_frontend.py`) і переглядом у pull request. Роботу сторінок у браузері команда перевіряла вручну.

| Файл | Призначення | Ролі, для яких сторінка доступна |
|---|---|---|
| `index.html` | Головна сторінка, навігація, вітання та кількість нових сповіщень після входу | Гість, гравець, майстер, власник клубу |
| `login.html` | Вхід у систему | Гість; після входу показується повідомлення про активну сесію |
| `register.html` | Реєстрація акаунта гравця | Гість; після входу показується повідомлення про активну сесію |
| `games.html` | Перегляд ігор, фільтр за кімнатою, перехід до деталей; створення гри для відповідних ролей | Усі ролі; «Створити гру» — майстер і власник клубу |
| `game.html` | Деталі гри, запис і вихід; кнопка «Редагувати» (FR-002), список гравців і керування грою | Усі можуть переглянути сторінку; запис доступний після входу, керування — майстру гри та власнику клубу |
| `create-game.html` | Форма створення гри; з параметром `?id=<id>` ця сама форма редагує гру (`PATCH /games/{id}`, помилки 403, 409 і 422 показано біля форми; FR-002) | Майстер і власник клубу; гість бачить пропозицію увійти, гравець — повідомлення про відсутність прав |
| `calendar.html` | Перегляд бронювань і блокувань кімнат на вибрану дату | Гравець, майстер, власник клубу через навігацію |
| `notifications.html` | Перегляд сповіщень поточного користувача | Гравець, майстер, власник клубу; гість бачить пропозицію увійти |
| `profile.html` | Перегляд і редагування профілю та контактів; завантаження, перегляд і видалення аватара (PNG, JPEG або WebP до 1 МБ, FR-012) і поле URL аватара | Гравець, майстер, власник клубу; гість бачить пропозицію увійти |
| `admin.html` | Перегляд кімнат, зміна назви й місткості кімнати (MAINT-001), блокування кімнати на період, блокування й розблокування користувачів | Власник клубу; гість бачить пропозицію увійти, інші ролі — повідомлення про обмеження доступу |

### Як перевірити за ролями

На сторінці входу доступні демо-акаунти:

| Роль | Електронна пошта | Пароль |
|---|---|---|
| Майстер | `master@club.test` | `master-pass-1` |
| Гравець | `player@club.test` | `player-pass-1` |
| Власник клубу | `owner@club.test` | `owner-pass-1` |

1. **Гравець:** увійдіть як `player@club.test`, перегляньте ігри, відкрийте деталі гри, запишіться або скасуйте запис; перевірте календар, сповіщення, редагування профілю та завантаження аватара.
2. **Майстер:** увійдіть як `master@club.test`, створіть гру, відредагуйте її (кнопка «Редагувати» на сторінці гри; спроба зайняти зайнятий час покаже помилку 409), перегляньте список гравців власної гри та за потреби видаліть гравця або гру.
3. **Власник клубу:** увійдіть як `owner@club.test`, перегляньте адміністрування, змініть назву чи місткість кімнати, заблокуйте кімнату на період і перевірте календар та сповіщення. У розділі «Користувачі» власник може заблокувати й розблокувати акаунт; заблокований користувач не може увійти.

Роботу інтерфейсу за ролями показано в демонстраційному відео (див. Labs/midterm-presentation.txt).

## Використання ШІ

Структуру цього README, таблиці й тексти розділів «Запуск» і «Розгортання» підготовлено за допомогою Claude. Перевірено: усі відносні посилання вказують на наявні файли; команди запуску, тестів і перевірок якості виконано на поточному коді (Python 3.9 як у CI і 3.12), сервер стартував за тією самою командою, що й Dockerfile; ролі скопійовано з розділу 2 статуту; адресу розгортання взято з `servers` у `main.py`. Для B2 адресу, health check і рекомендацію розбудити сервіс перед демонстрацією оновлено за допомогою ШІ; GET до health endpoint розгорнутого сервісу повернув HTTP 200 06.12.2026. Локальну збірку Docker-образу не перевіряли.

Розділ «Веб-інтерфейс» згенеровано за допомогою Claude і вручну звірено зі сторінками `src/api/web/`; посилання на демонстраційне відео наведено у цьому розділі. Для B6 рядок про кількість API-операцій і статус D-1 оновлено за допомогою ШІ, число звірено з OpenAPI та маршрутами, а статус D-1 — з кодом і тестом доступу до списку гравців. Для S4 статус D-1 і згадки про тести оновлено за допомогою ШІ та звірено з PR #246 і повним запуском pytest від 04.12.2026. Для X4 опис avatar API і кількість операцій звірено зі згенерованою OpenAPI-специфікацією, маршрутами, міграцією та тестами.

Для U7 перелік із 10 сторінок, рядки про редагування гри (FR-002), аватар (FR-012) і форму кімнати (MAINT-001) оновлено за допомогою Claude та звірено з файлами `src/api/web/` (`create-game.html`, `game.html`, `profile.html`, `admin.html`, `app.js`) і з `docs/testing/usability-test.md`. Роботу сторінок у браузері команда перевіряла вручну.

Для S2 таблицю «Наша команда» оновлено за допомогою Claude: троє учасників, ролі звірено з розділом 2 статуту. Для S7 таблицю «Документація за лабораторними» доповнено рядками Лаб 8, 9, 10 і 11 (есе-рефлексії) та ADR-005 у розділі «Дизайн і архітектура»; відносні посилання перевірено скриптом на наявність файлів.

Для X7 перелік додаткових демо-акаунтів (`demo-pass-1`) та інструкцію зі скидання демо-даних (`scripts/reset_demo_data.py --yes`) додано за допомогою ШІ та звірено з `src/api/seed.py` і `scripts/reset_demo_data.py`. Повний прогін S5-fix від 08.12.2026 показав 539 passed, 1 skipped, 0 xfailed, 97% (96.77%) покриття, 1766 інструкцій, 57 не покрито.

Увесь код веб-інтерфейсу (`src/api/web/`) написано ШІ-агентом Antigravity (Gemini); його верифіковано автоматичними тестами (`test_web.py`, `test_web_app_js.py`, `test_reliability_frontend.py`) і переглядом у pull request. Роботу сторінок у браузері команда перевіряла вручну.
