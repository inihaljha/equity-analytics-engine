"""Build an offline 2025 coverage snapshot from a versioned JSON bundle."""

import argparse
import hashlib
import json
import logging
import platform
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import pyarrow as pa

from .corporate_actions import METHOD, adjust
from .eligibility import classify_session, history, instant
from .events import screen
from .preprocessing import PRICES, universe
from .sessions import calendar_2025, validate_calendar
from .sources import inspect_sources
from .storage import publish


def template(config: Path) -> dict:
    """Assign pilot-local keys once. Persist them across later alias changes."""
    calendar = calendar_2025()
    return dict(
        version=1,
        pilot={s: f"P{i:02}" for i, s in enumerate(universe(config), 1)},
        sessions=calendar.loc[calendar.is_open, "date"].astype(str).tolist(),
        as_of=None,
        sources=[],
        history=[],
        events=[],
    )


def canonical(bundle: dict) -> dict:
    """Canonicalize unordered records, retaining all provenance fields."""
    return {
        k: sorted(v, key=lambda x: json.dumps(x, sort_keys=True))
        if isinstance(v, list)
        else v
        for k, v in bundle.items()
    }


def price_frame(daily: dict[str, pd.DataFrame]) -> pd.DataFrame:
    columns = {
        "date": pd.ArrowDtype(pa.date32()),
        "symbol": "string",
        "series": "string",
        "isin": "string",
        "source_row": "int64",
        **{k: "float64" for k in PRICES},
        "volume": "int64",
        "source_sha256": "string",
    }
    if not daily:
        return pd.DataFrame({k: pd.Series(dtype=v) for k, v in columns.items()})
    rows = pd.concat(daily.values(), ignore_index=True)
    return (
        rows.loc[rows.series == "EQ", list(columns)]
        .astype({k: v for k, v in columns.items() if k != "date"})
        .sort_values(["date", "source_row"])
        .reset_index(drop=True)
    )


def project(frames: dict[str, pd.DataFrame], sessions: list[str]) -> None:
    """Apply reviewed share conversions only to mapped observations by stable ID."""
    events = frames["event_ledger"]
    eligible = events[events.treatment == "eligible"].copy()
    if eligible.empty:
        return
    links = frames["coverage"].query("status == 'observed'")[
        ["date", "source_row", "security_id"]
    ]
    if links.empty:
        return
    mapped = frames["raw_prices"].merge(
        links, on=["date", "source_row"], validate="one_to_one"
    )
    bounds = mapped.groupby("security_id").date.agg(["min", "max"]).astype(str)
    eligible = eligible[
        (eligible.security_id.map(bounds["max"]).fillna("") >= eligible.ex_date)
        & (
            eligible.security_id.map(bounds["min"]).fillna("9999-12-31")
            < eligible.ex_date
        )
    ]
    if eligible.empty:
        return
    ledger = eligible.rename(columns={"security_id": "symbol"}).astype(
        {"old_shares": str, "new_shares": str}
    )
    bars = mapped.rename(columns={"symbol": "original_symbol", "security_id": "symbol"})
    result = adjust(bars, ledger, pd.DataFrame({"date": sessions}))
    frames["reviewed_share_units"] = result.rename(
        columns={"original_symbol": "symbol", "symbol": "security_id"}
    )
    events.loc[eligible.index, "treatment"] = "applied_share_units"


def unique_fields(pairs: list[tuple]) -> dict:
    """Disallow JSON overrides, including competing decisions in one record."""
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return dict(pairs)


def review(plan: Path, root: Path, config: Path = Path("config/universe.yaml")) -> Path:
    """Read local files only. A review snapshot never certifies research readiness."""
    bundle = json.loads(plan.read_bytes(), object_pairs_hook=unique_fields)
    expected = template(config)
    if (
        not isinstance(bundle, dict)
        or set(bundle) != set(expected)
        or type(bundle["version"]) is not int
        or bundle["version"] != 1
        or not all(
            isinstance(bundle[k], list)
            for k in ["sessions", "history", "events", "sources"]
        )
    ):
        raise ValueError("Expected a v1 review bundle")
    pilot = bundle["pilot"]
    if (
        not isinstance(pilot, dict)
        or set(pilot) != set(expected["pilot"])
        or not all(isinstance(x, str) and x.strip() for x in pilot.values())
        or len(set(pilot.values())) != len(pilot)
    ):
        raise ValueError("Expected a unique stable ID per pilot symbol")
    sessions = validate_calendar(bundle["sessions"])
    ids = set(pilot.values())
    cutoff = instant(bundle["as_of"]) if bundle["as_of"] is not None else None
    master = history(bundle["history"], ids)
    events = screen(bundle["events"], ids, sessions)
    files, states, daily = inspect_sources(
        bundle["sources"],
        plan.parent,
        root / "raw",
        sessions,
        sorted(set(pilot) | set(master.symbol)),
        set(master["isin"]) - {""},
    )
    empty = pd.DataFrame()
    records = []
    for key in sessions:
        records.extend(
            classify_session(
                key,
                pilot,
                master,
                states.get(key, "missing_archive"),
                daily.get(key, empty),
                cutoff,
            )
        )
    coverage = pd.DataFrame(records).astype({"source_row": "Int64"})
    calendar = calendar_2025()
    calendar["archive_status"] = [
        states.get(str(d), "missing_archive") if opened else "closed"
        for d, opened in zip(calendar.date, calendar.is_open, strict=True)
    ]
    excluded = [
        b.loc[
            b.series != "EQ",
            ["date", "symbol", "series", "isin", "source_row", "source_sha256"],
        ]
        for b in daily.values()
        if (b.series != "EQ").any()
    ]
    audit = (
        pd.concat(excluded, ignore_index=True)
        if excluded
        else pd.DataFrame(
            {
                "date": pd.Series(dtype=pd.ArrowDtype(pa.date32())),
                "source_row": pd.Series(dtype="int64"),
                **{
                    k: pd.Series(dtype="string")
                    for k in ["symbol", "series", "isin", "source_sha256"]
                },
            }
        )
    )
    frames = {
        "other_series": audit[
            ["date", "symbol", "series", "isin", "source_row", "source_sha256"]
        ],
        "sessions": calendar,
        "source_files": files,
        "listing_history": master,
        "event_ledger": events,
        "coverage": coverage,
        "raw_prices": price_frame(daily),
    }
    project(frames, sessions)
    metadata = {
        "bundle": canonical(bundle),
        "status": "review_only",
        "method": METHOD,
        "counts": coverage.status.value_counts().to_dict(),
        "file_results": json.loads(files.to_json(orient="records")),
        "python": platform.python_version(),
        "packages": {
            name: version(name)
            for name in (
                "equityengine",
                "duckdb",
                "numpy",
                "pandas",
                "pyarrow",
                "pyyaml",
            )
        },
        "code": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(__file__).parent.glob("*.py")
        },
        "config": hashlib.sha256(config.read_bytes()).hexdigest(),
    }
    return publish(root / "processed", metadata, frames)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--root", type=Path, default=Path("data/review2025"))
    parser.add_argument("--config", type=Path, default=Path("config/universe.yaml"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        if args.init:
            with args.plan.open("x", encoding="utf8") as stream:
                json.dump(template(args.config), stream, indent=2)
            return
        snapshot = review(args.plan, args.root, args.config)
        logging.info(
            "Review only: %s %s",
            snapshot,
            json.loads((snapshot / "manifest.json").read_bytes())["counts"],
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
