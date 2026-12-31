"""Synthetic fixtures only. No historical price claims."""

import json
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from equityengine.cli import build, main
from equityengine.preprocessing import universe

HEADER = (
    "TradDt,Sgmt,Src,TckrSymb,SctySrs,ISIN,OpnPric,HghPric,LwPric,ClsPric,TtlTradgVol\n"
)
ROW = "2025-06-19,CM,NSE,TCS,EQ,INE000000001,100,110,90,105,123\n"
ACTION = "symbol,ex_date,kind,old_shares,new_shares,source\n"
CONFIG = Path("config/universe.yaml")


@pytest.fixture
def batch(tmp_path: Path) -> dict:
    file = tmp_path / "day.csv"
    file.write_text(HEADER + ROW)
    cal = tmp_path / "sessions.csv"
    cal.write_text("date\n2025-06-19\n2025-06-20\n")
    return dict(files=[file], calendar=cal, config=CONFIG, root=tmp_path / "out")


def test_full_pilot(batch: dict) -> None:
    symbols = universe(CONFIG)
    assert len(symbols) == 20
    file = batch["files"][0]
    file.write_text(
        HEADER
        + "".join(ROW.replace("TCS", s) for s in symbols)
        + ROW.replace(",EQ,", ",BE,")
        + ROW.replace("TCS", "OTHER")
    )
    archive = file.with_suffix(".zip")
    with zipfile.ZipFile(archive, "w") as z:
        z.write(file, file.name)
    batch["files"] = [archive, archive]
    out = build(**batch)
    assert build(**batch) == out
    manifest = json.loads((out / "manifest.json").read_text())
    assert (
        batch["root"] / "raw" / manifest["bhavcopies"][0]
    ).read_bytes() == archive.read_bytes()
    assert not (out / "adjusted_prices.parquet").exists()
    with duckdb.connect(str(out / "market.duckdb"), read_only=True) as db:
        assert db.sql("select count(*),sum(volume) from raw_prices").fetchone() == (
            20,
            2460,
        )
        assert db.sql("select count(*) from missing_sessions").fetchone() == (20,)
        pd.testing.assert_frame_equal(
            db.sql("select * from raw_prices order by symbol").df(date_as_object=True),
            pd.read_parquet(out / "raw_prices.parquet"),
        )


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "wrong\n",
        HEADER + ROW + ROW,
        HEADER + ROW.replace("110", "95"),
        HEADER + ROW.replace("105", "111"),
        HEADER + ROW.replace("100", "0"),
        HEADER + ROW.replace("100", "inf"),
        HEADER + ROW.replace("123", "-1"),
        HEADER + ROW.replace("123", "1.5"),
        HEADER + ROW.replace("123", ""),
        HEADER + ROW.replace("06-19", "06-21"),
        HEADER + ROW.replace("CM", "FO"),
        HEADER + ROW.rstrip() + ",extra",
    ],
)
def test_invalid(batch: dict, bad: str) -> None:
    file = batch["files"][0]
    file.write_text(bad)
    with pytest.raises(ValueError):
        build(**batch)
    assert (
        next((batch["root"] / "raw").glob("*/day.csv")).read_bytes()
        == file.read_bytes()
    )
    assert not (batch["root"] / "processed").exists()


def test_adjust(batch: dict) -> None:
    file = batch["files"][0]
    second = file.with_name("second.csv")
    second.write_text(HEADER + ROW.replace("06-19", "06-20"))
    batch["files"].append(second)
    actions = file.with_name("actions.csv")
    actions.write_text(ACTION + "TCS,2025-06-20,split,1,2,fixture\n")
    out = build(**batch, actions=actions)
    assert pd.read_parquet(out / "raw_prices.parquet").close.tolist() == [105, 105]
    adj = pd.read_parquet(out / "adjusted_prices.parquet")
    assert adj.close.tolist() == [52.5, 105]
    assert adj.volume.tolist() == [246, 123]
    actions.write_text(ACTION + "TCS,2025-06-20,bonus,1,2,\n")
    with pytest.raises(ValueError):
        build(**batch, actions=actions)


