# Phase 1 corporate-action validation

**Assessment ? partial reconciliation.** Three official events across two pilot symbols, seven observed sessions and 28 price comparisons. All prices met the INR 0.005 absolute tolerance. Five volumes matched exactly. Two pre-bonus volumes remain unresolved. Phase 1 remains open.

## Evidence and event ledger

Retrieved on 2026-12-31 according to the workspace clock. The [source inventory](corporate_action_sources.csv) records the actual download URLs and SHA-256 hashes for all 15 files, including the seven daily archives. Original ZIP, PDF and JSON responses are preserved locally under data/ca_validation. No production module, existing snapshot or market observation was edited.

| Pilot symbol | Event and announcement | Ex-date | Record date | Old to total new | Price multiplier | Volume multiplier |
|---|---|---|---|---|---:|---:|
| WIPRO | [Issuer board outcome, 18 Jan 2019](https://archives.nseindia.com/corporate/listcontract1_18012019164011_WIPRO_Outcome_164.pdf), one bonus per three held | [2019-03-06](https://www.nseindia.com/api/corporates-corporateActions?index=equities&symbol=WIPRO&from_date=01-03-2019&to_date=10-03-2019) | 2019-03-07 | 3 to 4 | 3/4 | 4/3 |
| WIPRO | [NSE Clearing 65280, 28 Nov 2024](https://archives.nseindia.com/content/circulars/CMPT65280.pdf), one bonus per one held | [2024-12-03](https://www.nseindia.com/api/corporates-corporateActions?index=equities&symbol=WIPRO&from_date=01-12-2024&to_date=05-12-2024) | 2024-12-03 | 1 to 2 | 1/2 | 2 |
| KOTAKBANK | [NSE Clearing 72103](https://archives.nseindia.com/content/circulars/CMPT72103.pdf), face value INR 5 split to INR 1 | [2026-01-14](https://www.nseindia.com/api/corporates-corporateActions?index=equities&symbol=KOTAKBANK&from_date=12-01-2026&to_date=16-01-2026) | 2026-01-14 | 1 to 5 | 1/5 | 5 |

Ex-date links point to NSE cash equity corporate-action records. The two clearing circulars independently specify share factors 2 and 5 for derivatives adjustments. Their contract provisions are not evidence of historical cash-market trading volume. The 2019 board outcome gives the entitlement. The NSE event record supplies the effective date.

## Method and chronological checks

The [offline replay](../scripts/validate_actions.py) checks source hashes and event subjects, selects NSE EQ rows and calls the existing adjust function. March 2019 predates UDiFF. The replay maps legacy TIMESTAMP, OHLC and TOTTRDQTY from the original NSE CM Bhavcopies. Later sessions use the production UDiFF normalizer. This is an event sample, not a continuous calendar or an audit of all 20 securities.

For each observation use only later ex-dates for that symbol. Multiply each OHLC field by the product F of old shares divided by total new shares. Divide volume by F. A separate exact rational calculation from raw counts and stated entitlements agreed with the resulting float representation on all seven rows. This verifies unit conversion independently of the adjustment code. The provider comparison below tests historical reference agreement separately.

- Before 2019-03-06 Wipro has F = (3/4)(1/2) = 3/8. On March 5 the first bonus alone gives 363.60 x 3/4 = 272.70. The later bonus gives 136.35 on the final share basis. Volume becomes 13,515,990 x 8/3 = 36,042,640.
- On March 6 the first factor drops out even though the record date is March 7. The remaining factor is 1/2 through December 2, 2024. On December 3 it becomes 1.
- Kotak on January 13 gives 2,132.60 / 5 = 426.52 and 2,543,530 x 5 = 12,717,650. January 14 uses unscaled observations.
- Reversing the ledger yielded exactly the same DataFrame. The input frame was identical before and after adjustment. These checks exercise both sides of all three boundaries. No assumption of equal closing prices across the event was made.

## Independent market comparison

Yahoo Finance daily chart responses for [WIPRO.NS](https://query1.finance.yahoo.com/v8/finance/chart/WIPRO.NS?period1=1548979200&period2=1733356800&interval=1d&events=splits) and [KOTAKBANK.NS](https://query1.finance.yahoo.com/v8/finance/chart/KOTAKBANK.NS?period1=1768176000&period2=1768521600&interval=1d&events=splits) supplied quote OHLC and volume. The comparison excludes the dividend-adjusted adjclose series. Yahoo is an external provider whose upstream data may overlap NSE. Its split events represent the two bonuses as share-count changes of 4:3 and 2:1. NSE determines event classification.

Prices are INR per share. Maximum absolute error covers open, high, low and close using unrounded values. A half-paisa tolerance allows small differences in floating-point representation. Volume uses exact equality with no tolerance.

| Symbol and session | Raw close | Engine close | Yahoo close | Max OHLC error | Raw volume | Engine volume | Yahoo volume |
|---|---:|---:|---:|---:|---:|---:|---:|
| WIPRO 2019-03-01 | 375.70 | 140.8875 | 140.887527 | 0.00003968 | 7,036,417 | 18,763,778.6667 | 18,763,773 |
| WIPRO 2019-03-05 | 363.60 | 136.35 | 136.350037 | 0.00003968 | 13,515,990 | 36,042,640 | 36,042,630 |
| WIPRO 2019-03-06 | 277.45 | 138.725 | 138.725006 | 0.00000610 | 21,507,060 | 43,014,120 | 43,014,120 |
| WIPRO 2024-12-02 | 584.55 | 292.275 | 292.274994 | 0.00000610 | 5,597,000 | 11,194,000 | 11,194,000 |
| WIPRO 2024-12-03 | 291.65 | 291.65 | 291.649994 | 0.00001221 | 15,445,286 | 15,445,286 | 15,445,286 |
| KOTAKBANK 2026-01-13 | 2,132.60 | 426.52 | 426.519989 | 0.00001099 | 2,543,530 | 12,717,650 | 12,717,650 |
| KOTAKBANK 2026-01-14 | 421.00 | 421.00 | 421.000000 | 0.00001221 | 10,818,517 | 10,818,517 | 10,818,517 |

## Discrepancies and remaining limitations

1. On March 1 and 5, 2019 the engine exceeds Yahoo by 5 2/3 and 10 share equivalents respectively. Rounding the final exact result to a whole share cannot explain the March 5 gap. Taking floor(raw volume x 1.333333 x 2) reproduces both provider counts. This is a possible precision convention, not a verified description of Yahoo's algorithm. Keep the exact entitlement and seek a second adjusted-volume vendor or documented provider method before closing the discrepancy.
2. The Kotak NSE event API reports INE237A01010. The daily EQ archives show INE237A01028 before and INE237A01036 after the split. The event was matched by symbol, series, date and circular. Verify identifier lineage with the security master before automating identifier joins.
3. The production framework supports increasing splits and bonuses. Dividends, reverse splits, rights, mergers, demergers, cash components, symbol changes and simultaneous same-day actions remain unsupported. This sample cannot establish complete action coverage, historical membership or point-in-time availability.

## Reproduction and decision

From the project root run the following with the frozen files present. A fresh download may differ if a provider revises history. Preserve the old responses and investigate any hash mismatch.

    .venv/Scripts/python scripts/validate_actions.py
    .venv/Scripts/python -m pytest -q
    .venv/Scripts/ruff check .
    .venv/Scripts/ruff format --check .

The separate replay intentionally exits 1 after reporting both exact-volume mismatches. The existing automated suite returned 35 passed in 2.18s. Ruff lint passed and all nine Python files were formatted. A passing unit suite does not override the market-data exceptions. No production change is justified by this evidence. Keep Phase 1 open pending volume reconciliation and identifier verification.
