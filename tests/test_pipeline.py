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
    assert adj.volume.tolist() == [123, 123]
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
    ).close.tolist() == pytest.approx([17.5, 35, 105])
