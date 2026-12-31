"""Synthetic offline evidence. No fixture represents a genuine market price."""

import hashlib
import json
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from equityengine.events import classify
from equityengine.review import review, template
from equityengine.sessions import calendar_2025, validate_calendar

CONFIG = Path("config/universe.yaml")
HEADER = (
    "TradDt,Sgmt,Src,TckrSymb,SctySrs,ISIN,OpnPric,HghPric,LwPric,ClsPric,TtlTradgVol\n"
)


def listing(sid: str, symbol: str, **kw) -> dict:
    r = dict(
        security_id=sid,
        symbol=symbol,
        series="EQ",
        isin=f"INE0000000{sid[1:]}",
        state="active",
        valid_from="2025-01-01",
        valid_to="",
        known_from="2024-12-01T10:00:00Z",
        known_to="",
        evidence="synthetic",
    )
    return r | kw


def event(sid: str, ex: str, subject: str, child: str = "") -> dict:
    return dict(
        event_id=sid + ex,
        security_id=sid,
        ex_date=ex,
        subject=subject,
        child_id=child,
        reviewed=True,
        source="synthetic",
    )


@pytest.fixture
def plan(tmp_path: Path) -> dict:
    data = template(CONFIG)
    data["history"] = [listing(sid, s) for s, sid in data["pilot"].items()]
    return data


def archive(
    base: Path, data: dict, day: str, rows: list[dict], revision: int = 1
) -> dict:
    content = HEADER + "".join(
        f"{day},CM,NSE,{r['symbol']},{r['series']},{r['isin']},10,12,9,11,123\n"
        for r in rows
    )
    p = base / f"{day}-{revision}.csv"
    p.write_bytes(content.encode())
    item = dict(
        date=day,
        revision=revision,
        file=p.name,
        url="https://synthetic.invalid/" + p.name,
        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        size=p.stat().st_size,
        supersedes="",
        decision="selected",
        reason="",
    )
    data["sources"].append(item)
    return item


def run(base: Path, data: dict, name: str = "out") -> Path:
    p = base / "synthetic.json"
    p.write_text(json.dumps(data))
    return review(p, base / name)


def test_calendar(plan: dict) -> None:
    days = calendar_2025().set_index("date")
    assert len(days) == 365 and days.is_open.sum() == 249
    assert days.session_type.value_counts().to_dict() == {
        "regular": 247,
        "budget": 1,
        "muhurat": 1,
        "weekend": 103,
        "holiday": 13,
    }
    assert {"2025-02-01", "2025-10-21"} <= set(plan["sessions"])
    for wrong in ["2025-10-22", "2025-01-05", plan["sessions"][1]]:
        with pytest.raises(ValueError, match="exact 249"):
            validate_calendar([wrong] + plan["sessions"][1:])


def test_year_and_replay(tmp_path: Path, plan: dict) -> None:
    for key in plan["sessions"]:
        archive(tmp_path, plan, key, plan["history"])
    pilot = plan["pilot"]
    plan["events"] = [
        event(pilot["ITC"], "2025-01-06", "Demerger", "ITCHOTELS"),
        event(pilot["HINDUNILVR"], "2025-12-05", "Demerger", "KWIL"),
        event(pilot["HDFCBANK"], "2025-08-26", "Bonus 1:1"),
        event(pilot["INFY"], "2025-11-14", "Buy Back"),
        event(pilot["ITC"], "2025-02-12", "Interim Dividend - Rs 6.50 Per Share"),
    ]
    first = run(tmp_path, plan)
    for key in ["events", "history", "sessions", "sources"]:
        plan[key].reverse()
    second = run(tmp_path, plan, "independent")
    assert first.name == second.name
    assert (first / "manifest.json").read_bytes() == (
        second / "manifest.json"
    ).read_bytes()
    with duckdb.connect(str(first / "market.duckdb"), read_only=True) as db:
        for f in first.glob("*.parquet"):
            pd.testing.assert_frame_equal(
                pd.read_parquet(f), pd.read_parquet(second / f.name), check_exact=True
            )
            assert db.sql(f"select count(*) from {f.stem}").fetchone()[0] == len(
                pd.read_parquet(f)
            )
        assert db.sql(
            "select status,count(*) from coverage group by status"
        ).fetchall() == [("observed", 4980)]
        assert db.sql(
            "select count(distinct (security_id,date)) from coverage"
        ).fetchone() == (4980,)
        assert db.sql(
            "select count(*) from event_ledger where boundary_blocked and treatment='unsupported'"
        ).fetchone() == (4,)
        assert db.sql(
            "select kind,old_shares,new_shares from event_ledger where treatment='applied_share_units'"
        ).fetchall() == [("bonus", 1, 2)]
        assert db.sql(
            "select close,volume from reviewed_share_units where symbol='HDFCBANK' and date in ('2025-08-25','2025-08-26') order by date"
        ).fetchall() == [(5.5, 246), (11, 123)]
        assert db.sql(
            "select distinct close,volume from reviewed_share_units where symbol!='HDFCBANK'"
        ).fetchall() == [(11, 123)]
        assert db.sql("select distinct close,volume from raw_prices").fetchall() == [
            (11, 123)
        ]


