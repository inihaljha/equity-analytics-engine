"""Offline evidence checks. External differences are reported, not waived."""

import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

import pandas as pd

from equityengine.events import classify
from equityengine.ingestion import table
from equityengine.preprocessing import normalize, universe
from equityengine.sessions import validate_calendar
from equityengine.validation import validate

CA = Path("data/ca_validation")
NEW = Path("data/reconcile")
IST = timezone(timedelta(hours=5, minutes=30))


def verify(root: Path, inventory: str) -> None:
    with Path("reports", inventory).open() as stream:
        records = list(csv.DictReader(stream))
    for r in records:
        if hashlib.sha256((root / r["file"]).read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError(r["file"])
    print(inventory, len(records), "hashes verified")


def candles(name: str) -> list:
    return json.loads((NEW / name).read_bytes())["data"]["candles"]


def wipro() -> None:
    feed = json.loads((CA / "WIPRO.json").read_bytes())["chart"]["result"][0]
    for file, ratio, ex in [
        ("actions.json", "Bonus 1:3", "06-Mar-2019"),
        ("WIPRO2024.json", "Bonus 1:1", "03-Dec-2024"),
    ]:
        (event,) = json.loads((CA / file).read_bytes())
        if (event["symbol"], event["subject"].strip(), event["exDate"]) != (
            "WIPRO",
            ratio,
            ex,
        ):
            raise ValueError(file)
    for day in ("01", "05", "06"):
        session = f"2019-03-{day}"
        raw = table(CA / f"201903{day}.zip")
        (row,) = raw.loc[(raw.SYMBOL == "WIPRO") & (raw.SERIES == "EQ")].itertuples()
        count = int(row.TOTTRDQTY)
        if row.TIMESTAMP != f"{day}-MAR-2019":
            raise ValueError(session)
        if day != "06":
            delivery = (NEW / f"MTO{day}.DAT").read_text().splitlines()
            (match,) = [s.split(",") for s in delivery if ",WIPRO,EQ," in s]
            if (
                int(match[4]) != count
                or f"Trade Date <{row.TIMESTAMP}>" not in delivery[2]
            ):
                raise ValueError("NSE MTO mismatch")
        ((index, timestamp),) = [
            (i, datetime.fromtimestamp(t, IST))
            for i, t in enumerate(feed["timestamp"])
            if str(datetime.fromtimestamp(t, IST).date()) == session
        ]
        (other,) = [c for c in candles("upstox.json") if c[0].startswith(session)]
        yahoo = feed["indicators"]["quote"][0]["volume"][index]
        exact = count * (Fraction(8, 3) if day != "06" else 2)
        print(
            row.TIMESTAMP,
            count,
            "exact",
            exact,
            "Yahoo",
            timestamp,
            yahoo,
            "delta",
            exact - yahoo,
            "Upstox",
            other[0],
            other[5],
        )
        if day != "06":
            print(
                "floor exact, nearest, floor truncated, implied raw",
                int(exact),
                round(exact),
                count * 2666666 // 1000000,
                Fraction(yahoo * 3, 8),
            )


def kotak() -> None:
    for path in [NEW / "kotak2010.json", CA / "KOTAK2026.json"]:
        (event,) = json.loads(path.read_bytes())
        print(event["subject"], event["exDate"], event["recDate"], event["isin"])
    for day in ("13", "15"):
        frame = table(NEW / f"n{day}.zip")
        print(
            frame.loc[
                (frame.SYMBOL == "KOTAKBANK") & (frame.SERIES == "EQ"),
                ["TIMESTAMP", "CLOSE"],
            ]
        )
    for day, isin in [("13", "INE237A01028"), ("14", "INE237A01036")]:
        bar = normalize(CA / f"202601{day}.zip", ["KOTAKBANK"])
        if bar["isin"].tolist() != [isin]:
            raise ValueError(day)
        print(bar.date.iloc[0], isin)


def coverage() -> None:
    holidays = set(
        "02-26 03-14 03-31 04-10 04-14 04-18 05-01 08-15 08-27 10-02 10-22 11-05 12-25".split()
    )
    days = [date(2025, 1, 1) + timedelta(days=i) for i in range(365)]
    expected = [
        str(d)
        for d in days
        if (d.weekday() < 5 and str(d)[5:] not in holidays) or d == date(2025, 2, 1)
    ]
    if sorted(r[0][:10] for r in candles("nifty.json")) != expected:
        raise ValueError("Calendar discrepancy")
    validate_calendar(expected)
    symbols = universe(Path("config/universe.yaml"))
    bars = pd.concat(
        [
            normalize(p, symbols)
            for p in Path("data/raw").glob("*/*.zip")
            if p.name in {"alternate.zip", "20250619.zip", "20250623.zip"}
        ],
        ignore_index=True,
    )
    gaps = validate(bars, pd.DataFrame({"date": expected}), symbols)
    print(
        len(expected),
        "sessions",
        len(bars),
        "observations",
        len(gaps),
        "unobserved",
        bars.duplicated(["symbol", "date"]).sum(),
        "duplicates",
    )
    with (NEW / "symbolchange.csv").open(encoding="latin1") as stream:
        for record in csv.reader(stream):
            if (
                record
                and record[-1].strip().endswith("2025")
                and set(s.strip() for s in record[-3:-1]).intersection(symbols)
            ):
                print("Symbol change", record)
    events = []
    for s in symbols:
        for event in json.loads((NEW / f"{s}.json").read_bytes()):
            if (
                event["symbol"] != s
                or event["series"] != "EQ"
                or datetime.strptime(event["exDate"], "%d-%b-%Y").date().isoformat()
                not in expected
            ):
                raise ValueError(event)
            events.append(event)
            if "dividend" not in event["subject"].lower():
                print(s, event["exDate"], event["subject"])
    bonus = [
        e for e in events if e["symbol"] == "HDFCBANK" and e["exDate"] == "26-Aug-2025"
    ]
    if len(bonus) != 1 or classify(bonus[0]["subject"]) != ("bonus", 1, 2):
        raise ValueError("HDFCBANK bonus classification mismatch")
    print(
        len(events),
        "event records",
        pd.Series([classify(e["subject"])[0] for e in events]).value_counts().to_dict(),
    )


if __name__ == "__main__":
    verify(CA, "corporate_action_sources.csv")
    verify(NEW, "reconciliation_sources.csv")
    wipro()
    kotak()
    coverage()
