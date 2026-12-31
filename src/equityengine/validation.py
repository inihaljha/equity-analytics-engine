"""Check observations against an independently supplied calendar."""

import numpy as np
import pandas as pd

from .ingestion import require
from .preprocessing import PRICES, dates

KEY = ["date", "symbol"]


def validate(
    bars: pd.DataFrame, calendar: pd.DataFrame, symbols: list[str]
) -> pd.DataFrame:
    """Reject bad observations and return gaps without filling prices."""
    require(calendar, ["date"])
    sessions = dates(calendar.date)
    if (
        sessions.empty
        or sessions.duplicated().any()
        or not bars.date.isin(sessions).all()
    ):
        raise ValueError("Invalid calendar or unexpected trading date")
    if bars.duplicated(KEY).any():
        raise ValueError("Duplicate symbol/date")
    if not bars["isin"].str.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]").all():
        raise ValueError("Invalid ISIN")
    valid = (
        (bars[PRICES] > 0).all(axis=1)
        & np.isfinite(bars[PRICES]).all(axis=1)
        & bars.open.between(bars.low, bars.high)
        & bars.close.between(bars.low, bars.high)
        & bars.volume.ge(0)
    )
    if not valid.all():
        raise ValueError(f"Invalid OHLCV: {bars.loc[~valid, KEY].values.tolist()[:5]}")
    expected = pd.MultiIndex.from_product([sessions, symbols], names=KEY)
    return expected.difference(pd.MultiIndex.from_frame(bars[KEY])).to_frame(
        index=False
    )
