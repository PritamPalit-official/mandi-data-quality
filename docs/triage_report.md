# Data-quality triage report
Run 87e7ebe4 on 2,899 rows.

## T01 Low market coverage (major)
- 2 of 269 checked (0.743%), impact score 3.717
- Sample keys: Tomato|2024-02-20;Tomato|2024-03-06
- Proposed fix: Do not trust daily benchmarks on these days; mark them low-coverage.

## C01 Modal price missing (critical)
- 6 of 2,899 checked (0.207%), impact score 2.07
- Sample keys: 283;548;1376;1470;2089
- Proposed fix: Exclude the row; ask the source whether the price was withheld or lost.

## U01 Duplicate key (major)
- 10 of 2,899 checked (0.345%), impact score 1.725
- Sample keys: 2912;2913;2914;2915;2916
- Proposed fix: Keep the first row per key; investigate conflicting values.

## V01 Non-positive price (critical)
- 5 of 2,899 checked (0.172%), impact score 1.725
- Sample keys: 589;980;1221;2015;2645
- Proposed fix: Exclude the row.

## K01 State name differs from its code's usual name (major)
- 8 of 2,899 checked (0.276%), impact score 1.38
- Sample keys: 15;16;17;32;33
- Proposed fix: Build a state reference table and map codes to it.

## C04 Key field missing (critical)
- 4 of 2,899 checked (0.138%), impact score 1.38
- Sample keys: 522;1125;1173;2485
- Proposed fix: Exclude the row; it cannot be attributed to a market.

## C06 Date unparseable (critical)
- 4 of 2,899 checked (0.138%), impact score 1.38
- Sample keys: 422;909;2016;2623
- Proposed fix: Exclude the row; check the raw text in report_date_raw.

## V02 Min above max (major)
- 5 of 2,899 checked (0.172%), impact score 0.862
- Sample keys: 1078;1337;1747;1770;2174
- Proposed fix: Exclude the row, or swap the values if the source confirms a column mix-up.

## V03 Modal outside min-max range (major)
- 5 of 2,899 checked (0.172%), impact score 0.862
- Sample keys: 1090;1346;1513;1998;2407
- Proposed fix: Exclude the row; modal price cannot sit outside the traded range.

## V05 Negative arrivals (major)
- 5 of 2,899 checked (0.172%), impact score 0.862
- Sample keys: 1465;1469;1667;1891;2672
- Proposed fix: Exclude the row.
