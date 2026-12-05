# CI: окремий job із MySQL (X2)

Файл `.github/workflows/ci.yml` не входив до архіву, з яким працювала підготовка X2, тож job додається вручну. Скопіюйте його в `jobs:` поруч з основним job на SQLite (основний job лишається головним і не змінюється). Версії `actions/checkout` і `actions/setup-python` узгодьте з тими, що вже є в `ci.yml`.

```yaml
  test-mysql:
    name: Tests on MySQL
    runs-on: ubuntu-latest
    services:
      mysql:
        image: mysql:8.0
        env:
          MYSQL_DATABASE: club_test
          MYSQL_USER: club
          MYSQL_PASSWORD: club-password  # pragma: allowlist secret
          MYSQL_ROOT_PASSWORD: root-password  # pragma: allowlist secret
        ports:
          - 3306:3306
        options: >-
          --health-cmd="mysqladmin ping -h 127.0.0.1 -uroot -proot-password"
          --health-interval=5s
          --health-timeout=5s
          --health-retries=20
    env:
      TEST_DATABASE_URL: mysql+pymysql://club:club-password@127.0.0.1:3306/club_test  # pragma: allowlist secret
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.9"
      - run: python -m pip install --upgrade pip
      - run: pip install -r src/api/requirements.txt
      - run: python -m pytest src/api/tests -q
```

Змінна `TEST_DATABASE_URL` підміняє SQLite у `tests/conftest.py`, тож виконується той самий набір тестів, зокрема `test_concurrency.py` (20 одночасних спроб = 1 успіх і 19 відповідей 409) та `test_mysql_support.py::test_migrations_build_the_models_schema_on_real_mysql`.
