"""Screen cash-market notices without treating distributions as splits."""

import re

import pandas as pd

EVENT_FIELDS = "event_id security_id ex_date subject source reviewed child_id".split()


def classify(subject: str) -> tuple[str, int | None, int | None]:
    """Return kind and holdings before/after only for unambiguous unit changes."""
    text = " ".join(subject.lower().split())
    bonus = re.fullmatch(r"bonus(?: issue)? (\d+)\s*:\s*(\d+)", text)
    if bonus:
        extra, held = map(int, bonus.groups())
        if extra and held:
            return "bonus", held, held + extra
    split = re.fullmatch(r"split (\d+) for (\d+)", text)
    if split:
        new, old = map(int, split.groups())
        if new > old > 0:
            return "split", old, new
    face = re.fullmatch(
        r"face value split(?: \(sub-division\))? -?\s*from (?:rs|re)\.?\s*(\d+)(?:/-)?(?: per share)? to (?:rs|re)\.?\s*(\d+)(?:/-)?(?: per share)?",
        text,
    )
    if face:
        before, after = map(int, face.groups())
        if before > after > 0:
            return "split", after, before
    for kind, pattern in [
        ("demerger", r"de-?merger"),
        ("buyback", r"buy\s*back"),
        ("dividend", r"dividend"),
        ("bonus", r"bonus"),
        ("split", r"split"),
    ]:
        if re.search(rf"\b{pattern}\b", text):
            return kind, None, None
    return "unknown", None, None


def screen(records: list[dict], ids: set[str], sessions: list[str]) -> pd.DataFrame:
    """Keep all boundaries. Only individually reviewed unit changes are candidates."""
    rows = []
    for event in records:
        if (
            set(event) != set(EVENT_FIELDS)
            or type(event["reviewed"]) is not bool
            or not all(
                isinstance(event[k], str) for k in EVENT_FIELDS if k != "reviewed"
            )
        ):
            raise ValueError("Invalid event schema")
        if (
            event["security_id"] not in ids
            or event["ex_date"] not in sessions
            or not all(event[k].strip() for k in ["source", "event_id", "subject"])
        ):
            raise ValueError("Invalid event or missing evidence")
        kind, old, new = classify(event["subject"])
        supported = old is not None and new <= 10**9 and not event["child_id"]
        treatment = (
            "eligible"
            if supported and event["reviewed"]
            else "unreviewed"
            if supported
            else "unsupported"
        )
        rows.append(
            dict(
                **event, kind=kind, old_shares=old, new_shares=new, treatment=treatment
            )
        )
    result = pd.DataFrame(
        rows, columns=EVENT_FIELDS + ["kind", "old_shares", "new_shares", "treatment"]
    )
    if result.event_id.duplicated().any():
        raise ValueError("Duplicate event ID")
    multiple = result.duplicated(["security_id", "ex_date"], keep=False)
    result.loc[multiple & result.treatment.eq("eligible"), "treatment"] = "ambiguous"
    result["boundary_blocked"] = True
    return (
        result.astype(
            {
                k: "string"
                for k in result.columns
                if k not in {"old_shares", "new_shares", "reviewed", "boundary_blocked"}
            }
        )
        .astype(
            {
                "reviewed": bool,
                "boundary_blocked": bool,
                "old_shares": "Int64",
                "new_shares": "Int64",
            }
        )
        .sort_values(["ex_date", "event_id"])
        .reset_index(drop=True)
    )
