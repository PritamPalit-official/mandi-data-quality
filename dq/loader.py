import pandas as pd
from dq import config

TABLE_COLUMNS = [
    "row_id", "report_date", "report_date_raw", "state_name", "state_code", "district_name",
    "district_code", "market_center", "market_code", "latitude", "longitude",
    "commodity_type", "commodity", "variety", "origin", "arrivals_tonnes", "arrivals_unit",
    "min_price", "max_price", "modal_price", "price_unit"
]
NUMERIC = ["latitude", "longitude", "arrivals_tonnes", "min_price", "max_price", "modal_price"]
TEXT = [
    "state_name", "state_code", "district_name", "district_code", "market_center", "market_code",
    "commodity_type", "commodity", "variety", "origin", "arrivals_unit", "price_unit"
]


def normalise_chunk(raw, first_row_id):
    """Types only. We audit RAW data, so we never trim, rename or repair values here."""
    df = raw.reindex(columns=config.RAW_COLUMNS).copy()
    if config.COMMODITIES:
        names = df["commodity"].astype("string").str.strip().str.lower()
        df = df[names.isin([c.lower() for c in config.COMMODITIES])]
    df["report_date_raw"] = df["report_date"].astype("string")
    df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce")
    if config.DATE_FROM:
        df = df[df["report_date"].isna() | (df["report_date"] >= pd.Timestamp(config.DATE_FROM))]
    if config.DATE_TO:
        df = df[df["report_date"].isna() | (df["report_date"] <= pd.Timestamp(config.DATE_TO))]
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in TEXT:
        df[col] = df[col].astype("string")
    df["report_date"] = df["report_date"].dt.date
    df.insert(0, "row_id", range(first_row_id, first_row_id + len(df)))
    return df[TABLE_COLUMNS]


def insert_frame(con, df):
    con.register("chunk_tmp", df)
    con.execute("INSERT INTO raw_prices SELECT * FROM chunk_tmp")
    con.unregister("chunk_tmp")


def load_csv(con, path=None, chunk_rows=None):
    """Stream a large CSV into raw_prices in chunks. Returns the number of rows loaded."""
    con.execute("DELETE FROM raw_prices")
    next_id, seen = 1, 0
    for raw in pd.read_csv(path or config.RAW_CSV, chunksize=chunk_rows or config.CHUNK_ROWS, low_memory=False):
        seen += len(raw)
        chunk = normalise_chunk(raw, next_id)
        if len(chunk):
            insert_frame(con, chunk)
        next_id += len(chunk)
        print(f"read {seen:,} rows, kept {next_id - 1:,}", end="\r")
    print()
    return next_id - 1
