# Domain Notes: AGMARKNET Mandi Price Data

## 1. What Is a Mandi?
- **APMC Mandis:** State-regulated wholesale agricultural market yards established under Agricultural Produce Market Committee (APMC) Acts across India, where farmers sell produce via commission agents to wholesale buyers.
- **Source System:** AGMARKNET (Agricultural Marketing Information Network), maintained by the Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare, Government of India.

## 2. What Does "Modal Price" Mean?
- **Most-Traded Price (Mode), Not an Average:** Modal price is the single price point at which the highest volume of a commodity traded on a given day, bounded by `min_price` (lowest traded tier) and `max_price` (highest traded tier).
- **Implication for Data Quality:** Modal price must lie within `[min_price, max_price]` (rule `V03`, allowing a 1% rounding tolerance) and cannot be averaged naively across markets without weighting or taking medians.

## 3. Why Arrivals Matter
- **Volume Context:** `arrivals_tonnes` measures daily physical supply entering the mandi yard.
- **Implication for Audits:** Missing arrivals (`C03`) do not invalidate the price observation itself, so rows are kept (`exclude_from_clean = False`) with downstream pipelines falling back to unweighted averages. Negative arrivals (`V05`) are physically impossible and excluded.

## 4. What Causes Missing Days & Coverage Drops?
- **Expected Gaps:** Sundays, state/regional public holidays, mandi closures, and seasonal off-crop periods cause legitimate reporting drops (`T01`, `T03`).
- **Reporting Failures:** Portal sync outages or unparsed date formats (`C06`) also create missing calendar days—which is why coverage rules flag gaps rather than silently interpolating prices.