def test_status_grid(tmp_path: Path, plan: dict) -> None:
    rows = plan["history"]
    for r, state in zip(
        rows,
        ["not_yet_listed", "delisted", "suspended", "documented_no_trade", "suspended"],
    ):
        r["state"] = state
    rows[5]["series"] = "BE"
    rows[6]["known_from"] = ""
    rows[7]["known_from"] = "2025-01-01T19:00:00Z"
    rows[8]["known_to"] = "2025-01-01T00:00:00Z"
    rows.append(rows[9].copy())
    rows[11]["isin"] = rows[10]["isin"]
    archive(
        tmp_path,
        plan,
        "2025-01-01",
        [rows[4], rows[5], rows[13], rows[14] | {"isin": "INE999999999"}],
    )
    out = run(tmp_path, plan)
    df = pd.read_parquet(out / "coverage.parquet")
    assert len(df) == 4980
    assert (df.status == "missing_archive").sum() == 248 * 20
    first = df.iloc[:20]
    assert first.status.tolist()[:15] == [
        "not_yet_listed",
        "delisted",
        "suspended",
        "documented_no_trade",
        "unexpected_observation",
        "other_series",
        *(["unknown_identity"] * 6),
        "expected_but_missing",
        "observed",
        "unknown_identity",
    ]
    assert first.reason.iloc[14] == "isin_or_symbol_conflict"
    plan["as_of"] = "2026-01-01T00:00:00Z"
    assert (
        pd.read_parquet(run(tmp_path, plan) / "coverage.parquet").status.iloc[7]
        == "expected_but_missing"
    )


def test_transitions(tmp_path: Path, plan: dict) -> None:
    original = plan["history"].pop(0)
    dates = plan["sessions"][:6]
    for i, state in enumerate(
        ["not_yet_listed", "active", "suspended", "active", "delisted"]
    ):
        row = original | dict(valid_from=dates[i], valid_to=dates[i + 1], state=state)
        if i == 1:
            row.update(symbol="OLD", isin="INE999999999")
        plan["history"].append(row)
        archive(
            tmp_path, plan, dates[i], [row] if i in (1, 3) else [plan["history"][0]]
        )
    df = pd.read_parquet(run(tmp_path, plan) / "coverage.parquet")
    sample = df[df.security_id == original["security_id"]]
    assert sample.status.tolist()[:5] == [
        "not_yet_listed",
        "observed",
        "suspended",
        "observed",
        "delisted",
    ]
    assert sample.symbol.iloc[1] == "OLD"


def test_revisions(tmp_path: Path, plan: dict) -> None:
    key = plan["sessions"][0]
    first = archive(tmp_path, plan, key, plan["history"][:1])
    second = archive(tmp_path, plan, key, plan["history"][:1], 2)
    with pytest.raises(ValueError, match="Duplicate file"):
        run(tmp_path, plan)
    plan["sources"].pop()
    second = archive(tmp_path, plan, key, plan["history"][:2], 2)
    with pytest.raises(ValueError, match="Competing"):
        run(tmp_path, plan)
    first.update(decision="superseded", reason="synthetic correction")
    second.update(supersedes=first["sha256"], reason="reviewed correction")
    out = run(tmp_path, plan)
    assert run(tmp_path, plan) == out
    assert len(pd.read_parquet(out / "raw_prices.parquet")) == 2
    for item in [first, second]:
        assert (
            tmp_path / "out" / "raw" / item["sha256"] / item["file"]
        ).read_bytes() == (tmp_path / item["file"]).read_bytes()
    (tmp_path / second["file"]).unlink()
    changed = run(tmp_path, plan)
    assert out != changed
    assert (
        pd.read_parquet(changed / "coverage.parquet").status.eq("missing_archive").all()
    )