def test_corrupt_zip(batch: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    archive = batch["files"][0].with_suffix(".zip")
    archive.write_bytes(b"broken")
    monkeypatch.setattr(
        "sys.argv",
        [
            "equityengine",
            str(archive),
            "--root",
            str(batch["root"]),
            "--calendar",
            str(batch["calendar"]),
        ],
    )
    assert main() == 1


def test_cross_file_duplicate(batch: dict) -> None:
    file = batch["files"][0]
    other = file.with_name("other.csv")
    other.write_text(HEADER + ROW.replace("105", "104"))
    batch["files"].append(other)
    with pytest.raises(ValueError, match="Duplicate"):
        build(**batch)


def test_compound_and_complete_calendar(batch: dict) -> None:
    file = batch["files"][0]
    config = file.with_name("one.yaml")
    config.write_text("series: EQ\nsymbols: [TCS]")
    batch["config"] = config
    for day in ["20", "23"]:
        other = file.with_name(day + ".csv")
        other.write_text(HEADER + ROW.replace("06-19", "06-" + day))
        batch["files"].append(other)
    batch["calendar"].write_text("date\n2025-06-19\n2025-06-20\n2025-06-23\n")
    ledger = file.with_name("events.csv")
    ledger.write_text(
        ACTION + "TCS,2025-06-20,split,1,2,test\nTCS,2025-06-23,bonus,1,3,test\n"
    )
    out = build(**batch, actions=ledger)
    assert pd.read_parquet(out / "missing_sessions.parquet").empty
    assert pd.read_parquet(
        out / "adjusted_prices.parquet"
    ).volume.tolist() == pytest.approx([738, 369, 123])
    assert pd.read_parquet(
        out / "adjusted_prices.parquet"
    ).close.tolist() == pytest.approx([17.5, 35, 105])


@pytest.mark.parametrize(
    "kind,old,new,scale", [("split", 1, 2, 0.5), ("bonus", 2, 3, 2 / 3)]
)
def test_adjusted_units_and_sources(
    batch: dict, kind: str, old: int, new: int, scale: float
) -> None:
    first = batch["files"][0]
    first.write_text(HEADER + ROW + ROW.replace("TCS", "ITC").replace("001,", "002,"))
    last = first.with_name("last.csv")
    last.write_text(HEADER + ROW.replace("06-19", "06-23"))
    batch["files"].append(last)
    batch["calendar"].write_text("date\n2025-06-19\n2025-06-20\n2025-06-23\n")
    actions = first.with_name("events.csv")
    actions.write_text(ACTION + f"TCS,2025-06-20,{kind},{old},{new},fixture\n")
    originals = {
        p: p.read_bytes() for p in [first, last, actions, batch["calendar"], CONFIG]
    }
    out = build(**batch, actions=actions)
    batch["files"].reverse()
    assert build(**batch, actions=actions) == out
    for path, data in originals.items():
        assert path.read_bytes() == data
        assert next((batch["root"] / "raw").glob("*/" + path.name)).read_bytes() == data
    raw = pd.read_parquet(out / "raw_prices.parquet")
    adj = pd.read_parquet(out / "adjusted_prices.parquet")
    assert raw.symbol.tolist() == ["ITC", "TCS", "TCS"]
    assert raw.volume.tolist() == [123] * 3
    assert adj.price_factor.tolist() == pytest.approx([1, scale, 1])
    for col, value in zip(
        ["open", "high", "low", "close"], [100, 110, 90, 105], strict=True
    ):
        assert raw[col].tolist() == [value] * 3
        assert adj[col].tolist() == pytest.approx([value, value * scale, value])
        assert (adj[col] * adj.volume).tolist() == pytest.approx([value * 123] * 3)
    assert adj.volume.tolist() == pytest.approx([123, 123 / scale, 123])
    gaps = pd.read_parquet(out / "missing_sessions.parquet")
    assert gaps.loc[gaps.symbol == "TCS", "date"].astype(str).tolist() == ["2025-06-20"]
    with duckdb.connect(str(out / "market.duckdb"), read_only=True) as db:
        assert db.sql(
            "select volume from adjusted_prices order by date,symbol"
        ).fetchall() == [(v,) for v in adj.volume]


@pytest.mark.parametrize(
    "event,reason",
    [
        ("TCS,2025-06-20,split,1,2,x", "beyond observed"),
        ("TCS,2025-06-21,split,1,2,x", "Unsupported"),
        ("TCS,2025-06-19,dividend,1,2,x", "Unsupported"),
        ("TCS,2025-06-19,bonus,2,1,x", "increased"),
        ("TCS,2025-06-19,bonus,0,1,x", "increased"),
        ("TCS,2025-06-19,split,1,2,x\nTCS,2025-06-19,bonus,1,2,y", "ambiguous"),
    ],
)
def test_bad_event(batch: dict, event: str, reason: str) -> None:
    ledger = batch["calendar"].with_name("actions.csv")
    ledger.write_text(ACTION + event + "\n")
    with pytest.raises(ValueError, match=reason):
        build(**batch, actions=ledger)


@pytest.mark.parametrize(
    "name", ["manifest.json", "market.duckdb", "raw_prices.parquet", "checksums.json"]
)
def test_corrupt_snapshot(batch: dict, name: str) -> None:
    out = build(**batch)
    (out / name).write_bytes(b"damaged")
    with pytest.raises(ValueError, match="integrity"):
        build(**batch)


def test_manifest_and_archive(batch: dict) -> None:
    import hashlib

    out = build(**batch)
    metadata = (out / "manifest.json").read_bytes()
    assert hashlib.sha256(metadata).hexdigest() == out.name
    manifest = json.loads(metadata)
    source = Path("src/equityengine/corporate_actions.py")
    assert (
        manifest["source_sha256"][source.name]
        == hashlib.sha256(source.read_bytes()).hexdigest()
    )
    archived = batch["root"] / "raw" / manifest["bhavcopies"][0]
    archived.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Archive mismatch"):
        build(**batch)
    assert archived.read_bytes() == b"corrupt"


@pytest.mark.parametrize(
    "sessions", ["", "2025-06-19\n2025-06-19", "2025-02-30", "2025-6-19"]
)
def test_bad_calendar(batch: dict, sessions: str) -> None:
    batch["calendar"].write_text("date\n" + sessions + "\n")
    with pytest.raises(ValueError):
        build(**batch)
