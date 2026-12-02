"""The rule catalog. Every rule is one row: a population query (what was checked) and a failure query
(which units failed). Adding a rule means adding one row, not changing the runner.

Placeholders like {run_date} are filled from dq.config by the runner.
Unit 'row' rules return row_id as fail_key; other units return a text key such as 'Onion|2024-02-01'."""
import pandas as pd

ALL_ROWS = "SELECT row_id FROM raw_prices"
PLAUS = "report_date BETWEEN DATE '{date_min}' AND DATE '{run_date}'"
KEY = "report_date, market_code, commodity, variety"
SERIES = "PARTITION BY market_code, commodity, variety ORDER BY report_date, row_id"


def _rule(rule_id, family, name, description, severity, failure_sql, fix, exclude, unit="row", population=ALL_ROWS):
    return {
        "rule_id": rule_id, "family": family, "name": name, "description": description,
        "severity": severity, "unit": unit, "population_sql": population, "failure_sql": failure_sql,
        "exclude_from_clean": exclude, "proposed_fix": fix
    }


def row_rule(rule_id, family, name, description, severity, predicate, fix, exclude=True):
    sql = f"SELECT CAST(row_id AS VARCHAR) AS fail_key FROM raw_prices WHERE {predicate}"
    return _rule(rule_id, family, name, description, severity, sql, fix, exclude)


def minority_rule(rule_id, family, name, description, severity, group_col, value_col, fix, exclude=False):
    """Rows whose value_col differs from the most common value for their group_col (ties: alphabetical)."""
    sql = (
        f"SELECT CAST(r.row_id AS VARCHAR) AS fail_key FROM raw_prices r JOIN ("
        f"SELECT {group_col}, {value_col} FROM (SELECT {group_col}, {value_col}, "
        f"ROW_NUMBER() OVER (PARTITION BY {group_col} ORDER BY COUNT(*) DESC, {value_col}) AS rk "
        f"FROM raw_prices WHERE {group_col} IS NOT NULL AND {value_col} IS NOT NULL "
        f"GROUP BY {group_col}, {value_col}) WHERE rk = 1) m ON r.{group_col} = m.{group_col} "
        f"WHERE r.{value_col} IS NOT NULL AND r.{value_col} <> m.{value_col}"
    )
    return _rule(rule_id, family, name, description, severity, sql, fix, exclude)


def window_rule(rule_id, family, name, description, severity, inner, outer_where, fix, exclude=False):
    sql = f"SELECT CAST(row_id AS VARCHAR) AS fail_key FROM ({inner}) t WHERE {outer_where}"
    return _rule(rule_id, family, name, description, severity, sql, fix, exclude)


T01_SQL = (
    f"WITH d AS (SELECT commodity, report_date, COUNT(DISTINCT market_code) AS n_markets, "
    f"date_diff('day', DATE '2000-01-01', report_date) AS day_num FROM raw_prices "
    f"WHERE {PLAUS} AND market_code IS NOT NULL AND commodity IS NOT NULL GROUP BY commodity, report_date), "
    "w AS (SELECT *, AVG(n_markets) OVER (PARTITION BY commodity ORDER BY day_num "
    "RANGE BETWEEN 28 PRECEDING AND 1 PRECEDING) AS trailing_avg, "
    "COUNT(n_markets) OVER (PARTITION BY commodity ORDER BY day_num "
    "RANGE BETWEEN 28 PRECEDING AND 1 PRECEDING) AS n_prior FROM d) "
    "SELECT commodity || '|' || CAST(report_date AS VARCHAR) AS fail_key FROM w "
    "WHERE n_prior >= 14 AND n_markets < 0.5 * trailing_avg"
)

CAL_SQL = (
    "SELECT commodity, d FROM (SELECT commodity, MIN(report_date) AS d0, MAX(report_date) AS d1 "
    f"FROM raw_prices WHERE {PLAUS} AND commodity IS NOT NULL GROUP BY commodity) r, "
    "generate_series(r.d0, r.d1, INTERVAL 1 DAY) AS g(d)"
)

T03_SQL = (
    f"SELECT cal.commodity || '|' || CAST(CAST(cal.d AS DATE) AS VARCHAR) AS fail_key FROM ({CAL_SQL}) cal "
    f"LEFT JOIN (SELECT DISTINCT commodity, report_date FROM raw_prices WHERE {PLAUS}) p "
    "ON p.commodity = cal.commodity AND p.report_date = CAST(cal.d AS DATE) WHERE p.report_date IS NULL"
)