@pytest.mark.parametrize(
    "case",
    ["size", "digest", "duplicate", "zip", "html", "wrong_date", "rejected", "ohlc"],
)
def test_rejections(tmp_path: Path, plan: dict, case: str) -> None:
    rows = plan["history"][:1]
    item = archive(
        tmp_path, plan, "2025-01-01", rows * 2 if case == "duplicate" else rows
    )
    p = tmp_path / item["file"]
    if case == "zip":
        p = p.with_suffix(".zip")
        item["file"] = p.name
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("a.csv", "invalid")
            z.writestr("b.csv", "invalid")
    if case == "html":
        p.write_text("<html>error</html>")
    if case == "ohlc":
        p.write_bytes(p.read_bytes().replace(b",10,", b",0,"))
    if case == "wrong_date":
        item["date"] = "2025-01-02"
    if case == "rejected":
        item.update(decision="rejected", reason="manual")
    item["sha256"] = (
        "0" * 64 if case == "digest" else hashlib.sha256(p.read_bytes()).hexdigest()
    )
    item["size"] = p.stat().st_size + int(case == "size")
    out = run(tmp_path, plan)
    assert (
        pd.read_parquet(out / "coverage.parquet").status.eq("rejected_archive").sum()
        == 20
    )
    assert pd.read_parquet(out / "raw_prices.parquet").empty


def test_event_safety(tmp_path: Path, plan: dict) -> None:
    assert classify("Split 5 for 1") == ("split", 1, 5)
    assert classify("Bonus 1:3") == ("bonus", 3, 4)
    assert classify("Bonus 1:1 and dividend")[1:] == (None, None)
    sid = plan["pilot"]["ITC"]
    plan["events"] = [
        event(sid, "2025-01-06", "Demerger", "ITCHOTELS"),
        event(sid, "2025-02-12", "Bonus 1:1") | {"reviewed": False},
    ]
    archive(tmp_path, plan, "2025-02-13", plan["history"])
    out = run(tmp_path, plan)
    assert not (out / "reviewed_share_units.parquet").exists()
    assert pd.read_parquet(out / "event_ledger.parquet").treatment.tolist() == [
        "unsupported",
        "unreviewed",
    ]


def test_parallel_series_and_unknown_history(tmp_path: Path, plan: dict) -> None:
    row = plan["history"][0]
    item = archive(tmp_path, plan, "2025-06-23", [row, row | {"series": "T0"}])
    file = tmp_path / item["file"]
    lines = file.read_bytes().splitlines(keepends=True)
    lines[2] = lines[2].replace(b",11,", b",7,")
    file.write_bytes(b"".join(lines))
    item.update(
        sha256=hashlib.sha256(file.read_bytes()).hexdigest(), size=file.stat().st_size
    )
    out = run(tmp_path, plan)
    assert pd.read_parquet(out / "coverage.parquet").status.eq("observed").sum() == 1
    assert pd.read_parquet(out / "other_series.parquet").series.tolist() == ["T0"]
    assert pd.read_parquet(out / "raw_prices.parquet").close.tolist() == [11]
    plan["history"] = []
    out = run(tmp_path, plan)
    assert (
        pd.read_parquet(out / "coverage.parquet").status.eq("unknown_identity").sum()
        == 20
    )


def test_empty_review(tmp_path: Path, plan: dict) -> None:
    out = run(tmp_path, plan)
    assert (
        pd.read_parquet(out / "coverage.parquet").status.eq("missing_archive").sum()
        == 4980
    )
    assert (
        pd.read_parquet(out / "sessions.parquet").archive_status.eq("closed").sum()
        == 116
    )


def test_ambiguous_and_late_events(tmp_path: Path, plan: dict) -> None:
    sid = plan["pilot"]["ITC"]
    plan["events"] = [
        event(sid, "2025-01-06", "Bonus 1:1"),
        event(sid, "2025-01-06", "Demerger") | {"event_id": "other"},
        event(sid, "2025-11-14", "Split 5 for 1"),
    ]
    archive(tmp_path, plan, "2025-06-19", plan["history"])
    out = run(tmp_path, plan)
    assert not (out / "reviewed_share_units.parquet").exists()
    assert set(pd.read_parquet(out / "event_ledger.parquet").treatment) == {
        "unsupported",
        "eligible",
        "ambiguous",
    }


def test_json_decision_collision(tmp_path: Path) -> None:
    plan = tmp_path / "plan.json"
    plan.write_text('{"version":1,"version":1}')
    with pytest.raises(ValueError, match="Duplicate JSON"):
        review(plan, tmp_path)
