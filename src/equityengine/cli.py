"""Build one self-contained snapshot from a complete batch."""

import argparse
import csv
import hashlib
import logging
import platform
import zipfile
from importlib.metadata import version
from pathlib import Path

import duckdb
import pandas as pd
import yaml

from .corporate_actions import METHOD, adjust
from .ingestion import preserve, table
from .preprocessing import normalize, universe
from .storage import publish
from .validation import KEY, validate


def build(
    files: list[Path],
    calendar: Path,
    config: Path,
    root: Path,
    actions: Path | None = None,
) -> Path:
    """Archive all inputs, then validate the complete batch before publishing."""
    raw = root / "raw"
    paths = sorted({preserve(p, raw) for p in files})
    inputs = {"calendar": preserve(calendar, raw), "universe": preserve(config, raw)}
    if actions is not None:
        inputs["actions"] = preserve(actions, raw)
    symbols = universe(inputs["universe"])
    sessions = table(inputs["calendar"])
    bars = (
        pd.concat([normalize(p, symbols) for p in paths], ignore_index=True)
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    gaps = validate(bars, sessions, symbols)
    frames = {"raw_prices": bars, "missing_sessions": gaps}
    if actions is not None:
        ledger = table(inputs["actions"])
        frames["adjusted_prices"] = adjust(bars, ledger, sessions)
        frames["corporate_actions"] = ledger
    manifest = {
        "source_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob("*.py"))
        },
        "inputs": {k: p.relative_to(raw).as_posix() for k, p in inputs.items()},
        "bhavcopies": [p.relative_to(raw).as_posix() for p in paths],
        "rows": len(bars),
        "missing": len(gaps),
        "symbols": symbols,
        "method": METHOD if actions else None,
        "python": platform.python_version(),
        "versions": {
            pkg: version(pkg)
            for pkg in (
                "equityengine",
                "duckdb",
                "numpy",
                "pandas",
                "pyarrow",
                "pyyaml",
            )
        },
    }
    if len(gaps):
        logging.warning(
            "%d missing symbol sessions. Review missing_sessions before use.", len(gaps)
        )
    return publish(root / "processed", manifest, frames)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--calendar", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=Path("config/universe.yaml"))
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--actions", type=Path)
    logging.basicConfig(level=logging.INFO)
    try:
        output = build(**vars(parser.parse_args()))
    except (
        ValueError,
        OverflowError,
        OSError,
        RuntimeError,
        csv.Error,
        zipfile.BadZipFile,
        yaml.YAMLError,
        duckdb.Error,
    ) as exc:
        logging.error("Batch failed: %s", exc)
        return 1
    logging.info("Snapshot %s", output)
    return 0
