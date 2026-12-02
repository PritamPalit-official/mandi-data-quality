import time
import uuid
from datetime import date, datetime
from dq import config


def _params(run_date):
    def quoted(values):
        return ", ".join("'" + v.lower().replace("'", "''") + "'" for v in values)
    return {
        "run_date": run_date,
        "price_units": quoted(config.PRICE_UNITS_OK),
        "arrival_units": quoted(config.ARRIVAL_UNITS_OK),
        "max_price": config.MAX_PRICE,
        "lat_min": config.LAT_BOUNDS[0],
        "lat_max": config.LAT_BOUNDS[1],
        "lon_min": config.LON_BOUNDS[0],
        "lon_max": config.LON_BOUNDS[1],
        "date_min": config.DATE_MIN
    }


def run_all(con, run_date=None, rule_ids=None):
    """Run every rule in dq_rules, store the findings and the failing row ids, and return the run_id."""
    run_date = str(run_date or date.today())
    params = _params(run_date)
    run_id = uuid.uuid4().hex[:8]
    total_rows = con.execute("SELECT COUNT(*) FROM raw_prices").fetchone()[0]
    con.execute("INSERT INTO dq_runs VALUES (?, ?, ?, ?)", [run_id, datetime.now(), run_date, total_rows])
    rules = con.execute("SELECT * FROM dq_rules ORDER BY rule_id").df()
    weights = config.SEVERITY_WEIGHTS
    for rule in rules.itertuples():
        if rule_ids and rule.rule_id not in rule_ids:
            continue
        started = time.time()
        failure_sql = rule.failure_sql.format(**params)
        population_sql = rule.population_sql.format(**params)
        n_checked = con.execute(f"SELECT COUNT(*) FROM ({population_sql})").fetchone()[0]
        if rule.unit == "row":
            con.execute(
                f"INSERT INTO dq_row_flags SELECT '{run_id}', '{rule.rule_id}', "
                f"CAST(fail_key AS BIGINT) FROM ({failure_sql})"
            )
            n_failed = con.execute(
                "SELECT COUNT(*) FROM dq_row_flags WHERE run_id = ? AND rule_id = ?",
                [run_id, rule.rule_id]
            ).fetchone()[0]
            sample = con.execute(
                "SELECT row_id FROM dq_row_flags WHERE run_id = ? AND rule_id = ? "
                "ORDER BY row_id LIMIT 5", [run_id, rule.rule_id]
            ).fetchall()
        else:
            n_failed = con.execute(f"SELECT COUNT(*) FROM ({failure_sql})").fetchone()[0]
            sample = con.execute(f"SELECT fail_key FROM ({failure_sql}) ORDER BY fail_key LIMIT 5").fetchall()
        sample_keys = ";".join(str(r[0]) for r in sample)
        pct = 100.0 * n_failed / n_checked if n_checked else 0.0
        con.execute(
            "INSERT INTO dq_findings VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                run_id, rule.rule_id, n_checked, n_failed, pct,
                pct * weights.get(rule.severity, 1), sample_keys, round(time.time() - started, 3)
            ]
        )
    return run_id
