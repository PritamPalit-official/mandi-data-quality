# Mandi Data-Quality Audit Engine (SQL + DuckDB)

[![Python CI](https://github.com/PritamPalit-official/mandi-data-quality/actions/workflows/ci.yml/badge.svg)](https://github.com/PritamPalit-official/mandi-data-quality/actions/workflows/ci.yml)

> A metadata-driven **27-rule SQL data-quality audit engine** built on DuckDB and verified against an independent Pandas oracle across **26 planted defect types**.

---

## 🎯 The Problem

Agricultural wholesale data (AGMARKNET) contains silent data corruption: unparseable date strings, inverted `min_price > max_price`, mixed price units (`Rs/Piece` vs `Rs/Quintal`), stale copy-forwarded feeds, duplicate keys, and 100× decimal typos that distort average prices by **9%–17%**. Ad-hoc notebook cleaning fixes symptoms once without leaving an auditable trail.

This engine separates **rule definitions** (stored as rows in SQL table `dq_rules`) from the **execution runner**, producing row-level evidence (`dq_row_flags`), ranked impact triage (`v_dq_report`), and a safe downstream view (`clean_prices`).

---

## 🏗️ Architecture

```text
AGMARKNET CSV (or Synthetic Defect Generator)
       │  chunked loader (types only; keeps raw text intact)
       ▼
raw_prices (DuckDB)
       │
       ├── dq_rules (27 rules stored as data: population_sql + failure_sql + severity)
       ▼
dq/runner.py (executes catalog, computes pct_failed & impact_score)
       │
       ├── dq_findings   (1 summary row per rule: checked, failed, %, impact, runtime_s)
       └── dq_row_flags  (exact failing row_ids for row-level evidence)
       │
       ▼
sql/views.sql ──▶ v_dq_report (ranked triage) + clean_prices (safe downstream view)
```

---

## 📋 Rule Catalog (27 Rules Across 6 Families)

| Family | Rules | Examples |
| :--- | :--- | :--- |
| **Completeness** | `C01`–`C06` | Missing modal/min/max prices, missing arrivals, missing key fields, unparseable dates (`report_date_raw` preserved) |
| **Validity** | `V01`–`V08` | Non-positive prices, `min > max`, modal outside `[min, max]` ±1%, price `> 100,000`, negative arrivals, future/implausible dates, coordinates outside India |
| **Uniqueness** | `U01`–`U02` | Duplicate composite keys `(date, market, commodity, variety)` via `ROW_NUMBER()`, exact duplicates |
| **Consistency** | `K01`–`K05`, `R01` | State/market names differing from code's modal value, unexpected price/arrival units, coordinate drift `> 0.1°` from market median |
| **Coverage** | `T01`–`T03` | Low market coverage (`<50%` of 28-day trailing average via `RANGE BETWEEN`), missing calendar days (`generate_series`), stale copy-forward (`LAG()`) |
| **Distribution** | `D01`–`D02` | Sudden `>3×` or `<1/3×` price jumps vs prior report, cross-market outliers (`>4×` or `<0.25×` same-day median) |

---

## 🧪 Verification & Test Strategy (`13 pytest tests`)

Every SQL rule was verified against an **independent Pandas oracle (`tests/oracle.py`)**:
1. **Zero False Positives:** Clean synthetic dataset yields **0 failures across all 27 rules**.
2. **Exact SQL-vs-Oracle Parity:** SQL engine and Pandas oracle produce identical failing `row_id` / key sets across all **27 rules** on defective data (`2,899` rows, `26` planted defect types).
3. **100% Defect Detection:** Every planted defect (`C01`–`D02`) is caught by its target rule.
4. **Typo-Date Isolation:** Verified a `1999-12-31` typo date is isolated to `V08` and does **not** flood missing-day coverage rule `T03`.
5. **Extensibility:** Tested adding custom rule `X01` via a single SQL `INSERT` without modifying runner code.

---

## 📊 Measured Demo Audit Results (`data/demo.duckdb`, 2,899 rows)

Running the engine across `2,899` synthetic rows with `26` planted defect types removed **1.59%–2.35%** of rows via `clean_prices`, cutting mean price distortion cleanly while leaving medians stable:

| Commodity | Rows Before | Rows After | % Removed | Mean Before (Rs/qtl) | Mean After (Rs/qtl) | Median Before | Median After |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Onion** | 974 | 953 | 2.16% | 1,823.46 | **1,658.19** | 1,648.96 | 1,649.02 |
| **Potato** | 979 | 956 | 2.35% | 1,465.55 | **1,326.54** | 1,323.06 | 1,322.62 |
| **Tomato** | 946 | 931 | 1.59% | 2,671.15 | **2,222.98** | 2,199.95 | 2,198.90 |

![DQ Distortion Reduction and Top Failing Rules](images/dq_audit_summary.png)

---

## ⚠️ Limitations
- **Assumptions Encoded:** Thresholds (`MAX_PRICE`, `LAT_BOUNDS`, `LON_BOUNDS`, `SEVERITY_WEIGHTS`) reflect analytical domain judgments documented in [docs/DECISIONS.md](docs/DECISIONS.md).
- **Type Coercion Nulls:** Non-numeric strings coerced to `NULL` during chunked loading are counted under completeness (`C01`–`C03`) rather than a separate parse-failure counter.
- **No Ground Truth:** Passing all 27 rules confirms internal structural consistency, not external physical accuracy.
- **DuckDB Syntax:** Rules use DuckDB-native functions (`MEDIAN()`, `date_diff()`, `generate_series()`).
- **Synthetic Practice Dataset:** Results above reflect the planted-defect synthetic database (`data/demo.duckdb`); raw AGMARKNET CSVs are git-ignored and not redistributed.

---

## 🚀 How to Run

```bash
# 1. Activate environment and run 13 unit & oracle tests
.venv\Scripts\Activate.ps1
python -m pytest -q

# 2. Generate synthetic demo DB with 26 planted defect types and run 27-rule audit
python -m scripts.make_demo
python -m scripts.run_audit data/demo.duckdb 2024-03-30

# 3. Generate before/after impact table and markdown triage report
python -m scripts.make_report data/demo.duckdb
```

---

## 📝 Transparency
Code scaffolding was AI-assisted; rule thresholds, severity weights, dual-oracle verification, and audit conclusions are mine.
