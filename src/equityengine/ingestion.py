"""Archive original bytes before attempting strict CSV decoding."""

import csv
import hashlib
import io
import zipfile
from pathlib import Path

import pandas as pd


def preserve(path: Path, root: Path) -> Path:
    data = path.read_bytes()
    target = root / hashlib.sha256(data).hexdigest() / path.name
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        if target.read_bytes() != data:
            raise ValueError(f"Archive mismatch: {target}")
    return target


def table(path: Path) -> pd.DataFrame:
    """Read a CSV or a single CSV member without extracting paths."""
    data = path.read_bytes()
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = [m for m in archive.infolist() if not m.is_dir()]
            if (
                len(members) != 1
                or not members[0].filename.lower().endswith(".csv")
                or members[0].file_size > 50_000_000
            ):
                raise ValueError("Expected one CSV of at most 50 MB")
            data = archive.read(members[0])
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    header = [s.strip() for s in next(rows, [])]
    if not header or len(set(header)) != len(header):
        raise ValueError(f"Empty or duplicate header in {path}")
    records = []
    for row in rows:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"{path} line {rows.line_num}: wrong field count")
        records.append([s.strip() for s in row])
    return pd.DataFrame(records, columns=header)


def require(frame: pd.DataFrame, fields: list[str]) -> None:
    missing = set(fields) - set(frame)
    if missing:
        raise ValueError(f"Missing fields: {sorted(missing)}")
