"""Re-run the text cleaner on saved raw HTML (no network). python -m tracker reclean

A page's text file is rewritten only when the change is purely line breaks / '##' heading markers (same
words in the same order); anything else (e.g. a different decoding) is left alone and counted.
Manual and slice pages are text-only and are never touched.
"""
from __future__ import annotations

from . import config as C
from .db import connect
from .textclean import html_to_text


def run() -> None:
    con = connect()
    changed = same = skipped = 0
    for p in con.execute("""SELECT * FROM pages WHERE text_path IS NOT NULL AND raw_path LIKE '%.html'
                            AND method NOT IN ('manual','slice')""").fetchall():
        tp, rp = C.ROOT / p["text_path"], C.ROOT / p["raw_path"]
        if not tp.exists() or not rp.exists():
            skipped += 1
            continue
        old = tp.read_text(encoding="utf-8")
        new = html_to_text(rp.read_bytes().decode("utf-8", errors="replace"))
        if new == old:
            same += 1
            continue
        if [w for w in new.split() if w != "##"] != [w for w in old.split() if w != "##"]:
            skipped += 1
            continue
        tp.write_text(new, encoding="utf-8")
        con.execute("UPDATE pages SET text_len=? WHERE id=?", (len(new), p["id"]))
        changed += 1
    con.commit()
    print(f"reclean: {changed} text files rejoined, {same} unchanged, {skipped} left alone (not join-only)")
