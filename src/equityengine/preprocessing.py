"""Map UDiFF cash-market fields to daily bars."""

import re
from pathlib import Path

import pandas as pd
import yaml

from .ingestion import require, table

PRICES = ["open", "high", "low", "close"]
FIELDS = dict(
    zip(
        [
            "TradDt",
            "TckrSymb",
            "SctySrs",
            "ISIN",
            "OpnPric",
            "HghPric",
            "LwPric",
            "ClsPric",
            "TtlTradgVol",
        ],
        ["date", "symbol", "series", "isin", *PRICES, "volume"],
        strict=True,
    )
)


def universe(path: Path) -> list[str]:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    symbols = cfg.get("symbols") if isinstance(cfg, dict) else None
    if (
        not isinstance(symbols, list)
        or cfg.get("series") != "EQ"
        or not 1 <= len(symbols) <= 20
        or not all(
            isinstance(s, str) and re.fullmatch("[A-Z0-9&.-]+", s) for s in symbols
        )
        or len(set(symbols)) != len(symbols)
    ):
        raise ValueError("Expected 1-20 distinct EQ symbols")
    return sorted(symbols)


def dates(values: pd.Series) -> pd.Series:
    if not values.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}").all():
        raise ValueError("Expected YYYY-MM-DD")
    return pd.to_datetime(values, format="%Y-%m-%d").dt.date


def session_rows(
    path: Path, symbols: list[str], *, review_isins: set[str] | None = None
) -> pd.DataFrame:
    """Check one UDiFF session, keeping parallel series for identity review only."""
    raw = table(path)
    require(raw, [*FIELDS, "Sgmt", "Src"])
    if (
        raw.empty
        or dates(raw.TradDt).nunique() != 1
        or not (raw.Sgmt.eq("CM") & raw.Src.eq("NSE")).all()
    ):
        raise ValueError("Expected a single NSE CM trading date")
    selected = raw.TckrSymb.isin(symbols)
    if review_isins is None:
        selected &= raw.SctySrs.eq("EQ")
    else:
        selected |= raw.ISIN.isin(review_isins)
    bars = raw.loc[selected, list(FIELDS)].rename(columns=FIELDS)
    if review_isins is not None:
        bars["source_row"] = bars.index + 1
    if bars.empty:
        raise ValueError("No pilot EQ rows")
    bars["date"] = dates(bars.date)
    bars["source_sha256"] = path.parent.name
    return bars


def numeric_bars(rows: pd.DataFrame) -> pd.DataFrame:
    """Convert only the selected series to the EQ price and share schema."""
    bars = rows.copy()
    for field in PRICES:
        bars[field] = pd.to_numeric(bars[field], errors="raise").astype(float)
    if not bars.volume.str.fullmatch("[0-9]+").all():
        raise ValueError("Expected nonnegative integer volume")
    bars["volume"] = bars.volume.map(int).astype("int64")
    return bars


def normalize(path: Path, symbols: list[str]) -> pd.DataFrame:
    return numeric_bars(session_rows(path, symbols))
