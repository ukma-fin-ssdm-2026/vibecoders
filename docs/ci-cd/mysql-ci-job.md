# CI: окремий job із MySQL (X2)

У `.github/workflows/ci.yml` налаштовано job `Tests on MySQL`, який запускає MySQL 8.0 як сервіс, встановлює залежності з `src/api/requirements.txt` і виконує `python -m pytest src/api/tests -q`. Job використовує `TEST_DATABASE_URL=mysql+pymysql://...`; конфігурація тестів підміняє нею SQLite, тому повний набір перевіряється на MySQL. Для pull request цей job запускається, коли зміни зачіпають код або MySQL-конфігурацію; основний CI-job використовує SQLite.

`test_mysql_support.py::test_migrations_build_the_models_schema_on_real_mysql` перевіряє міграції на живій MySQL. Локальний запуск цього тесту потребує налаштованого `TEST_DATABASE_URL`; без нього тест пропускається.
