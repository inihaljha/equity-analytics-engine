# EquityEngine Phase 1 technical audit

Reviewed baseline c2cd8c0. Scope covers the local EQ batch pipeline from source preservation through snapshot reuse. The original 18 pytest cases passed before edits. The revised suite has 35 passing cases. Ruff lint and formatting were checked separately.

## Decision

Continue Phase 1 validation. Raw processing passed a small regression check. Adjusted data remains experimental. No verified issuer ledger or independent adjusted OHLCV series was used. Historical returns, benchmark comparisons and portfolio analytics are outside this review.

## Findings and dispositions

| Priority | Location | Baseline finding | Disposition |
|---|---|---|---|
| High | corporate_actions.adjust | Earlier prices changed units while volume retained historical units. The old split test explicitly required unchanged volume. | Fixed in adjusted_prices only. Historical adjusted volume now uses float64 share equivalents. Consumers requiring exchange-reported counts must use raw_prices. |
| High | corporate_actions.adjust | A calendar extending beyond the last bar could allow a future event to rescale every observed price for that symbol. | Reject events after that symbol's last bar. This conservative policy can reject legitimate events during a suspension. Extend the observed window or investigate before processing. |
| High | storage.publish | Any existing target directory was returned without checking its contents. Truncated outputs could look like successful reruns. | Verify exact manifest bytes and SHA-256 checksums of every expected Parquet file and the closed DuckDB file. Missing files raise an I/O error. Mismatches fail without replacing data. |
| Medium | cli.build | A code edit with unchanged version and method text could reuse obsolete outputs with identical input metadata and counts. | Include SHA-256 of each top-level package Python file in snapshot identity. |
| Medium | validation.validate | Calendar completeness and instrument continuity depend on external evidence. | Open. Use exchange calendars and point-in-time symbol/ISIN mappings before longer runs. |
| Medium | ingestion and preprocessing | Source strings and syntactic identifiers are accepted without verifying their economic meaning. | Open. Reconcile with official notices and instrument records. |

## Adjustment review

The supported ledger contains one increasing split or bonus per symbol and ex-date. Both counts are positive ASCII integers up to one billion. The second count means total shares after the event. For a bonus of A additional shares per B held, enter B and B+A. For a split from one share into five, enter 1 and 5. The ledger does not accept face values directly.

