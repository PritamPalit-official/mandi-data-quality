"""Write the triage report and print before/after tables. Run: python -m scripts.make_report [db_path]"""
import os
import sys
from dq import db, report

os.makedirs("docs", exist_ok=True)
con = db.connect(sys.argv[1] if len(sys.argv) > 1 else None)
with open("docs/triage_report.md", "w", encoding="utf-8") as f:
    f.write(report.markdown_report(con, top=10))
print(report.before_after(con).to_string(index=False))
print(report.removals_by_rule(con).to_string(index=False))
print("wrote docs/triage_report.md")
