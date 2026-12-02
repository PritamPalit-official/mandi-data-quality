import os

DB_PATH = os.getenv("DQ_DB", "data/dq.duckdb")
RAW_CSV = os.getenv("RAW_CSV", "data/raw/agmarknet.csv")
CHUNK_ROWS = 500_000

# SCOPE: keep the slice small enough for a laptop (a few million rows).
COMMODITIES = ["onion", "tomato", "potato"]  # case-insensitive; [] means all (large!)
DATE_FROM = "2023-01-01"                     # None means no lower bound
DATE_TO = None

# Expectations the rules test against. Fill them AFTER you have profiled your file.
PRICE_UNITS_OK = ["rs/quintal"]
ARRIVAL_UNITS_OK = ["tonnes", "tonne", "quintal", "quintals"]
MAX_PRICE = 100_000           # Rs per quintal; above this is implausible
LAT_BOUNDS = (6.0, 38.0)      # rough bounding box of India
LON_BOUNDS = (68.0, 98.0)
DATE_MIN = "2000-01-01"       # earlier than this is implausible

# How much each severity matters in the impact score (your judgement: justify it in DECISIONS.md).
SEVERITY_WEIGHTS = {"critical": 10, "major": 5, "minor": 2, "review": 1}

RAW_COLUMNS = [
    "report_date", "state_name", "state_code", "district_name", "district_code",
    "market_center", "market_code", "latitude", "longitude", "commodity_type",
    "commodity", "variety", "origin", "arrivals_tonnes", "arrivals_unit",
    "min_price", "max_price", "modal_price", "price_unit"
]
