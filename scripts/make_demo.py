"""Generate a synthetic DuckDB database with planted defects for Stage 0 / Stage 4 practice.
Run: python -m scripts.make_demo [db_path]"""
import os
import sys
from dq import db, demo, loader

path = sys.argv[1] if len(sys.argv) > 1 else "data/demo.duckdb"
if os.path.exists(path):
    os.remove(path)

con = db.connect(path)
clean = demo.make_clean(seed=0, days=90, start="2024-01-01")
defective, planted = demo.inject_defects(clean, seed=1)
df_table = demo.to_table(defective)
loader.insert_frame(con, df_table)
print(f"created {path} with {len(df_table):,} rows and {len(planted)} planted defect types")
