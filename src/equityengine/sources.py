"""Check declared source revisions and reconcile local UDiFF files offline."""

import csv
import re
import zipfile
import zlib
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

from .ingestion import preserve
from .preprocessing import numeric_bars, session_rows
from .validation import validate

FILE_FIELDS = "date revision url file size sha256 supersedes decision reason".split()


def revisions(records: list[dict], sessions: list[str]) -> list[dict]:
    """Require a single linear review history and an explicit final disposition."""
    for r in records:
        if (
            set(r) != set(FILE_FIELDS)
            or type(r["size"]) is not int
            or type(r["revision"]) is not int
            or r["size"] < 0
            or not all(
                isinstance(r[k], str)
                for k in FILE_FIELDS
                if k not in {"size", "revision"}
            )
        ):
            raise ValueError("Invalid source schema")
        url = urlsplit(r["url"])
        if (
            r["date"] not in sessions
            or url.scheme not in {"https", "http"}
            or not url.hostname
            or not re.fullmatch("[a-f0-9]{64}", r["sha256"])
        ):
            raise ValueError("Invalid source date, URL or digest")
        if not r["file"] or re.search(r"[/\\:]", r["file"]) or r["file"] in {".", ".."}:
            raise ValueError("Expected local filename")
    ordered = sorted(records, key=lambda r: (r["date"], r["revision"]))
    seen = set()
    previous = None
    for r in ordered:
        if r["sha256"] in seen:
            raise ValueError("Duplicate file digest")
        seen.add(r["sha256"])
        prior = previous if previous and previous["date"] == r["date"] else None
        if (
            r["revision"] != (prior["revision"] + 1 if prior else 1)
            or r["supersedes"] != (prior["sha256"] if prior else "")
            or (prior and prior["decision"] != "superseded")
        ):
            raise ValueError("Competing or unlinked source revisions")
        if r["decision"] not in {"selected", "rejected", "superseded"} or (
            (prior or r["decision"] != "selected") and not r["reason"].strip()
        ):
            raise ValueError("Review decision and revision reason required")
        previous = r
    return ordered


def inspect_sources(
    records: list[dict],
    base: Path,
    raw: Path,
    sessions: list[str],
    symbols: list[str],
    isins: set[str],
) -> tuple[pd.DataFrame, dict[str, str], dict[str, pd.DataFrame]]:
    """Preserve all available revisions. Never fall back to a retired archive."""
    states = {}
    daily = {}
    audit = []
    for r in revisions(records, sessions):
        key = r["date"]
        src = base / r["file"]
        if src.is_symlink():
            raise ValueError("Source symlinks are not allowed")
        path = preserve(src, raw) if src.is_file() else None
        item = dict(
            **r,
            actual_sha256=path.parent.name if path else "",
            actual_size=path.stat().st_size if path else None,
            actual_date="",
            detail="",
        )
        if path is None:
            status = "missing_archive"
        elif item["actual_sha256"] != r["sha256"] or item["actual_size"] != r["size"]:
            status = "rejected_archive"
            item["detail"] = "integrity_mismatch"
        elif r["decision"] != "selected":
            status = (
                "superseded" if r["decision"] == "superseded" else "rejected_archive"
            )
        else:
            try:
                rows = session_rows(path, symbols, review_isins=isins)
                item["actual_date"] = str(rows.date.iloc[0])
                if item["actual_date"] != key:
                    raise ValueError("Wrong trade date")
                # Parallel trading series can have different price conventions.
                # Retain their original records without treating them as EQ bars.
                eq = rows.series.eq("EQ")
                if not eq.any():
                    raise ValueError("No pilot EQ rows")
                bars = numeric_bars(rows[eq])
                validate(
                    bars, pd.DataFrame({"date": [key]}), bars.symbol.unique().tolist()
                )
                daily[key] = pd.concat([bars, rows[~eq]]) if not eq.all() else bars
                status = "accepted"
            except (
                ValueError,
                OverflowError,
                RuntimeError,
                csv.Error,
                zipfile.BadZipFile,
                zlib.error,
                EOFError,
            ) as exc:
                status = "rejected_archive"
                item["detail"] = str(exc).replace(str(path), r["file"])
        item["status"] = status
        audit.append(item)
        states[key] = status
    if "superseded" in states.values():
        raise ValueError("No final archive decision")
    columns = FILE_FIELDS + [
        "actual_sha256",
        "actual_size",
        "actual_date",
        "detail",
        "status",
    ]
    frame = pd.DataFrame(audit, columns=columns)
    return (
        frame.astype(
            {
                k: "Int64" if k in {"revision", "size", "actual_size"} else "string"
                for k in columns
            }
        ),
        states,
        daily,
    )
