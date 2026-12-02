import os
import duckdb
from dq import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_prices (
    row_id BIGINT, report_date DATE, report_date_raw VARCHAR,
    state_name VARCHAR, state_code VARCHAR, district_name VARCHAR, district_code VARCHAR,
    market_center VARCHAR, market_code VARCHAR, latitude DOUBLE, longitude DOUBLE,
    commodity_type VARCHAR, commodity VARCHAR, variety VARCHAR, origin VARCHAR,
    arrivals_tonnes DOUBLE, arrivals_unit VARCHAR,
    min_price DOUBLE, max_price DOUBLE, modal_price DOUBLE, price_unit VARCHAR);
CREATE TABLE IF NOT EXISTS dq_rules (
    rule_id VARCHAR PRIMARY KEY, family VARCHAR, name VARCHAR, description VARCHAR,
    severity VARCHAR, unit VARCHAR, population_sql VARCHAR, failure_sql VARCHAR,
    exclude_from_clean BOOLEAN, proposed_fix VARCHAR);
CREATE TABLE IF NOT EXISTS dq_runs (run_id VARCHAR, run_ts TIMESTAMP, run_date DATE, rows_audited BIGINT);
CREATE TABLE IF NOT EXISTS dq_findings (
    run_id VARCHAR, rule_id VARCHAR, n_checked BIGINT, n_failed BIGINT, pct_failed DOUBLE,
    impact_score DOUBLE, sample_keys VARCHAR, runtime_s DOUBLE);
CREATE TABLE IF NOT EXISTS dq_row_flags (run_id VARCHAR, rule_id VARCHAR, row_id BIGINT);
"""


def connect(path=None):
    path = path or config.DB_PATH
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    con = duckdb.connect(path)
    for statement in [s.strip() for s in SCHEMA.split(";") if s.strip()]:
        con.execute(statement)
    return con


def run_sql_file(con, path):
    with open(path, encoding="utf-8") as f:
        for statement in [s.strip() for s in f.read().split(";") if s.strip()]:
            con.execute(statement)
