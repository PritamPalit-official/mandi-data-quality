def triage(con):
    """Findings with at least one failure, ranked by impact score."""
    df = con.execute("SELECT * FROM v_dq_report").df()
    return df[df["n_failed"] > 0].reset_index(drop=True)


def evidence(con, rule_id, n=5):
    """The raw rows behind a row-level finding, so every claim has evidence."""
    return con.execute(
        "SELECT p.* FROM raw_prices p JOIN dq_row_flags f ON f.row_id = p.row_id "
        "WHERE f.rule_id = ? AND f.run_id = (SELECT run_id FROM v_latest_run) ORDER BY p.row_id LIMIT ?",
        [rule_id, n]
    ).df()


def before_after(con):
    """Per commodity: rows and price statistics before and after the clean view."""
    sql = """
    WITH b AS (SELECT commodity, COUNT(*) AS rows_before, AVG(modal_price) AS mean_before,
                      MEDIAN(modal_price) AS median_before FROM raw_prices GROUP BY commodity),
         a AS (SELECT commodity, COUNT(*) AS rows_after, AVG(modal_price) AS mean_after,
                      MEDIAN(modal_price) AS median_after FROM clean_prices GROUP BY commodity)
    SELECT b.commodity, b.rows_before, a.rows_after,
           ROUND(100.0 * (b.rows_before - a.rows_after) / b.rows_before, 2) AS pct_removed,
           ROUND(b.mean_before, 2) AS mean_before, ROUND(a.mean_after, 2) AS mean_after,
           ROUND(b.median_before, 2) AS median_before, ROUND(a.median_after, 2) AS median_after
    FROM b LEFT JOIN a ON a.commodity = b.commodity ORDER BY b.commodity"""
    return con.execute(sql).df()


def removals_by_rule(con):
    """How many rows each exclusion rule flags (a row can fail several rules)."""
    return con.execute(
        "SELECT f.rule_id, r.name, COUNT(DISTINCT f.row_id) AS rows_flagged FROM dq_row_flags f "
        "JOIN dq_rules r ON r.rule_id = f.rule_id AND r.exclude_from_clean "
        "WHERE f.run_id = (SELECT run_id FROM v_latest_run) GROUP BY f.rule_id, r.name "
        "ORDER BY rows_flagged DESC"
    ).df()


def markdown_report(con, top=10):
    t = triage(con).head(top)
    run = con.execute("SELECT * FROM v_latest_run").df().iloc[0]
    lines = ["# Data-quality triage report", f"Run {run['run_id']} on {run['rows_audited']:,} rows.", ""]
    for r in t.itertuples():
        lines += [
            f"## {r.rule_id} {r.name} ({r.severity})",
            f"- {r.n_failed:,} of {r.n_checked:,} checked ({r.pct_failed}%), impact score {r.impact_score}",
            f"- Sample keys: {r.sample_keys}",
            f"- Proposed fix: {r.proposed_fix}",
            ""
        ]
    return "\n".join(lines)
