"""Install the rules, run them all, build the views, print the ranked findings.
Run: python -m scripts.run_audit [db_path] [run_date]"""
import sys
from dq import db, report, rules, runner

con = db.connect(sys.argv[1] if len(sys.argv) > 1 else None)
print("rules installed:", rules.install_rules(con))
run_id = runner.run_all(con, run_date=sys.argv[2] if len(sys.argv) > 2 else None)
db.run_sql_file(con, "sql/views.sql")
t = report.triage(con)
print("run", run_id)
print(t[["rule_id", "name", "severity", "n_failed", "pct_failed", "impact_score"]].to_string(index=False))
