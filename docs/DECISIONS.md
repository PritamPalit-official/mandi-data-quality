# Architectural & Data-Quality Decisions Log (DECISIONS.md)

### 1. Audit Scope (`dq/config.py`)
- **Commodities:** `["onion", "tomato", "potato"]` (3 high-volume fresh-produce staples) starting from `2023-01-01`.
- **Rationale:** Auditing a targeted 3-commodity slice keeps local DuckDB queries interactive (sub-second per rule) while exposing the full spectrum of unit, coordinate, coverage, and price-range defects.

### 2. Raw-First Ingestion (`dq/loader.py`)
- **Decision:** Coerce column types (`DATE`, `DOUBLE`, `VARCHAR`) only, keeping `report_date_raw` intact and **never** trimming whitespace, renaming misspelled states/markets, or dropping nulls on load.
- **Rationale:** An audit engine that silently repairs values during ingestion hides upstream pipeline defects from `K01`–`K03`, `C06`, and `U01`.

### 3. Severity Weights (`SEVERITY_WEIGHTS`)
- **Weights:** `{"critical": 10, "major": 5, "minor": 2, "review": 1}`.
- **Rationale:** Missing prices (`C01`), non-positive prices (`V01`), or unparseable dates (`C06`) corrupt every downstream metric (`critical = 10`). Structural errors like inverted min/max or unexpected price units (`V02`, `K04`) carry `major = 5`. Non-blocking metadata gaps (`C05` coordinates, `K05` arrivals unit) carry `minor = 2`. Statistical anomalies that may represent genuine market shocks (`D01`, `D02`, `T02`) carry `review = 1` and are never auto-excluded from `clean_prices`.

### 4. Two Design Bugs Caught & Fixed by Dual-Oracle Testing
1. **Implausible Typo Date Flooding Coverage Rule `T03`:**
   - *Bug:* A single typo date (`1999-12-31`, caught by `V08`) stretched `MIN(report_date)` back by 24 years inside `generate_series()`, causing `T03` (Missing Calendar Day) to falsely flag ~98% of days (~9,000 gaps) as missing.
   - *Fix:* Restricted `T01` and `T03` calendar populations with `PLAUS = "report_date BETWEEN DATE '{date_min}' AND DATE '{run_date}'"`, keeping `1999-12-31` isolated to `V08` and leaving `T03` with exactly `1` true missing day on the defect dataset.
2. **Consistency Rules (`K01`–`K03`) Flagging Whole Groups Instead of Deviants:**
   - *Bug:* Initially checking `COUNT(DISTINCT state_name) > 1` per `state_code` flagged *every* row belonging to that `state_code` (including the 99% valid rows).
   - *Fix:* Rewrote `minority_rule()` using `ROW_NUMBER() OVER (PARTITION BY group_col ORDER BY COUNT(*) DESC, value_col)` to select the modal/dominant spelling (`rk = 1`) and flag only rows whose `value_col <> m.value_col`.