R01_SQL = (
    "SELECT CAST(r.row_id AS VARCHAR) AS fail_key FROM raw_prices r JOIN ("
    "SELECT market_code, MEDIAN(latitude) AS lat_med, MEDIAN(longitude) AS lon_med "
    "FROM raw_prices WHERE market_code IS NOT NULL GROUP BY market_code) m "
    "ON r.market_code = m.market_code "
    "WHERE ABS(r.latitude - m.lat_med) > 0.1 OR ABS(r.longitude - m.lon_med) > 0.1"
)

RULES = [
    # ---- Completeness
    row_rule("C01", "completeness", "Modal price missing", "modal_price is null", "critical",
             "modal_price IS NULL", "Exclude the row; ask the source whether the price was withheld or lost."),
    row_rule("C02", "completeness", "Min or max price missing", "min_price or max_price is null", "minor",
             "min_price IS NULL OR max_price IS NULL", "Keep the row; do not use price-range metrics for it.",
             exclude=False),
    row_rule("C03", "completeness", "Arrivals missing", "arrivals_tonnes is null", "minor",
             "arrivals_tonnes IS NULL", "Keep the row; fall back to an unweighted price average.", exclude=False),
    row_rule("C04", "completeness", "Key field missing", "market_code, commodity or state_name is null",
             "critical", "market_code IS NULL OR commodity IS NULL OR state_name IS NULL",
             "Exclude the row; it cannot be attributed to a market."),
    row_rule("C05", "completeness", "Coordinates missing", "latitude or longitude is null", "minor",
             "latitude IS NULL OR longitude IS NULL", "Keep the row; map visuals will skip it.", exclude=False),
    row_rule("C06", "completeness", "Date unparseable", "report_date could not be parsed", "critical",
             "report_date IS NULL", "Exclude the row; check the raw text in report_date_raw."),
    # ---- Validity
    row_rule("V01", "validity", "Non-positive price", "a price is zero or negative", "critical",
             "modal_price <= 0 OR min_price <= 0 OR max_price <= 0", "Exclude the row."),
    row_rule("V02", "validity", "Min above max", "min_price is greater than max_price", "major",
             "min_price > max_price", "Exclude the row, or swap the values if the source confirms a column mix-up."),
    row_rule("V03", "validity", "Modal outside min-max range",
             "modal price lies more than 1% outside the min-max range", "major",
             "modal_price > 0 AND min_price > 0 AND max_price > 0 AND min_price <= max_price "
             "AND (modal_price < min_price * 0.99 OR modal_price > max_price * 1.01)",
             "Exclude the row; modal price cannot sit outside the traded range."),
    row_rule("V04", "validity", "Implausible price", "modal price above the plausibility ceiling", "major",
             "modal_price > {max_price}", "Exclude the row; check for a unit error such as rupees per kg."),
    row_rule("V05", "validity", "Negative arrivals", "arrivals_tonnes is below zero", "major",
             "arrivals_tonnes < 0", "Exclude the row."),
    row_rule("V06", "validity", "Date in the future", "report_date is after the run date", "major",
             "report_date > DATE '{run_date}'", "Exclude the row; check date parsing and the source clock."),
    row_rule("V07", "validity", "Coordinates outside India",
             "latitude or longitude lies outside the plausibility box", "minor",
             "latitude IS NOT NULL AND longitude IS NOT NULL AND (latitude NOT BETWEEN {lat_min} AND {lat_max} "
             "OR longitude NOT BETWEEN {lon_min} AND {lon_max})", "Keep the row; fix the market's coordinates.",
             exclude=False),
    row_rule("V08", "validity", "Date implausibly old", "report_date is earlier than the earliest plausible date",
             "major", "report_date < DATE '{date_min}'", "Exclude the row."),
    # ---- Uniqueness
    window_rule("U01", "uniqueness", "Duplicate key",
                "extra rows sharing (date, market, commodity, variety)", "major",
                f"SELECT row_id, ROW_NUMBER() OVER (PARTITION BY {KEY} ORDER BY row_id) AS rn FROM raw_prices "
                "WHERE report_date IS NOT NULL AND market_code IS NOT NULL AND commodity IS NOT NULL",
                "rn > 1", "Keep the first row per key; investigate conflicting values.", exclude=True),
    window_rule("U02", "uniqueness", "Exact duplicate",
                "extra rows identical in key and every measure", "minor",
                f"SELECT row_id, ROW_NUMBER() OVER (PARTITION BY {KEY}, min_price, max_price, modal_price, "
                "arrivals_tonnes ORDER BY row_id) AS rn FROM raw_prices "
                "WHERE report_date IS NOT NULL AND market_code IS NOT NULL AND commodity IS NOT NULL",
                "rn > 1", "Drop the repeats (already removed by U01).", exclude=False),
    # ---- Consistency
    minority_rule("K01", "consistency", "State name differs from its code's usual name",
                  "state_name differs from the most common name for that state_code", "major", "state_code",
                  "state_name", "Build a state reference table and map codes to it."),
    minority_rule("K02", "consistency", "Market name differs from its code's usual name",
                  "market_center differs from the most common name for that market_code", "major", "market_code",
                  "market_center", "Build a market reference table; standardise spellings."),
    minority_rule("K03", "consistency", "Market state differs from its usual state",
                  "state_name differs from the most common state for that market_code", "major", "market_code",
                  "state_name", "Confirm the true state and correct the rest."),
    row_rule("K04", "consistency", "Unexpected price unit", "price_unit missing or outside the expected set", "major",
             "price_unit IS NULL OR LOWER(TRIM(price_unit)) NOT IN ({price_units})",
             "Exclude, or convert if the unit is understood."),
    row_rule("K05", "consistency", "Unexpected arrivals unit",
             "arrivals unit missing or outside the expected set", "minor",
             "(arrivals_tonnes IS NOT NULL AND arrivals_unit IS NULL) OR (arrivals_unit IS NOT NULL "
             "AND LOWER(TRIM(arrivals_unit)) NOT IN ({arrival_units}))",
             "Keep the row; convert arrivals using a unit table.", exclude=False),
    _rule("R01", "consistency", "Coordinates differ from the market's usual",
          "latitude or longitude more than 0.1 degrees from the market's median position", "minor", R01_SQL,
          "Keep rows; set one coordinate pair per market in a reference table.", False),
    # ---- Coverage
    _rule("T01", "coverage", "Low market coverage",
          "fewer than half the markets that usually report did so on a commodity-day", "major", T01_SQL,
          "Do not trust daily benchmarks on these days; mark them low-coverage.", False, unit="commodity_day",
          population=(f"SELECT commodity, report_date FROM raw_prices WHERE {PLAUS} AND commodity IS NOT NULL "
                      "GROUP BY commodity, report_date")),
    _rule("T03", "coverage", "Missing calendar day", "a day inside a commodity's date range with no rows at all",
          "minor", T03_SQL, "Report the gap; do not interpolate silently.", False, unit="commodity_day",
          population=CAL_SQL),
    window_rule("T02", "coverage", "Unchanged vs previous report",
                "min, max and modal equal the same series' previous report (possible copy-forward)", "review",
                f"SELECT row_id, modal_price, min_price, max_price, LAG(modal_price) OVER ({SERIES}) AS pm, "
                f"LAG(min_price) OVER ({SERIES}) AS pmin, LAG(max_price) OVER ({SERIES}) AS pmax "
                "FROM raw_prices WHERE report_date IS NOT NULL",
                "modal_price = pm AND min_price = pmin AND max_price = pmax",
                "Review the share per market; a high share suggests stale feeds."),
    # ---- Distribution
    window_rule("D01", "distribution", "Price jump vs previous report",
                "modal price more than tripled or fell below a third of the same series' previous report",
                "review",
                f"SELECT row_id, modal_price, LAG(modal_price) OVER ({SERIES}) AS prev_price FROM raw_prices "
                "WHERE modal_price > 0 AND report_date IS NOT NULL",
                "prev_price > 0 AND (modal_price / prev_price > 3 OR modal_price / prev_price < 1.0 / 3)",
                "Review; real shocks exist, so do not delete without evidence."),
    window_rule("D02", "distribution", "Price far from same-day median",
                "modal price over 4 times or under a quarter of that commodity's median that day (5+ markets)",
                "review",
                "SELECT row_id, modal_price, MEDIAN(modal_price) OVER (PARTITION BY report_date, commodity) "
                "AS day_median, COUNT(*) OVER (PARTITION BY report_date, commodity) AS n FROM raw_prices "
                "WHERE modal_price > 0 AND report_date IS NOT NULL",
                "n >= 5 AND (modal_price > 4 * day_median OR modal_price < 0.25 * day_median)",
                "Review; one market far from all others is usually an entry or unit error."),
]


def rules_frame():
    df = pd.DataFrame(RULES)
    assert df["rule_id"].is_unique, "duplicate rule ids"
    return df


def install_rules(con):
    """Write the catalog into dq_rules (replacing it). Add your own rules by inserting rows afterwards."""
    df = rules_frame()
    con.execute("DELETE FROM dq_rules")
    con.register("rules_tmp", df)
    con.execute("INSERT INTO dq_rules SELECT rule_id, family, name, description, severity, unit, population_sql, "
                "failure_sql, exclude_from_clean, proposed_fix FROM rules_tmp")
    con.unregister("rules_tmp")
    return len(df)
