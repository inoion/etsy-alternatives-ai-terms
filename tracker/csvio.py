"""Safe CSV writing: csv module only (proper quoting), backup before every write, validate after.

write_csv: copy the old file to data/backups/<name>.<UTC stamp>.csv, write to a temp file,
re-read it and check row count + columns, then atomically replace the original.
append_row: append-only logs (failures.csv, render_log.csv) are backed up once per process
(not on every line) and each appended row is checked for the right number of fields.
"""
from __future__ import annotations

import csv
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from . import config as C

BACKUP_DIR = C.DATA / "backups"
_backed_up: set[Path] = set()


class CSVWriteError(RuntimeError):
    pass


def backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dst = BACKUP_DIR / f"{path.stem}.{stamp}{path.suffix}"
    shutil.copy2(path, dst)
    return dst


def write_csv(path: Path, cols: list[str], rows: list[dict], encoding: str = "utf-8") -> int:
    """Write rows (dicts) with exactly `cols`. Raises CSVWriteError (original kept) on any problem.
    encoding="utf-8-sig" writes a BOM so Excel opens accented characters correctly."""
    path = Path(path)
    rows = list(rows)
    for i, r in enumerate(rows):
        extra = [k for k in r if k not in cols]
        if extra:
            raise CSVWriteError(f"{path.name}: row {i} has unknown columns {extra}")
    backup(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding=encoding) as f:
        w = csv.DictWriter(f, cols, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        w.writerows({c: ("" if r.get(c) is None else r.get(c)) for c in cols} for r in rows)
    with tmp.open(encoding=encoding, newline="") as f:
        rd = csv.DictReader(f)
        back = list(rd)
        if rd.fieldnames != cols:
            tmp.unlink()
            raise CSVWriteError(f"{path.name}: header mismatch after write")
    bad = [i for i, r in enumerate(back) if None in r or any(v is None for v in r.values())]
    if len(back) != len(rows) or bad:
        tmp.unlink()
        raise CSVWriteError(f"{path.name}: wrote {len(back)} rows, expected {len(rows)}; bad rows {bad[:5]}")
    os.replace(tmp, path)
    return len(back)


def append_row(path: Path, cols: list[str], row: list) -> None:
    path = Path(path)
    if len(row) != len(cols):
        raise CSVWriteError(f"{path.name}: row has {len(row)} fields, expected {len(cols)}")
    if path not in _backed_up:
        backup(path)
        _backed_up.add(path)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        if new:
            w.writerow(cols)
        w.writerow(row)


def read_csv(path: Path, encoding: str = "utf-8") -> list[dict]:
    with Path(path).open(encoding=encoding, newline="") as f:
        rows = list(csv.DictReader(f))
    bad = [i for i, r in enumerate(rows) if None in r]
    if bad:
        raise CSVWriteError(f"{Path(path).name}: rows {bad[:5]} have extra fields (bad quoting?)")
    return rows


# ---- review CSVs: import only what a person edited after the last export (round 8)
# A CSV written by an export and never edited since must not be read back as edits: database changes made in
# between (e.g. Claude's ai_checked rows) would otherwise be overwritten by the stale file.
_STAMPS = C.ROOT / "review" / ".export_stamps.json"


def mark_exported(path: Path) -> None:
    import json
    stamps = json.loads(_STAMPS.read_text(encoding="utf-8")) if _STAMPS.exists() else {}
    stamps[Path(path).name] = os.path.getmtime(path)
    _STAMPS.parent.mkdir(exist_ok=True)
    _STAMPS.write_text(json.dumps(stamps, indent=1), encoding="utf-8")


def edited_since_export(path: Path) -> bool:
    """True if the file changed after our last export of it (or we never recorded an export)."""
    import json
    if not Path(path).exists():
        return False
    stamps = json.loads(_STAMPS.read_text(encoding="utf-8")) if _STAMPS.exists() else {}
    t = stamps.get(Path(path).name)
    return t is None or os.path.getmtime(path) > t + 1
