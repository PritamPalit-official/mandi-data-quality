from dq import config, runner
from tests.oracle import oracle


def failures_from_sql(con, run_id):
    """{rule_id: set(fail_keys)} straight from the SQL engine."""
    out = {}
    params = runner._params(str(con.execute("SELECT run_date FROM dq_runs WHERE run_id = ?", [run_id]).fetchone()[0]))
    for rule_id, sql in con.execute("SELECT rule_id, failure_sql FROM dq_rules").fetchall():
        out[rule_id] = {str(r[0]) for r in con.execute(f"SELECT fail_key FROM ({sql.format(**params)})").fetchall()}
    return out


def oracle_params(run_date):
    p = runner._params(run_date)
    p["price_units_list"] = config.PRICE_UNITS_OK
    p["arrival_units_list"] = config.ARRIVAL_UNITS_OK
    return p


def test_clean_data_has_zero_failures_on_every_rule(clean_run):
    con, run_id = clean_run
    bad = con.execute("SELECT rule_id, n_failed FROM dq_findings WHERE run_id = ? AND n_failed > 0", [run_id]).fetchall()
    assert bad == []


def test_sql_rules_match_the_independent_pandas_oracle_exactly(defective, defect_run, run_date):
    con, run_id = defect_run
    sql = failures_from_sql(con, run_id)
    expected = oracle(defective[0], oracle_params(run_date))
    assert set(sql) == set(expected)
    for rule_id in sorted(sql):
        assert sql[rule_id] == expected[rule_id], (
            f"{rule_id}: sql-only {sorted(sql[rule_id] - expected[rule_id])[:5]} "
            f"oracle-only {sorted(expected[rule_id] - sql[rule_id])[:5]}"
        )


def test_every_planted_defect_is_caught(defective, defect_run):
    con, run_id = defect_run
    sql = failures_from_sql(con, run_id)
    for rule_id, planted in defective[1].items():
        keys = {str(k) for k in planted}
        assert keys, f"nothing planted for {rule_id}"
        assert keys <= sql[rule_id], f"{rule_id} missed {sorted(keys - sql[rule_id])[:5]}"


def test_one_typo_date_does_not_flood_the_missing_day_rule(defect_run):
    con, run_id = defect_run
    n = con.execute("SELECT n_failed FROM dq_findings WHERE run_id = ? AND rule_id = 'T03'", [run_id]).fetchone()[0]
    assert n == 1  # the 1999 typo is V08's problem, not 9,000 gaps


def test_findings_table_math(defect_run):
    con, run_id = defect_run
    f = con.execute(
        "SELECT f.*, r.severity FROM dq_findings f JOIN dq_rules r USING (rule_id) WHERE run_id = ?",
        [run_id]
    ).df()
    assert (abs(f["pct_failed"] - 100 * f["n_failed"] / f["n_checked"]) < 1e-9).all()
    assert (abs(f["impact_score"] - f["pct_failed"] * f["severity"].map(config.SEVERITY_WEIGHTS)) < 1e-9).all()
    flags = con.execute("SELECT rule_id, COUNT(*) AS n FROM dq_row_flags WHERE run_id = ? GROUP BY rule_id", [run_id]).df()
    merged = flags.merge(f[["rule_id", "n_failed"]], on="rule_id")
    assert (merged["n"] == merged["n_failed"]).all()
