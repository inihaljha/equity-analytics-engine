# EquityEngine

Phase 1 builds reproducible daily NSE cash-market datasets for a configurable pilot of 20 EQ symbols. The eventual question is whether strong relative momentum among Nifty 500 members leads to excess returns the following month after costs. No analytics, signals, backtests or dashboard are implemented. The static pilot cannot answer that question.

## Install and test

From the repository root in PowerShell with Python 3.11 and uv installed, run

    uv venv --python 3.11
    uv pip install -r requirements.txt -c constraints.txt
    .venv/Scripts/python -m pytest -q

Alternatively use Python 3.11 venv and its python -m pip install with the same arguments. The constraints target June 2025 packages.

## Reproduce the pilot

Download daily final CM UDiFF archives from [NSE](https://www.nseindia.com/all-reports). Use authorized local copies and observe applicable data terms. The validation run used this URL pattern with YYYYMMDD replaced by the trading date.

    https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip

Local names for June 19, 20 and 23 of 2025 were 20250619.zip, alternate.zip and 20250623.zip respectively. With these in data, run

    @('date','2025-06-19','2025-06-20','2025-06-23') | Set-Content -Encoding ascii data/pilot.csv
    .venv/Scripts/equityengine --calendar data/pilot.csv data/20250619.zip data/alternate.zip data/20250623.zip

The local smoke test produced 60 rows and zero gaps. All 60 date, symbol, ISIN and OHLCV tuples matched the source files in both storage formats. Reversed input order reused the snapshot. The three dates are an explicit test window. For other periods supply an independent exchange session calendar including special sessions and excluding holidays. The program cannot identify omitted calendar dates.

See [Phase 1 technical audit](reports/phase1-audit.md) for validation evidence and open issues.

## Pipeline

- cli.py orchestrates one complete batch per invocation. Supply all files for the desired window each time. Override --root data or --config config/universe.yaml as needed.
- ingestion.py preserves each input under raw/<SHA256>/<filename> before parsing. Accept UTF-8 CSV or ZIP with one CSV up to 50 MB uncompressed. Structural errors reject the batch. Archived invalid files remain available for diagnosis.
- preprocessing.py checks TradDt, Sgmt CM and Src NSE, then selects configured TckrSymb and SctySrs EQ. Each file must have one trading date and at least one pilot row. OpnPric, HghPric, LwPric and ClsPric become float64 INR prices. TtlTradgVol becomes int64 shares. ISIN and source_sha256 retain identity and lineage.
- validation.py rejects duplicate date/symbol keys, malformed ISIN syntax, unexpected dates, nonpositive or nonfinite prices, inconsistent ranges and invalid volume. Zero volume is retained. Missing calendar/symbol pairs generate warnings and a separate table. No prices are filled. Investigate suspensions, listings and symbol changes manually.
- storage.py stages Parquet tables, a DuckDB copy and manifest.json before publishing under processed/<manifest hash>. Inputs, names, versions, package source hashes and method determine identity. Reuse checks the manifest and file hashes in checksums.json. Treat published folders as immutable. Bump the package version when processing logic changes. Use one writer per root. Preserve the Git revision alongside research results.
- Query market.duckdb with SELECT * FROM raw_prices ORDER BY date, symbol or SELECT * FROM missing_sessions. Matching Parquet files have the same table names. Data and local environments are excluded from Git.

## Optional adjustments

Pass --actions actions.csv with this header

    symbol,ex_date,kind,old_shares,new_shares,source

Use ISO dates, split or bonus, positive integer holdings before and after the event (total shares after, including existing holdings), and an exchange notice URL or document reference. One event per symbol per session. Supply only increasing ratios inside the calendar. The original ledger is archived and corporate_actions records its contents. For each earlier bar multiply OHLC by the product of applicable old/new ratios. Ex-date prices are unchanged for that event. Adjusted volume equals raw volume divided by the cumulative price factor, in fractional share equivalents. Raw volume remains integer in raw_prices. Actions later than the last observed bar for that symbol are rejected. Only runs with a ledger produce adjusted_prices with price_factor.

This method is experimental. Synthetic tests check arithmetic only. Sources and ledger completeness are not authenticated. Verify actual ex-dates, ratios and reference prices independently before research. Dividends, rights, mergers, reverse splits and identifier changes are unsupported. No point-in-time membership or total-return history is provided.
