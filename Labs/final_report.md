**Команда:** vibecoders 
**Проєкт:** організатор настільних рольових ігор (НРІ)

## 1. Що зроблено

[Project-Description.md](../Project-Description.md), [user-stories.md](../docs/requirements/user-stories.md) (US-001…US-010), [requirements.md](../docs/requirements/requirements.md) (FR-001…FR-012, 10 NFR). Зв'язок вимог із тестами: [rtm.md](../docs/requirements/rtm.md), перевірка `scripts/check_traceability.py` у CI.

| Історія | Вимоги | Стан |
|---|---|---|
| US-001 запис на гру | FR-003, FR-004, PERF-001 | Зроблено |
| US-002 перевірка й бронювання кімнати | FR-002, FR-006, REL-001, REL-002 | Зроблено |
| US-003 блокування кімнати власником | FR-007 | Зроблено: автоскасування ігор, сповіщення |
| US-004 блокування акаунтів | FR-008, SEC-004 | Зроблено |
| US-005 скасування запису | FR-009 | Зроблено |
| US-006 перегляд ігор і календар | FR-005 | Зроблено |
| US-007 список учасників | FR-010, SEC-002 | Зроблено |
| US-008 видалення гри | FR-002, FR-011 | Зроблено |
| US-009 реєстрація | FR-001, SEC-001, SEC-003 | Зроблено: блокування після 5 невдалих входів |
| US-010 аватар | FR-012 | Зроблено: PNG/JPEG/WebP до 1 МБ |

Понад план реалізовано міграції Alembic, підтримку MySQL ([ADR-006](../docs/architecture/decisions/ADR-006.md)), розширені демо-дані, health check і повтори з відступом.

**Не встигли:**
- **REL-003** (доступність ≥ 99%): залежить від інфраструктури, на рівні API не вимірюється.
- **USAB-001**: перевірено на 3 учасниках (98, 112, 126 с, усі ≤ 180 с) замість запланованих 8–10, тож підтверджено лише частково ([usability-test.md](../docs/testing/usability-test.md)).
- **Створення нових кімнат**: через API можна лише змінити назву й місткість наявної (MAINT-001); нові кімнати додає лише `seed.py`.
- **REL-001** перевірено тестом на 20 потоках, а на розгорнутому сервері не вимірювали.

## 2. Як запустити і перевірити

- **Розгорнуто на Render:** https://vibecoders-api.onrender.com (UI: `/app/`, Swagger: `/api-docs`). Безкоштовний тариф засинає: перед демо виконайте `curl https://vibecoders-api.onrender.com/api/v1/health` і зачекайте близько хвилини. База тимчасова і скидається при перезапуску. Swagger UI: https://ukma-fin-ssdm-2026.github.io/vibecoders/
- **Локально** (Python 3.9+), з кореня репозиторію:

  ```
  python -m venv .venv && source .venv/bin/activate
  pip install -r src/api/requirements.txt
  cd src/api && python main.py        # http://127.0.0.1:3000/app/
  ```

  Docker: `docker build -t vibecoders . && docker run --rm -p 8000:8000 -e PASSWORD_SALT=change-me vibecoders`. MySQL: `docker compose up -d` і `DATABASE_URL` (див. README).
- **Демо-акаунти:**

  | Роль | Пошта | Пароль |
  |---|---|---|
  | Майстер | `master@club.test` | `master-pass-1` |
  | Гравець | `player@club.test` | `player-pass-1` |
  | Власник клубу | `owner@club.test` | `owner-pass-1` |

  Ще 12 акаунтів із паролем `demo-pass-1` перелічено в README. 

## 5. Хто що зробив

Ролі описані в [TeamCharter.md](../TeamCharter.md). 

- **Ірина Голдинська** (@iraholdynska): інтерфейс, один з PR: ([#250](https://github.com/ukma-fin-ssdm-2026/vibecoders/pull/250)). Сторінки сповіщень і профілю ([#188](https://github.com/ukma-fin-ssdm-2026/vibecoders/pull/188)), адміністрування користувачів ([#191](https://github.com/ukma-fin-ssdm-2026/vibecoders/pull/191)), метрики DORA ([#223](https://github.com/ukma-fin-ssdm-2026/vibecoders/pull/223), [#224](https://github.com/ukma-fin-ssdm-2026/vibecoders/pull/224)), coverage gate CI ([#109](https://github.com/ukma-fin-ssdm-2026/vibecoders/pull/109)).


*Звіт складено за допомогою Claude за матеріалами репозиторію. Проглянуто і звірено з реальними даними.*
