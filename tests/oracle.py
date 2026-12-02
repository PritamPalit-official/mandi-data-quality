"""A second, independent implementation of every rule in pandas. If SQL and pandas disagree, one is wrong."""
import pandas as pd


def _keys(df, mask):
    return set(df.loc[mask.fillna(False), "row_id"].astype(int).astype(str))


def oracle(df, p):
    df = df.copy()
    out = {}
    df["report_date"] = pd.to_datetime(df["report_date"])
    out["C01"] = _keys(df, df["modal_price"].isna())
    out["C02"] = _keys(df, df["min_price"].isna() | df["max_price"].isna())
    out["C03"] = _keys(df, df["arrivals_tonnes"].isna())
    out["C04"] = _keys(df, df["market_code"].isna() | df["commodity"].isna() | df["state_name"].isna())
    out["C05"] = _keys(df, df["latitude"].isna() | df["longitude"].isna())
    out["C06"] = _keys(df, df["report_date"].isna())
    out["V01"] = _keys(df, (df["modal_price"] <= 0) | (df["min_price"] <= 0) | (df["max_price"] <= 0))
    out["V02"] = _keys(df, df["min_price"] > df["max_price"])
    pos = (
        (df["modal_price"] > 0) & (df["min_price"] > 0) &
        (df["max_price"] > 0) & (df["min_price"] <= df["max_price"])
    )
    out["V03"] = _keys(
        df, pos & ((df["modal_price"] < df["min_price"] * 0.99) | (df["modal_price"] > df["max_price"] * 1.01))
    )
    out["V04"] = _keys(df, df["modal_price"] > p["max_price"])
    out["V05"] = _keys(df, df["arrivals_tonnes"] < 0)
    out["V06"] = _keys(df, df["report_date"] > pd.Timestamp(p["run_date"]))
    box = (
        (df["latitude"] < p["lat_min"]) | (df["latitude"] > p["lat_max"]) |
        (df["longitude"] < p["lon_min"]) | (df["longitude"] > p["lon_max"])
    )
    out["V07"] = _keys(df, df["latitude"].notna() & df["longitude"].notna() & box)
    out["V08"] = _keys(df, df["report_date"] < pd.Timestamp(p["date_min"]))
    ok = df["report_date"].notna() & df["market_code"].notna() & df["commodity"].notna()
    d = df[ok].sort_values("row_id")
    key = ["report_date", "market_code", "commodity", "variety"]
    out["U01"] = set(d.loc[d.groupby(key, dropna=False).cumcount() > 0, "row_id"].astype(int).astype(str))
    rn2 = d.groupby(key + ["min_price", "max_price", "modal_price", "arrivals_tonnes"], dropna=False).cumcount()
    out["U02"] = set(d.loc[rn2 > 0, "row_id"].astype(int).astype(str))

    def minority(col, other):
        d2 = df[df[col].notna() & df[other].notna()]
        counts = (
            d2.groupby([col, other]).size().rename("n").reset_index()
            .sort_values([col, "n", other], ascending=[True, False, True])
        )
        usual = df[col].map(counts.drop_duplicates(col).set_index(col)[other])
        return _keys(df, df[other].notna() & usual.notna() & (df[other] != usual))

    out["K01"] = minority("state_code", "state_name")
    out["K02"] = minority("market_code", "market_center")
    out["K03"] = minority("market_code", "state_name")
    pu = df["price_unit"].astype("object")
    out["K04"] = _keys(df, pu.isna() | ~pu.fillna("").str.strip().str.lower().isin(set(p["price_units_list"])))
    au = df["arrivals_unit"].astype("object")
    bad_a = (
        (df["arrivals_tonnes"].notna() & au.isna()) |
        (au.notna() & ~au.fillna("").str.strip().str.lower().isin(set(p["arrival_units_list"])))
    )
    out["K05"] = _keys(df, bad_a)
    med_lat = df.groupby("market_code")["latitude"].transform("median")
    med_lon = df.groupby("market_code")["longitude"].transform("median")
    off = ((df["latitude"] - med_lat).abs() > 0.1) | ((df["longitude"] - med_lon).abs() > 0.1)
    out["R01"] = _keys(df, df["market_code"].notna() & off)

    plausible = (df["report_date"] >= pd.Timestamp(p["date_min"])) & (df["report_date"] <= pd.Timestamp(p["run_date"]))
    dd = df[plausible & df["market_code"].notna() & df["commodity"].notna()]
    daily = dd.groupby(["commodity", "report_date"])["market_code"].nunique().rename("n").reset_index()
    t01 = set()
    for commodity, g2 in daily.groupby("commodity"):
        s = g2.set_index("report_date")["n"].sort_index()
        avg = s.rolling("28D", closed="left").mean()
        cnt = s.rolling("28D", closed="left").count()
        t01 |= {f"{commodity}|{day.date()}" for day in s.index[(cnt >= 14) & (s < 0.5 * avg)]}
    out["T01"] = t01

    t03 = set()
    alld = df[plausible & df["commodity"].notna()]
    for commodity, g2 in alld.groupby("commodity"):
        present = set(g2["report_date"].dt.normalize())
        for day in pd.date_range(g2["report_date"].min(), g2["report_date"].max(), freq="D"):
            if day not in present:
                t03.add(f"{commodity}|{day.date()}")
    out["T03"] = t03

    s_ = df[df["report_date"].notna()].sort_values(["report_date", "row_id"])
    grp = s_.groupby(["market_code", "commodity", "variety"], dropna=False)
    same = (
        (s_["modal_price"] == grp["modal_price"].shift()) &
        (s_["min_price"] == grp["min_price"].shift()) &
        (s_["max_price"] == grp["max_price"].shift())
    )
    out["T02"] = set(s_.loc[same, "row_id"].astype(int).astype(str))

    pr = df[(df["modal_price"] > 0) & df["report_date"].notna()].sort_values(["report_date", "row_id"])
    prev = pr.groupby(["market_code", "commodity", "variety"], dropna=False)["modal_price"].shift()
    ratio = pr["modal_price"] / prev
    out["D01"] = set(pr.loc[(prev > 0) & ((ratio > 3) | (ratio < 1 / 3)), "row_id"].astype(int).astype(str))

    gp = pr.groupby(["report_date", "commodity"])["modal_price"]
    med, n = gp.transform("median"), gp.transform("size")
    out["D02"] = set(
        pr.loc[(n >= 5) & ((pr["modal_price"] > 4 * med) | (pr["modal_price"] < 0.25 * med)), "row_id"]
        .astype(int).astype(str)
    )
    return out
