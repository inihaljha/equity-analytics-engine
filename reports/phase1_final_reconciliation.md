# EquityEngine Phase 1 final reconciliation

**Decision ? keep Phase 1 open and defer Phase 2.** The sampled Wipro raw volumes are corroborated. Two external adjusted counts remain unexplained. Kotak's three identifiers represent successive split-related identities of the same equity. The January 2026 transition is resolved. Two 2010 trade dates require additional evidence. Only three of 249 planned 2025 sessions are present.

## Wipro volume

The [original evidence inventory](corporate_action_sources.csv) identifies each raw Bhavcopy, announcement, exchange record and Yahoo response. The [additional inventory](reconciliation_sources.csv) includes the two NSE delivery reports, Upstox candles, identifier records, calendar circulars and all 20 event queries with URLs and SHA-256. All observations below are NSE EQ. No BSE volume was combined.

The [2019 announcement](https://archives.nseindia.com/corporate/listcontract1_18012019164011_WIPRO_Outcome_164.pdf) grants one additional share per three held, ex March 6 per the [NSE register](https://www.nseindia.com/api/corporates-corporateActions?index=equities&symbol=WIPRO&from_date=01-03-2019&to_date=10-03-2019). The [2024 clearing circular](https://archives.nseindia.com/content/circulars/CMPT65280.pdf) confirms one per one ex December 3. Before the first ex-date each old share therefore corresponds to (4/3) x 2 = 8/3 final shares. On March 6 only the later factor 2 remains. The comparison uses this fixed December 2024 basis.

| March 2019 | NSE TOTTRDQTY | NSE MTO traded | Exact equivalent | Yahoo | Exact minus Yahoo | Upstox |
|---|---:|---:|---:|---:|---:|---:|
| 01 | 7,036,417 | 7,036,417 | 18,763,778 2/3 | 18,763,773 | 5 2/3 | 14,072,834 |
| 05 | 13,515,990 | 13,515,990 | 36,042,640 | 36,042,630 | 10 | 27,031,980 |
| 06 control | 21,507,060 | not sampled | 43,014,120 | 43,014,120 | 0 | 43,014,120 |

The [March 1](https://archives.nseindia.com/archives/equities/mto/MTO_01032019.DAT) and [March 5](https://archives.nseindia.com/archives/equities/mto/MTO_05032019.DAT) delivery reports corroborate traded quantity in a second NSE publication. Deliverable quantities of 3,313,423 and 7,757,751 are different fields. NSE labels trades by date. Settlement dates March 6 and 7 were excluded from matching. [Yahoo](https://query1.finance.yahoo.com/v8/finance/chart/WIPRO.NS?period1=1548979200&period2=1733356800&interval=1d&events=splits) timestamps are 09:15 IST. [Upstox](https://api.upstox.com/v2/historical-candle/NSE_EQ%7CINE075A01022/day/2019-03-06/2019-03-01) labels each day 00:00 IST. All three dates align in India. These are daily labels, not proof of identical observation cutoffs.

### Tests of competing explanations

- Applying floor to exact adjusted volumes gives 18,763,778 and 36,042,640. Nearest-integer rounding gives 18,763,779 and 36,042,640. Neither pair matches Yahoo. Final rounding cannot explain an integer result off by ten.
- Multiplying by 2.666666 then taking floor yields both Yahoo values. This is compatible with truncating 4/3 to six decimals before doubling. Two observations cannot establish the provider's algorithm, rounding stage or internal factor.
- Dividing Yahoo by 8/3 implies underlying quantities of 7,036,414.875 and 13,515,986.25 before allowing for output rounding. Neither equals the NSE observation. No unadjusted Yahoo input was supplied. Different source data, revisions or intermediate precision remain possible.
- Upstox volume equals twice the NSE count on all three dates. Its March 1 and 5 closes of 141.25 and 136.70 also differ from the exact share-basis closes of 140.8875 and 136.35. Its candles do not document a raw volume field or the adjustment chain. The 2x pattern alone cannot establish which events it applied.

**Disposition for both dates ? unresolved external-provider differences.** Keep raw counts and rational entitlements. Retain the earlier strict replay failure. Seek the provider's archived raw inputs and adjustment policy before assigning a cause. No production defect demonstrated.

## Kotak Mahindra Bank equity

See the [qualified identifier history](security_master_reconciliation.csv). It documents evidence for a single lineage, not a ready-to-use historical trading master.

- [Kotak FY2011 corporate governance disclosure, page 11](https://www.kotak.com/content/dam/Kotak/investor-relation/Financial-Result/Annual-Reports/FY-2011/kotak_mahindra_bank/Corporate_Governance_FY11.pdf#page=11) associates INE237A01010 with NSDL activation on 1998-08-04 and CDSL activation on 1999-02-26. These are depository dates. The first NSE trading date remains unknown.
- The [NSE 2010 event](https://www.nseindia.com/api/corporates-corporateActions?index=equities&symbol=KOTAKBANK&from_date=01-09-2010&to_date=30-09-2010) records INR 10 to 5, ex September 13, record September 14. Kotak dates INE237A01028 from September 15. The September 13 and 15 legacy Bhavcopies have no ISIN field. Do not infer the trade identifier on September 13 or 14 from the price change. Obtain the then-effective exchange security master or ISIN circular before assigning either day.
- [NSE/CML/72216 dated January 8, 2026](https://nsearchives.nseindia.com/content/circulars/CML72216.pdf) specifies INE237A01036 for trades from January 14 following the INR 5 to 1 subdivision. Daily EQ archives confirm INE237A01028 on January 13 and INE237A01036 on January 14. The [2026 action API](https://www.nseindia.com/api/corporates-corporateActions?index=equities&symbol=KOTAKBANK&from_date=12-01-2026&to_date=16-01-2026) carries the historical INE237A01010. That field conflicts with both surrounding observations. Its internal meaning is unknown. The actual split transition is supported independently.

**Recommended joins.** Maintain a stable internal equity identifier and separate effective-dated rows for exchange, symbol, series and ISIN. Use inclusive starts and exclusive ends, with separate fields for ex-date, record date, depository activation, trade validity and publication date. Preserve source evidence and observed values. Require one matching trade interval. Quarantine unknown boundaries, overlaps and conflicting identifiers. Link actions through a reviewed transition, never solely by symbol or the action API ISIN. Keep the original bar unchanged.

## Twelve-month assessment for calendar 2025

The proposed window is January 1 through December 31, entirely within UDiFF. No annual Bhavcopy collection was downloaded.

1. **Calendar verified at index level.** From 261 weekdays subtract 14 listed weekday holidays per [NSE 65587](https://archives.nseindia.com/content/circulars/CMTR65587.pdf), restore [October 21 Muhurat](https://archives.nseindia.com/content/circulars/CMTR70319.pdf) and add [Saturday February 1 Budget trading](https://archives.nseindia.com/content/circulars/CMTR65729.pdf). The resulting 249 dates match the [Upstox Nifty 50 daily series](https://api.upstox.com/v2/historical-candle/NSE_INDEX%7CNifty%2050/day/2025-12-31/2025-01-01) exactly. Exclude mock and settlement-only sessions.
2. **Actual local coverage.** The three archived sessions June 19, 20 and 23 yield 60 valid pilot rows and zero duplicate symbol/date keys. The static grid has 4,980 candidates. The remaining 246 uncollected dates account for all 4,920 unobserved pairs. These are acquisition gaps. The full year's duplicates, gaps and suspensions have not been cleared.
3. **Identity and eligibility.** The [NSE symbol-change file](https://nsearchives.nseindia.com/content/equities/symbolchange.csv) contained 71 records dated 2025 with no exact pilot match on either side. This screen cannot exclude temporary series transfers or suspensions. Before classifying absences, check daily tradable security files, suspension and resumption circulars, ISIN changes and listing eligibility by session. Preserve exceptions and do not interpolate.
4. **Corporate events.** The 20 NSE queries returned 40 EQ records with ex-dates on the calendar. Thirty-six subjects mention dividends. Other events are ITC demerger January 6, HDFCBANK 1:1 bonus August 26, INFY buyback November 14 and HINDUNILVR demerger December 5. Verify each notice and entitlement before using it. Only the bonus fits the current adjustment model. Quarantine affected demerger boundaries, review buyback terms and distinguish price-only history from total return. The API screen is not proof of completeness.
5. **Acquisition and checks.** First test both special sessions and the preceding, effective and following sessions for major events. Resolve schema and identity conflicts before acquiring the remaining daily final archives in monthly batches. Record URL, retrieval time, content digest, revision and session. Check ZIP integrity, expected trade date, series, unique keys, positive finite OHLC, price bounds and integer volume. Flag zero volume, unexplained gaps and duplicate or conflicting revisions. Reconcile against independent records without overwriting originals.
6. **Release criteria.** Account for every candidate as observed or supported by evidence of ineligibility or nontrading. Require no unexplained duplicates or missing sessions, reviewed action boundaries and a second clean build with identical logical rows, gaps and input hashes. Keep a versioned calendar, event ledger, identifier intervals, exception register, code revision and dependency pins.

## Reproduction and scope

Run the [offline reconciliation](../scripts/reconcile_phase1.py) from the repository root with the preserved local data. It verifies 15 existing and 33 new evidence hashes, reports differences and checks the calendar and available pilot rows. Success means the evidence checks ran. It does not certify equality across providers.

    .venv/Scripts/python scripts/reconcile_phase1.py
    .venv/Scripts/python -m pytest -q
    .venv/Scripts/ruff check .
    .venv/Scripts/ruff format --check .

Keep the historical vendor discrepancies as documented exceptions. Do not begin Phase 2 until annual coverage, eligibility and corporate-action handling are validated for the intended sample.
