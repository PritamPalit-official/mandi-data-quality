# Data-Quality Triage Memo

**TO:** Head of Analytics (Fictional)  
**FROM:** Pritam Palit  
**DATA:** AGMARKNET Synthetic Demo Dataset (`data/demo.duckdb`, Run `87e7ebe4`, 2,899 rows, 2024-01-01 to 2024-03-31)  

---

### Verdict
**SAFE AFTER EXCLUSIONS** (`clean_prices` view) for downstream price trend and benchmark reporting. Raw `raw_prices` is **NOT SAFE** for direct consumption due to extreme unit/decimal errors inflating mean prices by 9%–17%.

---

### Top Findings (Ranked by Impact Score)

*Note: `impact_score = pct_failed × severity_weight`. Coverage rules (`T01`, `T03`) evaluate commodity-days ($N=269$–$270$) rather than rows ($N=2,899$), so counts and populations must be read alongside percentages.*

1. **`T01` Low market coverage (`major`)** — 2 of 269 commodity-days (0.743%, impact `3.717`), sample keys: `Tomato|2024-02-20;Tomato|2024-03-06`. **Action:** Flag low-coverage days downstream; do not interpolate.
2. **`C01` Modal price missing (`critical`)** — 6 of 2,899 rows (0.207%, impact `2.070`), sample `row_id`: `283;548;1376;1470;2089`. **Action:** Excluded in `clean_prices`.
3. **`U01` Duplicate key (`major`)** — 10 of 2,899 rows (0.345%, impact `1.725`), sample `row_id`: `2912–2916`. **Action:** Excluded extra rows (`rn > 1`) in `clean_prices`.
4. **`V01` Non-positive price (`critical`)** — 5 of 2,899 rows (0.172%, impact `1.725`). **Action:** Excluded in `clean_prices`.
5. **`K01` State name differs from code (`major`)** — 8 of 2,899 rows (0.276%, impact `1.380`). **Action:** Standardize via state reference mapping table.
6. **`V04` Implausible price > ₹100,000 (`major`)** — 4 of 2,899 rows (0.138%, impact `0.690`), sample `row_id`: `716, 1698, 2244, 2359` (e.g., `197,613.23` Rs/qtl for Tomato; `161,892.69` Rs/qtl for Onion). **Action:** Excluded in `clean_prices`.

---

### Effect of Cleaning (`raw_prices` vs. `clean_prices`)

| Commodity | Rows Before | Rows After | % Removed | Mean Before (Rs/qtl) | Mean After (Rs/qtl) | Median Before | Median After |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Onion** | 974 | 953 | 2.16% | 1,823.46 | **1,658.19** | 1,648.96 | 1,649.02 |
| **Potato** | 979 | 956 | 2.35% | 1,465.55 | **1,326.54** | 1,323.06 | 1,322.62 |
| **Tomato** | 946 | 931 | 1.59% | 2,671.15 | **2,222.98** | 2,199.95 | 2,198.90 |

**Key Insight:** Excluding ~2% of corrupted rows (driven primarily by `U01`, `C01`, `V01`–`V04`) reduced arithmetic mean distortion by **9.06% (Onion)**, **9.49% (Potato)**, and **16.78% (Tomato)**, while medians shifted by less than **0.05%**.

---

### Limitations & What This Audit Cannot Establish
- Rules encode explicit domain assumptions (`MAX_PRICE = 100,000`, `LAT_BOUNDS`, `LON_BOUNDS`).
- Strings that fail numeric casting become `NULL` during load and are counted under completeness (`C01`–`C03`) rather than a separate parse-error metric.
- Passing all 27 rules does not prove transaction prices match true physical APMC auction receipts; no external ground truth exists for un-audited feed errors.
- SQL catalog relies on DuckDB-specific syntax (`MEDIAN()`, `date_diff()`, `generate_series()`).

---

### Recommended Next Steps
1. Build canonical reference lookup tables for `state_code` → `state_name` (`K01`) and `market_code` → `market_center` / coordinates (`K02`, `K03`, `R01`).
2. Enforce downstream queries against `clean_prices` rather than `raw_prices`.
3. Schedule automated `run_audit.py` execution after each daily ingestion batch.
