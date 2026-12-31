# Phase 1 milestone 2 | Offline 2025 validation

**Engineering status.** The offline review path is implemented against baseline b294a7afd9dd32e2917572b02e69e7d89c56965f. Phase 1 remains open. A snapshot is evidence for review only. No download, annual data certification, constituent expansion, return calculation or Phase 2 work is included.

## Running a local review

Use the existing Python 3.11 installation from the repository root. No new dependencies are required. The commands below generate an empty plan, then report the absence of files. The initializer uses exclusive creation.

    .venv/Scripts/python -m equityengine.review data/plan2025.json --init
    .venv/Scripts/python -m equityengine.review data/plan2025.json --root data/review2025

Run the second command again with reviewed records in the JSON document and local CSV or single-member CSV ZIP files beside it. The URL fields are metadata only. The command never dereferences them. The original equityengine CLI, normalize(path, symbols), existing snapshot directories and corporate_actions.adjust calculations remain available unchanged in behavior.

## Input contract

Use a UTF-8 JSON object. Keys are strict and repeated JSON fields fail. The generated version 1 bundle contains:

- **pilot** maps the configured 20 labels to unique internal IDs. Initialization assigns P01 through P20 from sorted labels. Keep those assignments in the versioned bundle across revisions. A label identifies a pilot slot. Dated trading symbols belong in history. Reinitializing against a different config cannot preserve historical identity automatically.
- **sessions** contains the 249 distinct ISO dates. Order is immaterial. sessions.py reconstructs all 365 calendar days from the approved [calendar evidence](phase1_2025_validation_plan.md). It distinguishes 247 regular sessions, Budget Saturday February 1, Muhurat October 21, 13 weekday holidays and 103 closed weekend days. Substituted dates, duplicates and closures in the session list fail. The independent index dates are checked by scripts/reconcile_phase1.py against the frozen evidence.
- **as_of** defaults to null for knowledge at each session's end in India. An offset-aware timestamp instead selects a fixed knowledge vintage for the master, including retrospective corrections where applicable. This choice does not convert the event ledger into a point-in-time research feed.
- **sources**, **history** and **events** are arrays described below. Empty arrays are allowed. No row is invented from a missing master or event ledger.

### Source files

sources.py validates each declaration before processing. Supply date, revision (positive integer beginning at 1 within each date), url (HTTP or HTTPS), file (local basename), size (bytes), sha256 (64 lowercase hex characters), supersedes (previous digest or empty), decision and reason. Use selected or rejected for the final revision. Every earlier revision must be superseded. Supply a reason for all decisions except a first selected revision. A correction must explicitly reference its immediate predecessor.

Duplicate digests, competing selections, gaps, broken links and a missing terminal decision stop the review. Identical filenames in different directories must be staged under distinct local names when comparing revisions. The review preserves available bytes using ingestion.preserve under the review root, checks actual size and digest, and records each outcome in source_files. The latest declaration controls coverage. An absent file is missing_archive. Integrity failure, explicit rejection or malformed data is rejected_archive. Earlier bytes never substitute for a missing or rejected correction.

preprocessing.session_rows shares the existing UDiFF checks and adds a one-based parsed data-record ordinal. Review selection includes pilot labels, master aliases and declared ISINs. numeric_bars and validation.validate enforce daily EQ price, volume, ISIN, calendar and duplicate-key checks. Date mismatch, no pilot EQ rows or a failed EQ check rejects the session. The audit tracks non-EQ identities separately. SBIN on June 23 illustrates why an accompanying T0 row must not invalidate the EQ bar. Full source bytes remain available. No legacy fallback is attempted for 2025.

### Security master and coverage

eligibility.py accepts one record per effective and knowledge interval. Required string fields are security_id, symbol, series, isin, state, valid_from, valid_to, known_from, known_to and evidence. Dates are YYYY-MM-DD. Knowledge timestamps require UTC or an explicit offset. Starts are inclusive and ends exclusive. Empty ends are open. An empty known_from cannot support historical use. Evidence must be nonblank. State is active, not_yet_listed, suspended, delisted or documented_no_trade. Represent resumption with a new active interval. Record symbol, ISIN and series transitions as new intervals for the same stable ID when supported. Never overwrite earlier assertions.

Each coverage row has date, security_id, pilot_symbol, archive_status, one status, reason, evidence, symbol, series, expected_isin and nullable source_row. The same stable ID cannot occupy two pilot slots. The decision order is:

1. **missing_archive** or **rejected_archive** takes priority for that session. The reason and evidence columns retain available master context. Closed dates exist only in sessions.
2. **unknown_identity** covers absent knowledge, overlapping intervals, incomplete active identities, ambiguous symbol/series or ISIN assignments, conflicting aliases or inconsistent observed identifiers. Consult the reason and raw records before resolution.
3. **unexpected_observation** indicates a bar contradicting a documented inactive state or the expected series. A matching EQ row takes precedence over a parallel T0 row.
4. **not_yet_listed**, **delisted**, **suspended**, **documented_no_trade** or **other_series** requires affirmative master evidence. Other series means an active listing outside EQ.
5. **observed** requires a consistent EQ match. **expected_but_missing** means a known active EQ listing without a match in an accepted archive. Zero reported volume is an observation. Missing data never establishes suspension.

