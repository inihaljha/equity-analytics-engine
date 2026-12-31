"""Experimental backward price factors for explicitly reviewed share changes."""

import numpy as np
import pandas as pd

from .ingestion import require
from .preprocessing import PRICES, dates

METHOD = "Multiply pre-ex-date OHLC by old shares / total new shares. Divide raw volume by the same cumulative price factor. Unverified."


def adjust(
    bars: pd.DataFrame, actions: pd.DataFrame, calendar: pd.DataFrame
) -> pd.DataFrame:
    """Apply supplied split and bonus ratios only to earlier observations."""
    require(
        actions, ["symbol", "ex_date", "kind", "old_shares", "new_shares", "source"]
    )
    events = actions.copy()
    events["ex_date"] = dates(events.ex_date)
    if events.empty or events.duplicated(["symbol", "ex_date"]).any():
        raise ValueError("Empty or ambiguous action ledger")
    result = bars.copy()
    result["price_factor"] = 1.0
    sessions = set(dates(calendar.date))
    for event in events.sort_values(["symbol", "ex_date"]).itertuples():
        if (
            event.kind not in ("split", "bonus")
            or not event.source
            or event.ex_date not in sessions
            or event.symbol not in set(bars.symbol)
        ):
            raise ValueError(f"Unsupported or undocumented action for {event.symbol}")
        if not all(
            x.isascii() and x.isdigit() and 0 < int(x) <= 10**9
            for x in [event.old_shares, event.new_shares]
        ) or int(event.new_shares) <= int(event.old_shares):
            raise ValueError("Expected increased share count")
        selected = result.symbol == event.symbol
        if not (selected & (result.date >= event.ex_date)).any():
            raise ValueError(f"Action beyond observed history for {event.symbol}")
        mask = selected & (result.date < event.ex_date)
        result.loc[mask, "price_factor"] *= int(event.old_shares) / int(
            event.new_shares
        )
    result[PRICES] = result[PRICES].mul(result.price_factor, axis=0)
    if not (np.isfinite(result[PRICES]) & result[PRICES].gt(0)).all().all():
        raise ValueError("Invalid adjusted prices")
    # Share equivalents can be fractional for non-integral bonus ratios.
    result["volume"] = bars.volume / result.price_factor
    if not np.isfinite(result.volume).all():
        raise ValueError("Invalid adjusted volume")
    return result