The [NSE educational examples on bonus and split mechanics, pages 10-11](https://nsearchives.nseindia.com/s3fs-public/inline-files/Corporate_Action_Dividends_Bonus_splits_etc.pdf#page=10) support the theoretical share-count conversion. They do not validate specific issuer events or a vendor's historical volume convention.

For symbol s and session t, F is the product of old_shares / new_shares for supplied events of s with ex_date strictly later than t. An empty product is one. The same F multiplies open, high, low and close. Positive multiplication preserves price ordering. Adjusted volume equals raw volume divided by F. This expresses earlier volume in later share units. Each price times its corresponding volume is invariant within floating-point tolerance. This arithmetic check says nothing about realized traded value or actual price changes on the ex-date.

| Synthetic case | F | Raw close | Adjusted close | Raw shares | Equivalent shares |
|---|---:|---:|---:|---:|---:|
| One share becomes two | 1/2 | 105 | 52.5 | 123 | 246 |
| One bonus per two held | 2/3 | 105 | 70 | 123 | 184.5 |
| Two successive changes, 1 to 2 then 1 to 3 | 1/6 | 105 | 17.5 | 123 | 738 |

No intermediate share rounding is applied. Very large counts may lose unit precision in float64. The code rejects nonpositive or nonfinite adjusted prices and nonfinite volume. The ledger and input bars are copied before adjustment. The raw table retains int64 volume.

### Boundaries and unsupported cases

- Ex-date observations exclude that event but may reflect subsequent events. A first-session event has no earlier rows to adjust. Missing ex-date observations remain gaps. Earlier rows can still be adjusted when a later observation exists. No date is shifted to a nearby session.
- An incorrect record date that happens to be a trading day can pass. The code cannot infer official ex-dates, verify a nonempty source string, or detect a plausible ratio entered using the wrong convention.
- Duplicate same-day events are rejected, including legitimate simultaneous changes. Dividends, rights, consolidations, demergers, mergers, cash components and symbol changes have no adjustment model. No ledger means no adjusted table. A partial ledger can leave missing events indistinguishable from no events.
- Adjustments use the entire supplied window. Earlier adjusted values can change when extending history. This is a retrospective series without publication timestamps or point-in-time availability guarantees.

## Observation validation and preservation

The reader checks CSV row widths and duplicate headers, NSE CM origin fields and a single trading date per file. It filters to the configured EQ pilot before checking prices. Invalid prices outside the pilot are outside this validation scope. A file with zero pilot rows fails the batch. An absent file for an expected date yields gaps when other valid files exist.

The expected calendar-by-symbol grid is compared with actual date/symbol keys. Duplicate calendar dates, unexpected observed dates and duplicate keys fail. Repeating the identical archived path is deduplicated before parsing. Renamed copies can produce duplicate-key failures. OHLC must be finite and positive with open and close within low and high. Volume must parse as a nonnegative integer. Zero volume is allowed and merits review. ISIN checks cover format only. The original full-pilot fixture even assigns the same synthetic ISIN to all symbols. The suite does not establish instrument identity.

Gaps warn and are published separately. No prices are inserted. An omitted calendar date with no corresponding input is invisible. A static universe can flag genuine listing changes or suspensions as gaps. Investigate before use.

Source paths are read as bytes. Archive creation uses exclusive creation under a content hash and compares existing bytes before reuse. A mismatch fails without repair. Adjustment works on a copy. This protects against ordinary pipeline overwrites. Filesystem permissions do not enforce immutability. Interrupted archive writes may require manual recovery. Use a single writer and retain backups.

## Reproducibility and regression evidence

Sorted archived paths, configuration, calendar and optional ledger hashes embedded in paths, environment versions, method, row counts and source hashes feed sorted JSON. The directory name is the SHA-256 of those manifest bytes. The digest covers input identity and processing metadata. The separate checksums.json detects accidental output changes on reuse. It is unsigned. A party able to rewrite both data and checksums can defeat that check. Staging and directory rename limit partial publication. Keep previous snapshots separate and rebuild damaged snapshots in a clean root.

Names, package source line endings and runtime versions affect identity. Identical logical tables need not have byte-identical DuckDB files across builds. Source hashing assumes a flat package and unchanged files during execution. The manifest does not embed a Git commit, acquisition URL, download time or complete runtime lock. Record these alongside future data deliveries. Old snapshots lack the new integrity checks and are preserved.

### Local evidence

- June 19, 20 and 23, 2025. Rebuilt the three local NSE archives for 20 symbols without an action ledger. Raw tables and gap tables matched the baseline snapshot exactly using pandas assert_frame_equal with check_exact enabled. Result was 60 bars and zero missing pairs.
- Reversed file order reused snapshot 092bdb77ee0a0486fe4d31e4df44d27d254ebcc071a4916229222b1adda6883f. Before/after SHA-256 values matched for the three original ZIPs and six existing archived inputs. This comparison checks regression against prior local output only.
- Reproduce the batch using the README pilot commands. Run the following from the repository root with Ruff installed.

    .venv/Scripts/python -m pytest -q
    .venv/Scripts/ruff check .
    .venv/Scripts/ruff format --check .

## Test coverage and remaining work

Thirteen of the original 18 cases came from one invalid-input parameterization. Broad ValueError assertions can pass for an unrelated failure. The original adjustment cases checked close and compound prices but missed high, low, open, nonintegral ratios, isolation between symbols and reciprocal volume. Reusing a path did not demonstrate output integrity.

The 17 additional cases cover two full OHLCV scenarios, six invalid event cases, four damaged output cases, one manifest/archive integrity case and four malformed calendar cases. The compound test now checks inverse volume. Tests also exercise reversed inputs, preserved source bytes, an absent ex-date bar and adjusted DuckDB volume.

Recommended next checks in priority order

1. Obtain dated issuer or NSE notices and an independent adjusted series for at least one real split and one nonintegral bonus. Record identifiers, ex-dates, old and total new shares, source URLs and provider rounding conventions. Compare before, on and after each event. Keep disagreements open until explained.
2. Verify a longer calendar against holidays and special trading sessions. Test suspensions, symbol reuse, ISIN changes and partial ledger coverage with documented expected results.
3. Add fault injection for interrupted staging, missing output files, concurrent writers and malformed compressed payloads. Test clean builds in separate roots and compare logical tables. Tighten generic exception assertions to identify the failing rule.
4. Add independent checks for ratio extremes, near-int64 volumes, zero volume, first-session events and reordered ledgers. Preserve raw bytes and record acquisition metadata for each future reference fixture.
