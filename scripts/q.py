"""Run one SQL query. Example: python -m scripts.q "SELECT commodity, COUNT(*) FROM raw_prices GROUP BY 1" [db_path]"""
import sys
import pandas as pd
from dq import db

pd.set_option("display.width", 200, "display.max_columns", 30, "display.max_colwidth", 60)
con = db.connect(sys.argv[2] if len(sys.argv) > 2 else None)
print(con.execute(sys.argv[1]).df().to_string(index=False))
