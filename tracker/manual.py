"""python -m tracker ingest-manual <site> <type> <url> <file.txt>

Stores text the user saved by hand (data/manual/) as a page with source=manual, method=manual,
the URL it came from and fetched_at (= ingest time; the file's save time goes in manual_note).
The URL becomes the site's manual URL for that doc type in pilot_sites.csv + sites.csv (marked
"manual"), then extract runs on everything. Manual text wins over fetched copies of that URL.
"""
from __future__ import annotations

import hashlib
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from . import config as C
from .csvio import read_csv, write_csv
from .db import connect, now
from .fetch import slug

MANUAL_DIR = C.DATA / "manual"
DOC_COLS = {"terms": ("terms_url_manual", "terms_url"),
            "seller": ("seller_url_manual", "seller_agreement_url"),
            "privacy": ("privacy_url_manual", "privacy_url")}


def clean(text: str) -> str:
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in text.replace("\r\n", "\n").split("\n")]
    out, blank = [], False
    for ln in lines:
        if not ln:
            blank = True
            continue
        out.append(ln)
        blank = False
    return "\n".join(out) + "\n"


def ingest(site: str, doc: str, url: str, file: str) -> None:
    if doc not in DOC_COLS:
        raise SystemExit(f"type must be one of {', '.join(DOC_COLS)}")
    if not re.match(r"https?://", url):
        raise SystemExit("url must start with http:// or https://")
    src = Path(file)
    if not src.is_absolute() and not src.exists():
        src = MANUAL_DIR / file
    src = src.resolve()
    if MANUAL_DIR.resolve() not in src.parents:
        raise SystemExit(f"file must be inside {MANUAL_DIR.relative_to(C.ROOT)}")
    if not src.exists():
        raise SystemExit(f"file not found: {src}")
    pilot = read_csv(C.PILOT_CSV)
    names = {r["site"].lower(): r["site"] for r in pilot}
    if site.lower() not in names:
        raise SystemExit(f"unknown site {site!r}; known: {', '.join(sorted(names.values()))}")
    site = names[site.lower()]

    raw = src.read_bytes()
    text = clean(raw.decode("utf-8-sig", errors="replace"))
    chash = hashlib.sha256(raw).hexdigest()
    d = C.RAW / slug(site)
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{doc}_manual_{chash[:12]}"
    shutil.copy2(src, d / (stem + ".orig.txt"))
    (d / (stem + ".txt")).write_text(text, encoding="utf-8")
    text_len = len(text)
    ok = text_len >= C.MIN_LEGAL_TEXT
    saved = datetime.fromtimestamp(src.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    con = connect()
    cur = con.execute(
        """INSERT INTO pages (site, doc_type, url, final_url, source, fetched_at, http_status, content_type,
           content_hash, method, raw_path, text_path, text_len, ok, error)
           VALUES (?,?,?,?, 'manual', ?, NULL, 'text/plain', ?, 'manual', ?, ?, ?, ?, ?)""",
        (site, doc, url, url, now(), chash, str((d / (stem + ".orig.txt")).relative_to(C.ROOT)),
         str((d / (stem + ".txt")).relative_to(C.ROOT)), text_len, int(ok),
         None if ok else f"thin text ({text_len} chars) in manual file"))
    con.commit()
    note = f"{doc}: text ingested manually from data/manual/{src.name} (file saved {saved})"
    for path, col in ((C.PILOT_CSV, DOC_COLS[doc][0]), (C.SITES_CSV, None)):
        rows = read_csv(path)
        cols = list(rows[0].keys())
        for r in rows:
            if r["site"] != site:
                continue
            if col:
                r[col] = url
            else:
                r[DOC_COLS[doc][1]] = url
                parts = [p for p in r["url_status"].split("; ") if not p.startswith(f"{doc}:")]
                r["url_status"] = "; ".join(parts + [f"{doc}:manual"])
            if doc in (r.get("incomplete_docs") or "").split(","):
                r["incomplete_docs"] = ",".join(x for x in r["incomplete_docs"].split(",") if x != doc)
            if note not in r.get("manual_note", ""):
                r["manual_note"] = "; ".join(filter(None, [r.get("manual_note", ""), note]))
        write_csv(path, cols, rows)
    print(f"ingest-manual: {site} [{doc}] {url} <- {src.name}: {text_len:,} chars, "
          f"{'ok' if ok else 'THIN (<1500 chars)'}; page id {cur.lastrowid}")
    from . import extract
    extract.run()
