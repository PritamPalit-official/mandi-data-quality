import pytest
from dq import db, demo, loader, rules, runner


@pytest.fixture(scope="module")
def run_date():
    return "2024-03-30"


@pytest.fixture(scope="module")
def clean_run(run_date):
    con = db.connect(":memory:")
    df = demo.make_clean(seed=0, days=90, start="2024-01-01")
    loader.insert_frame(con, demo.to_table(df))
    rules.install_rules(con)
    run_id = runner.run_all(con, run_date=run_date)
    db.run_sql_file(con, "sql/views.sql")
    yield con, run_id
    con.close()


@pytest.fixture(scope="module")
def defective():
    clean = demo.make_clean(seed=0, days=90, start="2024-01-01")
    return demo.inject_defects(clean, seed=1)


@pytest.fixture(scope="module")
def defect_run(defective, run_date):
    con = db.connect(":memory:")
    loader.insert_frame(con, demo.to_table(defective[0]))
    rules.install_rules(con)
    run_id = runner.run_all(con, run_date=run_date)
    db.run_sql_file(con, "sql/views.sql")
    yield con, run_id
    con.close()
