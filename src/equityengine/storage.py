"""Publish completed datasets by directory rename."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


def publish(root: Path, manifest: dict, frames: dict[str, pd.DataFrame]) -> Path:
    """Write immutable Parquet files and a portable DuckDB copy."""
    metadata = json.dumps(manifest, sort_keys=True, indent=2).encode()
    target = root / hashlib.sha256(metadata).hexdigest()
    if target.exists():
        return target
    root.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(dir=root))
    try:
        (stage / "manifest.json").write_bytes(metadata)
        with duckdb.connect(str(stage / "market.duckdb")) as db:
            for name, frame in frames.items():
                path = stage / f"{name}.parquet"
                schema = (
                    pa.schema([("date", pa.date32()), ("symbol", pa.string())])
                    if name == "missing_sessions"
                    else None
                )
                pq.write_table(
                    pa.Table.from_pandas(frame, schema=schema, preserve_index=False),
                    path,
                )
                db.read_parquet(str(path)).create(name)
        stage.rename(target)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return target
