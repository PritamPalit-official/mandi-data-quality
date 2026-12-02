CREATE OR REPLACE VIEW v_latest_run AS
SELECT run_id, run_ts, run_date, rows_audited FROM dq_runs ORDER BY run_ts DESC LIMIT 1;

-- Ranked findings for the latest run, with the rule's metadata.
CREATE OR REPLACE VIEW v_dq_report AS
SELECT f.run_id, f.rule_id, r.family, r.name, r.severity, r.unit, f.n_checked, f.n_failed,
       ROUND(f.pct_failed, 3) AS pct_failed, ROUND(f.impact_score, 3) AS impact_score,
       f.sample_keys, r.proposed_fix, f.runtime_s
FROM dq_findings f
JOIN dq_rules r ON r.rule_id = f.rule_id
WHERE f.run_id = (SELECT run_id FROM v_latest_run)
ORDER BY f.impact_score DESC, f.n_failed DESC;

-- Rows to exclude: failed a rule marked exclude_from_clean in the latest run.
CREATE OR REPLACE VIEW v_excluded_rows AS
SELECT DISTINCT fl.row_id
FROM dq_row_flags fl
JOIN dq_rules r ON r.rule_id = fl.rule_id AND r.exclude_from_clean
WHERE fl.run_id = (SELECT run_id FROM v_latest_run);

-- The view downstream users should query instead of raw_prices.
CREATE OR REPLACE VIEW clean_prices AS
SELECT p.* FROM raw_prices p
WHERE p.row_id NOT IN (SELECT row_id FROM v_excluded_rows);
