"""Effective-dated pilot identities, knowledge cutoffs and coverage."""

import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))
STATES = {"active", "not_yet_listed", "delisted", "suspended", "documented_no_trade"}
FIELDS = "security_id symbol series isin state valid_from valid_to known_from known_to evidence".split()


def instant(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Knowledge timestamps require an offset")
    return stamp.astimezone(timezone.utc)


def day(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Expected an ISO calendar date")
    return parsed


def history(records: list[dict], ids: set[str]) -> pd.DataFrame:
    """Validate interval syntax. Unknown knowledge starts never authorize a join."""
    for r in records:
        if set(r) != set(FIELDS) or not all(isinstance(v, str) for v in r.values()):
            raise ValueError("Invalid history schema")
        if (
            r["security_id"] not in ids
            or r["state"] not in STATES
            or not r["evidence"].strip()
        ):
            raise ValueError("Unrecognized or undocumented status")
        start = day(r["valid_from"])
        if r["valid_to"] and day(r["valid_to"]) <= start:
            raise ValueError("Empty effective interval")
        if r["known_from"]:
            instant(r["known_from"])
        if r["known_to"] and (
            not r["known_from"] or instant(r["known_to"]) <= instant(r["known_from"])
        ):
            raise ValueError("Invalid knowledge interval")
        if r["isin"] and not re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", r["isin"]):
            raise ValueError("Invalid master ISIN")
    return (
        pd.DataFrame(records, columns=FIELDS, dtype="string")
        .sort_values(FIELDS)
        .reset_index(drop=True)
    )


def classify_session(
    day_key: str,
    pilot: dict[str, str],
    master: pd.DataFrame,
    archive: str,
    bars: pd.DataFrame,
    as_of: datetime | None = None,
) -> list[dict]:
    """Resolve a single session as known by local day end, or at a fixed cutoff."""
    session = day(day_key)
    cutoff = as_of or datetime.combine(session, datetime.max.time(), IST)
    current = {sid: [] for sid in pilot.values()}
    for row in master.itertuples():
        if (
            row.valid_from <= day_key
            and (not row.valid_to or day_key < row.valid_to)
            and row.known_from
            and instant(row.known_from) <= cutoff
            and (not row.known_to or cutoff < instant(row.known_to))
        ):
            current[row.security_id].append(row)
    symbols = {}
    isins = {}
    for sid, rows in current.items():
        for r in rows:
            if r.symbol:
                symbols.setdefault((r.symbol, r.series), set()).add(sid)
            if r.isin:
                isins.setdefault(r.isin, set()).add(sid)
    observations = list(bars.itertuples())
    result = []
    for label, sid in sorted(pilot.items()):
        records = current[sid]
        r = records[0] if len(records) == 1 else None
        status = "unknown_identity"
        reason = "ambiguous_interval" if records else "no_known_interval"
        match = None
        if r:
            candidates = [
                b for b in observations if b.symbol == r.symbol or b.isin == r.isin
            ]
            # A parallel T0 listing must not shadow an exact EQ match.
            primary = [
                b for b in candidates if b.series == r.series or b.series == "EQ"
            ]
            candidates = primary or candidates
            if (
                len(symbols.get((r.symbol, r.series), ())) > 1
                or len(isins.get(r.isin, ())) > 1
            ):
                reason = "ambiguous_mapping"
            elif r.state in {"not_yet_listed", "delisted"} and not candidates:
                status = reason = r.state
            elif not (r.symbol and r.isin and r.series):
                reason = "incomplete_mapping"
            elif any(b.symbol != r.symbol or b.isin != r.isin for b in candidates):
                reason = "isin_or_symbol_conflict"
            elif len(candidates) > 1:
                reason = "multiple_observations"
            else:
                match = candidates[0] if candidates else None
                reason = r.state
                if match and (r.state != "active" or match.series != r.series):
                    status = "unexpected_observation"
                elif r.state != "active":
                    status = r.state
                elif r.series != "EQ":
                    status = "other_series"
                elif match:
                    status = "observed"
                else:
                    status = "expected_but_missing"
        result.append(
            dict(
                date=session,
                security_id=sid,
                pilot_symbol=label,
                archive_status=archive,
                status=archive if archive != "accepted" else status,
                reason=reason,
                evidence=r.evidence if r else "",
                symbol=r.symbol if r else "",
                series=r.series if r else "",
                expected_isin=r.isin if r else "",
                source_row=match.source_row if match else None,
            )
        )
    return result
