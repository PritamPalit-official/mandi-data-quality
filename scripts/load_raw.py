"""Stream the big CSV into raw_prices. Run: python -m scripts.load_raw"""
from dq import db, loader

con = db.connect()
n = loader.load_csv(con)
print("loaded", f"{n:,}", "rows into raw_prices")
