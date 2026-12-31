"""Replay the seven observed sessions from frozen originals, without network I/O."""

import csv
import hashlib
import json
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

import pandas as pd

from equityengine.corporate_actions import adjust
from equityengine.ingestion import table
from equityengine.preprocessing import PRICES, normalize
from equityengine.validation import validate

ROOT = Path("data/ca_validation")
SOURCES = Path("reports/corporate_action_sources.csv")
EVENTS = [
    ("actions.json", "WIPRO", "06-Mar-2019", "Bonus 1:3", "bonus", 3, 4),
    ("WIPRO2024.json", "WIPRO", "03-Dec-2024", "Bonus 1:1", "bonus", 1, 2),
    (
        "KOTAK2026.json",
        "KOTAKBANK",
        "14-Jan-2026",
        "Face Value Split (Sub-Division) - From Rs 5/- Per Share To Re 1/- Per Share",
        "split",
        1,
        5,
    ),
]


def read_bar(path: Path, symbol: str) -> pd.DataFrame:
    """Translate legacy fields for the two March 2019 observations only."""
    if path.stem.startswith("2019"):
        frame = table(path)
        (row,) = frame.loc[(frame.SYMBOL == symbol) & (frame.SERIES == "EQ")].to_dict(
            "records"
        )
        bar = pd.DataFrame(
            [
                dict(
                    date=datetime.strptime(row["TIMESTAMP"], "%d-%b-%Y").date(),
                    symbol=symbol,
                    isin=row["ISIN"],
                    volume=int(row["TOTTRDQTY"]),
                    **{k: float(row[k.upper()]) for k in PRICES},
                )
            ]
        )
    else:
        bar = normalize(path, [symbol])
    if len(bar) != 1 or bar.date.iloc[0].strftime("%Y%m%d") != path.stem:
        raise ValueError(path)
    return bar[["date", "symbol", "isin", *PRICES, "volume"]]


def main() -> None:
    with SOURCES.open() as stream:
        sources = {r["file"]: r for r in csv.DictReader(stream)}
    for name, source in sources.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Changed source {name}")
    rows = []
    for file, symbol, ex, subject, kind, old, new in EVENTS:
        (event,) = json.loads((ROOT / file).read_bytes())
        if (
            event["symbol"],
            event["series"],
            event["exDate"],
            event["subject"].strip(),
        ) != (symbol, "EQ", ex, subject):
            raise ValueError(file)
        rows.append(
            dict(
                symbol=symbol,
                ex_date=datetime.strptime(ex, "%d-%b-%Y").date().isoformat(),
                kind=kind,
                old_shares=str(old),
                new_shares=str(new),
                source=sources[file]["url"],
            )
        )
    ledger = pd.DataFrame(rows)
    dates = [
        "20190301",
        "20190305",
        "20190306",
        "20241202",
        "20241203",
        "20260113",
        "20260114",
    ]
    bars = pd.concat(
        [
            read_bar(ROOT / f"{d}.zip", "WIPRO" if d < "2025" else "KOTAKBANK")
            for d in dates
        ],
        ignore_index=True,
    )
    original = bars.copy()
    sessions = pd.DataFrame({"date": bars.date.astype(str)})
    validate(bars, sessions, ["WIPRO", "KOTAKBANK"])
    result = adjust(bars, ledger, sessions)
    pd.testing.assert_frame_equal(
        result, adjust(bars, ledger.iloc[::-1], sessions), check_exact=True
    )
    pd.testing.assert_frame_equal(bars, original, check_exact=True)
    if result.price_factor.tolist() != [3 / 8, 3 / 8, 1 / 2, 1 / 2, 1, 1 / 5, 1]:
        raise ValueError("Factor mismatch")
    mismatches = []
    for row in result.itertuples():
        # Independently compute share equivalents using exact integer ratios.
        multipliers = (Fraction(8, 3), Fraction(8, 3), 2, 2, 1, 5, 1)
        exact = int(original.at[row.Index, "volume"]) * multipliers[row.Index]
        if row.volume != float(exact):
            raise ValueError(f"Incorrect unit conversion on {row.date}")
        feed = json.loads((ROOT / f"{row.symbol}.json").read_bytes())["chart"][
            "result"
        ][0]
        if feed["meta"]["symbol"] != row.symbol + ".NS":
            raise ValueError(row.symbol)
        (i,) = [
            i
            for i, t in enumerate(feed["timestamp"])
            if datetime.fromtimestamp(t, timezone.utc).date() == row.date
        ]
        quote = feed["indicators"]["quote"][0]
        diffs = [getattr(row, k) - quote[k][i] for k in PRICES]
        print(
            row.date,
            row.symbol,
            row.price_factor,
            [getattr(row, k) for k in PRICES],
            row.volume,
            [quote[k][i] for k in PRICES],
            quote["volume"][i],
            max(map(abs, diffs)),
        )
        if max(map(abs, diffs)) > 0.005 or row.volume != quote["volume"][i]:
            mismatches.append(str(row.date))
    if mismatches:
        raise SystemExit("Reference discrepancies: " + ", ".join(mismatches))


if __name__ == "__main__":
    main()
