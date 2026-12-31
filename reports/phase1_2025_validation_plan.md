# Phase 1 proposal for validating 2025 NSE daily data

**Status: review requested.** Baseline [8d49340](https://github.com/inihaljha/equity-analytics-engine/commit/8d4934012e866c71d90b579560d70f1208a48916) on main. Scope is the 20 configured securities, NSE capital market, end of day, 1 January through 31 December 2025 in Asia/Kolkata. No bulk acquisition, implementation, portfolio research or expansion of the universe is authorized by this document.

## Decision requested

Approve a raw-data validation track and a separate assessment of whether prices can be compared across each event. A valid bar can still be unsuitable for a return calculation. Retain a complete raw snapshot even when an event blocks adjusted history. Require review of a small boundary sample before authorizing an annual download. Keep Phase 1 open.

| Control | Baseline evidence | Required outcome |
|---|---|---|
| Sessions | 249 dates agree with the independent index calendar | Exactly one selected final archive per date |
| Pilot | 20 fixed EQ symbols, 4,980 candidate pairs | An evidenced status for every pair, with no silent exclusions |
| Available data | 19, 20 and 23 June, 60 accepted bars, zero duplicate keys | Resolve 246 uncollected sessions and 4,920 unobserved pairs |
| Events | 40 EQ records in 20 archived NSE responses | Reconcile each occurrence and any additions or corrections against primary evidence |

These counts were reproduced with scripts/reconcile_phase1.py. The 4,920 pairs measure acquisition coverage. They cannot yet be classified as absent exchange observations. The [prior reconciliation](phase1_final_reconciliation.md), [source inventory](reconciliation_sources.csv), [audit](phase1-audit.md) and [action study](corporate_action_validation.md) remain the evidence baseline.

## 1. Architecture and changes proposed

Python 3.11, pinned packages, Pandas, PyArrow and DuckDB already cover the scope. Keep the existing command usable with local files. Add a reviewed manifest as an optional input to the batch path. No database server or second ingestion pipeline is needed.

| Existing interface | Reuse | Gap and smallest proposed extension |
|---|---|---|
| ingestion.preserve, table, require | Exclusive byte archive, digest directory, strict CSV widths, single CSV ZIP member and size limit | Add a separate retrieval log and validation of requested date against actual contents. Keep rejected bytes with their status. |
| preprocessing.universe, dates, normalize | Configured 1?20 EQ symbols, strict ISO dates, single NSE CM day, UDiFF fields and integer volume | Resolve valid aliases before filtering. Audit excluded series and unmatched identities. Source digest currently comes from the archive directory name, so call normalize only on preserved paths. |
| validation.validate | Calendar checks, duplicate date/symbol rejection, ISIN syntax, finite positive OHLC bounds, nonnegative volume and grid difference | Retain its static gap report. Classify gaps using dated eligibility and separately check stable identity keys. A syntactically valid ISIN can still be wrong. |
| corporate_actions.adjust | Earlier OHLC multiplied by old/total new shares, inverse volume, strict ex-date boundary, one increasing split or bonus per symbol/day | Keep this contract. Route only verified supported rows to it. Do not pass the entire event inventory or silently label a partially adjusted series complete. |
| cli.build and main | Preserve inputs, sort files, build a complete batch, log gaps and assemble the manifest | Add an opt-in annual review mode that reconciles planned dates to selected inputs, distinguishes a missing file from missing rows and prevents a warning-only batch from being marked accepted. |
| storage.publish and checksums | Staged directory rename, portable DuckDB copy, matching Parquet, manifest-derived identity and checksum verification | Publish new evidence and status tables via the same writer with explicit schemas, including empty tables. Keep old outputs unchanged. |

The CLI deduplicates identical archived paths. A renamed duplicate or two revisions can still reach validation. Detect competing daily files before concatenation, even if their filtered rows are disjoint. The existing no-pilot-row failure should remain an investigation trigger. Recover the unfiltered listing evidence separately, never synthesize an empty price day.

The two scripts are offline evidence checks. The legacy reader in scripts/validate_actions.py handles a few 2019 records only. The hard-coded calendar and filenames in scripts/reconcile_phase1.py are useful controls but do not select annual revisions. Promote reviewed dates and source selections to versioned data. Retain the scripts as independent regression checks. The strict historical replay has two known Wipro volume mismatches, separate from the 35 passing unit cases.

## 2. Demerger evidence and treatment

Use the definitive board scheme announcements below as dated disclosures. Keep the scheme effective date, ex-date, record date, share allotment, listing and subsequent series transfer distinct. The trading boundaries in this task are 6 January and 5 December.

### ITC and ITC Hotels

- ITC announced board approval of the scheme on [14 August 2023](https://itcportal.com/content/dam/itc-corporate/open-pdfs/investor/proposed-demerger-of-hotels-business/lodr-14aug23c.pdf). The scheme took effect on **1 January 2025** per [ITC's shareholder guidance](https://nsearchives.nseindia.com/corporate/ITC_27012025211253_SE_COA_.pdf). The [18 December 2024 notice](https://itcportal.com/content/dam/itc-corporate/pdfs/2024/lodr-18dec24.pdf) set the record date for **6 January 2025**. The archived NSE ITC event record confirms the same ex-date. [NSE Indices](https://nsearchives.nseindia.com/web/sites/default/files/2024-12/ind_prs30122024.pdf) describes the special pre-open and index placeholder.
- Parent ITC, INE154A01025, continues. Eligible holders receive **one ITC Hotels share per ten ITC shares**. The [BSE-hosted scheme disclosure](https://www.bseindia.com/xml-data/corpfiling/AttachHis/cd6cc39f-c7ae-4992-a507-cf03c161331c.pdf#page=6) specifies aggregation and trustee disposal of fractional entitlements. Do not assume tradable fractions or immediate cash.
- [NSE admitted ITCHOTELS, INE379A01028, on 29 January 2025 in BE](https://nsearchives.nseindia.com/web/sites/default/files/2025-01/PR_list_27012025.pdf). [NSE 66367](https://nsearchives.nseindia.com/content/circulars/CML66367.pdf) moves it to EQ on **11 February**. An EQ-only search misses the initial trading interval. DUMMYITC is an index convention and cannot supply a traded bar.

### Hindustan Unilever and Kwality Wall's (India)

- [HUL announced board approval on 22 January 2025](https://www.hul.co.in/files/approval-for-demerger-of-ice-cream-business.pdf). The [issuer FAQ](https://www.hul.co.in/files/faqs-on-the-allotment-of-shares-of-kwality-walls-india-limited.pdf) records scheme effectiveness on **1 December 2025** and the **5 December 2025** record date. The archived NSE HINDUNILVR record confirms 5 December as ex-date. [NSE 71508](https://nsearchives.nseindia.com/content/circulars/CMTR71508.pdf) schedules special price discovery that day.
- Parent HINDUNILVR, INE030A01027, continues. Eligible holders receive **one KWIL share per HUL share** under the [BSE-hosted scheme document](https://www.bseindia.com/xml-data/corpfiling/AttachHis/af309193-ba80-4e4b-94d0-78975561bddf.pdf#page=24).
- [KWIL's listing announcement](https://nsearchives.nseindia.com/corporate/KWIL_16022026115750_SEIntimationPressRelease_signed.pdf) identifies INE2KCE01013 and listing on **16 February 2026**. [NSE 72828](https://nsearchives.nseindia.com/content/circulars/CML72828.pdf) gives the BE to EQ change on **2 March 2026**. These later facts can be used to audit chronology. No KWIL market close was available in 2025.

Both parent identifiers match the three archived June EQ files. Check the adjacent event sessions before certifying continuity. The child securities are linked evidence only, outside the 20-name denominator.

### Price, volume and later research

1. Retain both parents' observed OHLCV unchanged. A distribution of a different security does not multiply the number of parent shares. Apply no reciprocal scaling to parent volume. Keep child volume separate from the first actual trading day. Never create a price or volume before listing.
2. A parent-only close change across the ex-date omits the distributed interest and may look like a loss. The share ratio specifies units, not value. Neither tax cost allocation, the full overnight price gap, nor a future listing close establishes the contemporaneous distribution value. Keep scheme notices and exchange price-discovery data distinct.
3. Mark a window unavailable for comparable shareholder returns when start < ex-date <= end and distribution treatment is unresolved. For any later momentum calculation, assess the actual measurement endpoints after any skip period. Exclude and disclose affected rankings rather than scoring a mechanical drop. Windows entirely after the boundary can describe the new parent, subject to ordinary data checks. They do not represent a holder's combined position.
4. If a shareholder-return series is later authorized, carry the parent plus an entitlement receivable, replace it with allotted securities and documented fractional proceeds, and value each only using evidence available at that time. Prevent double counting. Until a reviewed valuation policy and independent reconciliation exist, publish a boundary flag and no inferred factor. A missing valuation is not zero.
5. Triage all 40 screened rows. The 36 dividend subjects require explicit cash-flow policy for total returns. Verify HDFCBANK's 26 August 1:1 bonus before passing old=1 and total new=2. Review the INFY 14 November buyback terms separately. Do not assume universal participation. The remaining two rows are these demergers. Retain unsupported events in the ledger even when omitted from the adjustment input.

## 3. Proposed data contracts and point-in-time eligibility

Add versioned inputs and derived tables beside raw_prices, adjusted_prices, corporate_actions and missing_sessions. Use DATE for exchange days, timezone-aware UTC timestamps for evidence, strings for identifiers and integers for numerator and denominator. Store the applicable local timezone with the calendar.

| Relation and key | Essential fields and rules |
|---|---|
| sessions (exchange, segment, date) | Trading status, session type, notice ID, publication time, evidence hash and revision. Keep closures for audit and export open dates only to the existing calendar reader. |
| source_files (source_id, revision) | Requested date, exact URL, retrieved_at, HTTP status, original name, byte length, SHA-256, archived relative path, member name, schema version, actual trade date, acceptance state, superseded digest and reason. |
| security and listing_history | Stable issuer_id and security_id. Separate child IDs. Map exchange, segment, symbol, series, ISIN and exchange instrument ID over valid_from inclusive to valid_to exclusive, with known_from, known_to, evidence and review state. |
| trading_status (listing_id, interval, revision) | Admission, suspension, resumption, series transfer, last tradable date, delisting and evidence. Keep effective and knowledge intervals distinct. |
| universe_membership (universe_id, security_id, interval, revision) | Pilot selection or future index membership, announcement and effective times, source and revision. Keep index participation separate from exchange tradability. |
| event_ledger (event_id, revision) | Parent and child IDs, type, announcement, effective, ex, record, allotment and listing dates, entitlement units, fractional policy, evidence IDs, verified status and allowed treatment. Project supported actions to the existing ledger format only. |
| observation_map and coverage | Attach source hash and record ordinal to the stable listing identity. One status per pilot security and session with reason, observed key, expected series, evidence, review owner and resolution. Retain original symbol and ISIN. |
| comparability (security_id, event_id, basis) | Boundary date, blocked measure, policy version, valuation availability and release evidence. Do not hide unreviewed events behind a default factor of one. |

For each date, select records effective for that date and known by the chosen cutoff. Store later corrections as new versions. A retrospective corrected view must be distinguishable from an as-known view. Unknown publication times cannot establish historical knowledge. Require exactly one matching listing interval and consistent observed ISIN. Quarantine ambiguous overlaps, reused symbols and identity conflicts. Apply the same duplicate check after mapping aliases to security IDs.

**Evidence collection.** Start with [NSE securities and changes](https://www.nseindia.com/market-data/securities-available-for-trading), dated daily security masters, and [exchange circulars](https://www.nseindia.com/resources/exchange-communication-circulars). Obtain an opening status effective before the first session plus all in-year admission, delisting, suspension, resumption, ISIN and series changes. Record the last tradable session separately from administrative delisting. Check circulars for series conditions on resumption, as illustrated by [NSE 66806](https://nsearchives.nseindia.com/content/circulars/CML66806.pdf), an example outside this pilot.

The frozen [symbol-change list](https://nsearchives.nseindia.com/content/equities/symbolchange.csv) showed no pilot matches in the 71 screened 2025 entries. That does not prove uninterrupted eligibility. The [Kotak history](security_master_reconciliation.csv) supports INE237A01028 for 2025 and [NSE 72216](https://nsearchives.nseindia.com/content/circulars/CML72216.pdf) establishes the next identifier from 14 January 2026. Do not project it backward or trust the stale action API field. The two unresolved 2010 dates stay outside scope.

**Classification order.** Exclude closures from the grid. Retain each open-date candidate. Mark the archive status separately from security status. Distinguish uncollected or rejected file, unknown identity, not yet listed, delisted, suspended, other series, expected and observed, documented no trade, expected but missing, and unexpected observation. Review any bar conflicting with an exclusion. Zero reported volume is an observation requiring review. Absence alone never proves suspension. Reconcile mutually exclusive final statuses to 4,980 and report the eligible denominator separately.

The fixed pilot tests engineering only. Future constituent studies must ingest historical entry and exit announcements, retain securities that later disappeared, and use each rebalance's information cutoff. Do not backfill today's constituents, discard short histories silently or replace ineligible names with survivors.

## 4. Acquisition and replay design

1. Freeze the calendar under review. [NSE 65587](https://archives.nseindia.com/content/circulars/CMTR65587.pdf) lists 14 weekday holidays. From 261 weekdays subtract 14, restore [21 October Muhurat](https://archives.nseindia.com/content/circulars/CMTR70319.pdf) and add [1 February Budget Saturday](https://archives.nseindia.com/content/circulars/CMTR65729.pdf). Compare actual date sets, not counts alone. Exclude mock and settlement-only days. A security-specific special pre-open adds no extra daily bar.
2. Generate a dry-run manifest of 249 planned final CM archives using [NSE reports](https://www.nseindia.com/all-reports) and the established pattern https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip . Reconcile the three existing files by digest and TradDt. Do not rename originals or manufacture historical retrieval timestamps. Mark missing provenance unknown. Confirm access and retention terms before retrieval.
3. After sample approval, inspect the two special sessions and the previous, ex and following trading sessions for both demergers and the HDFC Bank bonus. Include the ITC Hotels admission and EQ transfer as reference checks outside pilot coverage. Verify the child separately because the existing EQ filter discards BE. Keep KWIL's later listing evidence outside the 2025 time slice. Stop for review before monthly acquisition.
4. After annual approval, fetch only absent selected sources in bounded monthly batches with timeouts, rate limits, capped retries and backoff for transient failures. Log unavailable, blocked and malformed responses separately. Never substitute another venue or date. Stream to an isolated temporary path, archive original bytes through preserve, then check ZIP integrity, member count, size, CRC, decoding, headers, segment, source and exact planned trade date. Retain rejected payloads outside the accepted set.
5. Require UDiFF for 2025. Dispatch by declared era plus a checked header signature. Never retry malformed UDiFF as legacy. For a later authorized legacy extension, generalize the existing 2019 mapping for TIMESTAMP, SYMBOL, SERIES, ISIN when present, OHLC and TOTTRDQTY. Reject ambiguous dates and quarantine missing identifiers unless resolved from dated references. No legacy download is required now.
6. Pin one reviewed revision per session. Identical bytes are a logged repeat. Different bytes for the same date require comparison and explicit selection with a supersession trail. Keep acquisition timestamps and failures in an append-only log. Use a canonical selected-input manifest sorted by session and digest, pinned relative names, calendar, eligibility, ledger and policy hashes, package source hashes, Git revision and dependency constraints for snapshot identity. Exclude volatile retry times from that identity.
7. Validate monthly batches for diagnostics, then rebuild the entire year from selected originals in chronological order. Do not concatenate independently adjusted months because later events affect prior bars. Use one writer and existing staged publication. Compare clean roots by sorted keys, typed logical rows and exception tables. Check artifact hashes on reuse. Never require independently written DuckDB binaries to be byte-identical.

## 5. Test plan and approval gates

Baseline at 8d49340: 35 tests passed in 4.98 seconds. Ruff lint passed and format check found all 10 Python files formatted. Offline reconciliation reproduced 60 valid bars, zero duplicates and 40 event records. No annual validation result is implied.

| Test group | Required checks before acceptance |
|---|---|
| Transport and replay | Offline fixtures for timeout, 429, HTML with HTTP 200, missing file, multi-member or damaged ZIP, wrong date, schema drift, interrupted staging, duplicate URLs and corrected archives. No live network dependency in unit tests. |
| Calendar and identity | Assert all 249 dates, special sessions and negative holiday cases. Test suspension/resumption, delisting, same-symbol reuse, BE/EQ transfers, late knowledge, ISIN conflicts, duplicate aliases and absent whole sessions. |
| Bar quality | Extend existing duplicate, malformed, finite positive OHLC, range and volume tests. Reject negative, fractional or overflowing raw volume. Review zero volume, missing ISIN and extreme changes without automatic imputation. |
| Events | Prove no demerger is passed to adjust, parent volume stays unchanged, no synthetic child bars appear, unsupported boundaries remain visible and later listings never leak backward. Test bonus arithmetic and earlier months across batch boundaries. |
| Integration | Compare every accepted bar back to selected source fields, reconcile source and status counts, compare Parquet with DuckDB, rerun reversed inputs and separate clean roots, then verify preserved source and prior snapshot hashes. Keep the Wipro differences visible. |

### Proposed milestones

1. **Review only, current milestone.** Approve the universe, data rights, date set, eligibility evidence, demerger exclusions and two separate acquisition decisions. No automatic download on approval of the document.
2. **Offline implementation after authorization.** Build the versioned manifests, eligibility overlay, event classification and dry-run checks. Accept when offline tests cover the cases above and existing behavior still passes.
3. **Targeted evidence after sample approval.** Review identity joins, event boundaries, source revisions and calendar exceptions. Provide a discrepancy register and explicit decision on proceeding.
4. **Annual acquisition after separate approval.** Reuse accepted files, collect remaining sessions, reconcile all candidates and review the 40-event baseline against revised notices. Document any deviation instead of forcing counts.
5. **Independent replay and sign-off.** Require zero unresolved transport errors, duplicate keys, invalid accepted observations or unexplained eligible gaps. Require evidence for every exclusion, reproducible logical outputs and explicit restrictions on any unresolved return windows. Raw acceptance alone cannot authorize Phase 2.

### Open questions and risks

- Can all dated security masters and suspension notices be obtained for the pilot, including opening status? If unavailable, leave the affected intervals unresolved.
- Should the eventual research basis be parent price only or shareholder wealth including distributions? Until reviewed, block cross-demerger comparisons and do not claim total returns.
- Which independent source and precision rules will validate later adjusted series? The Wipro vendor discrepancies remain open. Do not tune exact ratios to match a provider.
- Who approves revised archives and exceptions? Preserve both revisions and withhold release while selection is disputed. Record the review date and evidence in the decision log.
