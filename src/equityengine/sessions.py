"""NSE capital-market calendar for the reviewed 2025 window."""

from datetime import date, timedelta

import pandas as pd

# NSE CMTR 65587, 65729 and 70319, including the Muhurat override.
HOLIDAYS = set(
    "02-26 03-14 03-31 04-10 04-14 04-18 05-01 08-15 08-27 10-02 10-22 11-05 12-25".split()
)
SPECIAL = {"2025-02-01": "budget", "2025-10-21": "muhurat"}


def calendar_2025() -> pd.DataFrame:
    """Include closures explicitly so a holiday cannot look like a missing ZIP."""
    rows = []
    for offset in range(365):
        day = date(2025, 1, 1) + timedelta(days=offset)
        key = day.isoformat()
        kind = SPECIAL.get(key)
        if not kind:
            kind = (
                "weekend"
                if day.weekday() >= 5
                else "holiday"
                if key[5:] in HOLIDAYS
                else "regular"
            )
        rows.append((day, kind, kind in {"regular", "budget", "muhurat"}))
    return pd.DataFrame(rows, columns=["date", "session_type", "is_open"])


def validate_calendar(values: list[str]) -> list[str]:
    """Reject repeated or substituted dates even if the count stays at 249."""
    frame = calendar_2025()
    expected = frame.loc[frame.is_open, "date"].astype(str).tolist()
    if len(expected) != 249 or sorted(values) != expected:
        raise ValueError("Expected the exact 249 NSE sessions for 2025")
    return expected
