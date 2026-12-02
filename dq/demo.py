"""Synthetic practice data and a defect injector with known ground truth. NOT real data."""
import numpy as np
import pandas as pd
from dq.loader import TABLE_COLUMNS

STATES = {"MH": "Maharashtra", "KA": "Karnataka", "GJ": "Gujarat"}
BASE = {"Onion": 1500.0, "Tomato": 2000.0, "Potato": 1200.0}


def make_clean(seed=0, days=90, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    markets = []
    for si, (code, name) in enumerate(STATES.items()):
        for k in range(4):
            markets.append({
                "state_code": code, "state_name": name, "market_code": f"{code}{k}",
                "market_center": f"{name[:3]} Mandi {k}", "district_name": f"D{k}",
                "district_code": f"{si}{k}", "latitude": 15.0 + si * 3 + k * 0.2,
                "longitude": 74.0 + si * 2 + k * 0.2, "factor": 1 + rng.uniform(-0.08, 0.08)
            })
    rows = []
    for d in pd.date_range(start, periods=days, freq="D"):
        season = 1 + 0.15 * np.sin(2 * np.pi * d.day_of_year / 365)
        for m in markets:
            for commodity, base in BASE.items():
                if rng.random() < 0.10:
                    continue
                price = round(base * season * m["factor"] * (1 + rng.normal(0, 0.02)), 4)
                rows.append({
                    "report_date": d, "report_date_raw": d.strftime("%Y-%m-%d"),
                    "state_name": m["state_name"], "state_code": m["state_code"],
                    "district_name": m["district_name"], "district_code": m["district_code"],
                    "market_center": m["market_center"], "market_code": m["market_code"],
                    "latitude": m["latitude"], "longitude": m["longitude"],
                    "commodity_type": "Vegetables", "commodity": commodity, "variety": "Local",
                    "origin": None, "arrivals_tonnes": round(float(rng.uniform(5, 50)), 1),
                    "arrivals_unit": "Tonnes", "min_price": round(price * 0.9, 4),
                    "max_price": round(price * 1.1, 4), "modal_price": price, "price_unit": "Rs/Quintal"
                })
    df = pd.DataFrame(rows)
    df["origin"] = df["origin"].astype("object")
    df.insert(0, "row_id", range(1, len(df) + 1))
    return df


def inject_defects(df, seed=1):
    """Return (defective_df, planted) where planted maps rule_id to the row_ids (or keys) you deliberately broke."""
    rng = np.random.default_rng(seed)
    df = df.copy()
    planted, used = {}, set()

    def pick(n, where=None):
        pool = [i for i in (df.index[where] if where is not None else df.index) if i not in used]
        chosen = list(rng.choice(pool, n, replace=False))
        used.update(chosen)
        return chosen

    def ids(idx):
        return set(int(df.loc[i, "row_id"]) for i in idx)

    start_days = sorted(df["report_date"].dropna().unique())
    wipe_days = [pd.Timestamp(start_days[40]), pd.Timestamp(start_days[50]), pd.Timestamp(start_days[65])]
    interior = (
        (df["report_date"] > df["report_date"].min() + pd.Timedelta(days=5)) &
        (df["report_date"] < df["report_date"].max() - pd.Timedelta(days=5)) &
        (~df["report_date"].isin(wipe_days))
    )

    i = pick(6, interior); df.loc[i, "modal_price"] = np.nan; planted["C01"] = ids(i)
    i = pick(6, interior); df.loc[i, "min_price"] = np.nan; planted["C02"] = ids(i)
    i = pick(6, interior); df.loc[i, "arrivals_tonnes"] = np.nan; planted["C03"] = ids(i)
    i = pick(4, interior); df.loc[i, "market_code"] = None; planted["C04"] = ids(i)
    i = pick(5, interior); df.loc[i, "latitude"] = np.nan; planted["C05"] = ids(i)

    i = pick(4, interior)
    df.loc[i, "report_date"] = pd.NaT; df.loc[i, "report_date_raw"] = "not a date"; planted["C06"] = ids(i)
    i = pick(5, interior); df.loc[i, "modal_price"] = -1.0; planted["V01"] = ids(i)
    i = pick(5, interior)
    lo, hi = df.loc[i, "min_price"].copy(), df.loc[i, "max_price"].copy()
    df.loc[i, "min_price"], df.loc[i, "max_price"] = hi.values, lo.values; planted["V02"] = ids(i)
    i = pick(5, interior); df.loc[i, "modal_price"] = df.loc[i, "max_price"] * 1.2; planted["V03"] = ids(i)
    i = pick(4, interior)
    for col in ("min_price", "max_price", "modal_price"):
        df.loc[i, col] = df.loc[i, col] * 100
    planted["V04"] = ids(i)
    i = pick(5, interior); df.loc[i, "arrivals_tonnes"] = -5.0; planted["V05"] = ids(i)
    last = df["report_date"].max()
    i = pick(4, df["report_date"] == last)
    df.loc[i, "report_date"] = last + pd.Timedelta(days=1)
    df.loc[i, "report_date_raw"] = (last + pd.Timedelta(days=1)).strftime("%Y-%m-%d"); planted["V06"] = ids(i)
    i = pick(4, interior); df.loc[i, ["latitude", "longitude"]] = 0.0; planted["V07"] = ids(i)
    i = pick(3, interior)
    df.loc[i, "report_date"] = pd.Timestamp("1999-12-31"); df.loc[i, "report_date_raw"] = "1999-12-31"
    planted["V08"] = ids(i)
    i = pick(4, interior); df.loc[i, "price_unit"] = "Rs/Piece"; planted["K04"] = ids(i)
    i = pick(4, interior); df.loc[i, "arrivals_unit"] = "Bags"; planted["K05"] = ids(i)
    i = pick(4, interior)  # x6 spikes (also trip D01 on the next report)
    for col in ("min_price", "max_price", "modal_price"):
        df.loc[i, col] = df.loc[i, col] * 6
    planted["D02"] = ids(i)

    # stale: copy the previous report of the same series onto 5 rows
    series = df.sort_values(["market_code", "commodity", "report_date", "row_id"])
    stale = []
    for _, g in series[interior.reindex(series.index)].groupby(["market_code", "commodity"]):
        stale.append(g.index[10])
        if len(stale) == 5:
            break
    for idx in stale:
        g = df[(df["market_code"] == df.loc[idx, "market_code"]) & (df["commodity"] == df.loc[idx, "commodity"])]
        g = g.sort_values(["report_date", "row_id"])
        prev = g.index[list(g.index).index(idx) - 1]
        df.loc[idx, ["min_price", "max_price", "modal_price"]] = df.loc[
            prev, ["min_price", "max_price", "modal_price"]
        ].values
    used.update(stale); planted["T02"] = ids(stale)

    # group-level breaks
    m1 = df[df["market_code"] == "MH0"].index
    df.loc[m1[:3], "market_center"] = "Maharastra Mandi 0"; planted["K02"] = ids(m1[:3])
    m2 = df[df["market_code"] == "KA1"].index
    df.loc[m2[:3], "state_name"] = "Gujarat"; planted["K03"] = ids(m2[:3])
    m3 = df[df["market_code"] == "GJ2"].index
    df.loc[m3[:3], "latitude"] = df.loc[m3[:3], "latitude"] + 1.0; planted["R01"] = ids(m3[:3])
    m4 = df[df["market_code"] == "GJ3"].index
    df.loc[m4[:5], "state_code"] = "KA"; ids_k01 = ids(m4[:5])

    # duplicates are appended, so they get new row ids
    base = df.dropna(subset=["report_date", "market_code", "commodity"]).sample(10, random_state=seed)
    conflict, exact = base.iloc[:5].copy(), base.iloc[5:].copy()
    conflict["modal_price"] = conflict["modal_price"] * 1.05
    nxt = int(df["row_id"].max()) + 1
    conflict["row_id"] = range(nxt, nxt + 5); exact["row_id"] = range(nxt + 5, nxt + 10)
    df = pd.concat([df, conflict, exact], ignore_index=True)
    planted["U01"] = set(int(x) for x in conflict["row_id"]) | set(int(x) for x in exact["row_id"])
    planted["U02"] = set(int(x) for x in exact["row_id"])

    # coverage: wipe most markets for tomato on two days, and every potato row on a third
    d1, d2, d3 = wipe_days[1], wipe_days[2], wipe_days[0]
    drop = df[
        ((df["report_date"] == d1) | (df["report_date"] == d2)) &
        (df["commodity"] == "Tomato") &
        (~df["market_code"].isin(["MH0", "KA0", "GJ0"]))
    ].index
    drop3 = df[(df["report_date"] == d3) & (df["commodity"] == "Potato")].index
    df = df.drop(list(drop) + list(drop3)).reset_index(drop=True)
    planted["T01"] = {f"Tomato|{d1.date()}", f"Tomato|{d2.date()}"}
    planted["T03"] = {f"Potato|{d3.date()}"}

    remaining = set(int(x) for x in df["row_id"])
    for rule in ("K02", "K03", "R01"):
        planted[rule] = planted[rule] & remaining
    planted["K01"] = (ids_k01 | planted["K03"]) & remaining
    return df, planted


def to_table(df):
    """Cast a DataFrame to the raw_prices column types and order."""
    out = df.copy()
    out["report_date"] = pd.to_datetime(out["report_date"]).dt.date
    for col in [
        "state_name", "state_code", "district_name", "district_code", "market_center", "market_code",
        "commodity_type", "commodity", "variety", "origin", "arrivals_unit", "price_unit", "report_date_raw"
    ]:
        out[col] = out[col].astype("string")
    return out[TABLE_COLUMNS]