For an open-date grid the configured 20 by 249 yields 4,980 unique pairs. Counts in manifest.json are mutually exclusive. Inspect them with:

    SELECT status, count(*) FROM coverage GROUP BY status ORDER BY status;
    SELECT date, security_id, count(*) FROM coverage GROUP BY 1,2 HAVING count(*) <> 1;

### Event screening

events.py accepts event_id, security_id, ex_date, subject, source, reviewed (JSON boolean) and child_id (empty when absent). The ledger is retrospective and source-linked. It retains the original subject, classified kind, old_shares, new_shares, treatment and boundary_blocked. All boundaries remain blocked for return use, including unit conversions, until a separate comparability review. No return series is generated.

Recognized bonus A:B means B held and A+B after. Split N for M means M held and N after. Explicit integer face-value subdivision wording is also recognized. Only positive, increasing, unambiguous, individually reviewed share changes without child IDs can qualify. Same-day collisions are withheld. Eligible events require mapped observations before and on or after the ex-date for application. Otherwise they remain eligible but unapplied. Review flags are curator assertions, not independent verification.

The projection joins observed records by date and source_row, converts through the unchanged adjustment engine using internal IDs, and restores original symbols. reviewed_share_units is optional and limited to mapped observations. A row without a factor change does not imply complete event coverage. Dividends, buybacks, unknown actions and both ITC and HUL demergers are excluded from the adjustment call. Neither child is added to pilot membership. The [approved plan](phase1_2025_validation_plan.md) documents unresolved entitlement valuation.

## Snapshots and reproducibility

review.py canonicalizes input arrays and builds a review_only manifest from bundle content, observed file results, config and package source hashes, runtime versions, method and status counts. Different local roots and input order do not alter identity. A change in actual file availability does. Existing storage.publish stages Parquet and a DuckDB copy, publishes by directory rename and checks existing artifact hashes on reuse.

Each snapshot has sessions, source_files, listing_history, event_ledger, coverage, raw_prices and other_series. The latter contains identity and lineage fields for excluded series. Join raw_prices to source_files by actual_sha256 and the source ordinal to the archived CSV. The optional reviewed_share_units table never replaces raw_prices. A rejected file has no accepted price rows. Dates in input ledgers retain ISO text while coverage and price sessions use date values.

## Verification

- Baseline on Python 3.11 passed 35 tests in 2.53 seconds. Ruff lint and format passed.
- The expanded suite passed 53 tests in 14.32 seconds. Ruff lint passed and all 16 Python files passed the format check. The additional 18 cases use explicitly synthetic offline fixtures in temporary directories.
- The full-year test writes 249 synthetic files, then reverses source, event, calendar and history order for a second clean output root. Both runs yielded identical manifest bytes and snapshot IDs, exact equality of every Parquet table and 4,980 distinct observed keys. DuckDB table counts, event treatment, raw values and bonus boundary values were checked. Binary equality of independently built databases is not required.
- Negative cases include count-preserving calendar errors, missing corrected files, broken revision decisions, duplicate content, malformed ZIP/HTML, invalid OHLC, digest and size mismatches, unknown or late knowledge, overlap, symbol/ISIN changes, suspension and resumption, series conflicts, and unsupported or coincident events.
- An offline temporary replay of the three existing June archives retained 60 EQ bars. Without an evidenced dated master these are 60 unknown_identity pairs. The other 4,920 candidates are missing_archive. No absence was promoted to an eligibility assertion.
- The 20 frozen action responses yielded 36 dividend subjects, two demergers, one buyback and one bonus. The hash-checked HDFCBANK response records Bonus 1:1 ex 26 August 2025, mapping one held to two after. Classification is confirmed against that saved record. No real adjustment was authorized by that check. Reproduce the evidence checks with the local files listed in [the inventory](reconciliation_sources.csv).

    .venv/Scripts/python scripts/reconcile_phase1.py
    .venv/Scripts/python -m pytest -q
    .venv/Scripts/ruff check .
    .venv/Scripts/ruff format --check .

## Scope and remaining blockers

The manifest is supplied offline. Retrieval logs, transport retries, access approval, annual file selection and signed provenance are outside this milestone. Dates and decisions supplied by a reviewer require source verification. Freeze each bundle with its code revision and environment. Use a single writer. This pilot has no historical constituent membership feed. No complete 2025 security master or suspension record has been established. All 246 uncollected sessions, eligibility exceptions, event completeness, demerger boundaries and earlier Wipro provider differences remain open. Synthetic success does not certify a historical year. Targeted acquisition, annual acquisition and Phase 2 each require further approval.
