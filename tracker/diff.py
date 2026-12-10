"""Text diff between two saved versions of a legal page -> `changes` table + data/diffs/*.diff.

Paragraph-level: each cleaned-text line is one paragraph. A replaced paragraph that is still
similar (ratio >= 0.5) to its counterpart is "changed"; otherwise it is "removed" + "added".
"""
from __future__ import annotations

import csv
import difflib
import re

from . import config as C
from .db import connect, now
from .csvio import read_csv, write_csv
from .extract import best_page, classify, make_quote, sentence_starts

DIFF_DIR = C.DATA / "diffs"


def paragraphs(text_path: str) -> list[str]:
    lines = (C.ROOT / text_path).read_text(encoding="utf-8").splitlines()
    return [re.sub(r"\s+", " ", ln).strip() for ln in lines if ln.strip()]


def quote(par: str) -> str:
    c = classify(par)
    return make_quote(par, c[2] if c else 0)


def sentences(par: str) -> list[str]:
    st = sentence_starts(par)
    return [par[i:j].strip() for i, j in zip(st, st[1:] + [len(par)])]


def changed_quote(old: str, new: str) -> tuple[str, str]:
    """The sentences that differ (sentence-start, <= 40 words); prefer one on a tracked topic.
    One side is "" when a sentence was only added or only removed."""
    so, sn = sentences(old), sentences(new)
    diffs = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, so, sn, autojunk=False).get_opcodes():
        if tag != "equal":
            o = make_quote(so[i1], 0) if i1 < i2 else ""
            n = make_quote(sn[j1], 0) if j1 < j2 else ""
            diffs.append((o, n))
    if not diffs:
        return quote(old), quote(new)
    return next((d for d in diffs if classify(d[0] or d[1])), diffs[0])


def para_changes(old: list[str], new: list[str]) -> list[dict]:
    out = []
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        olds, news = old[i1:i2], new[j1:j2]
        used = set()
        for o in olds:
            match = max(((difflib.SequenceMatcher(None, o, n).ratio(), k) for k, n in enumerate(news)
                         if k not in used), default=(0, None))
            if match[0] >= 0.5:
                used.add(match[1])
                qo, qn = changed_quote(o, news[match[1]])
                out.append({"kind": "changed", "old": qo, "new": qn, "par": news[match[1]]})
            else:
                out.append({"kind": "removed", "old": quote(o), "new": "", "par": o})
        for k, n in enumerate(news):
            if k not in used:
                out.append({"kind": "added", "old": "", "new": quote(n), "par": n})
    return [c for c in out if not c["par"].startswith("## ") or len(c["par"]) > 3]


def diff_versions(site: str, doc: str, old_url: str, new_url: str) -> dict | None:
    con = connect()
    po, pn = best_page(con, old_url), best_page(con, new_url)
    if not po or not pn:
        return None
    old, new = paragraphs(po["text_path"]), paragraphs(pn["text_path"])
    DIFF_DIR.mkdir(parents=True, exist_ok=True)
    path = DIFF_DIR / f"{re.sub(r'[^a-z0-9]+', '_', site.lower())}_{doc}_prev_vs_current.diff"
    path.write_text("\n".join(difflib.unified_diff(old, new, f"previous: {old_url}", f"current: {new_url}",
                                                   lineterm="", n=1)), encoding="utf-8")
    rel = str(path.relative_to(C.ROOT))
    con.execute("DELETE FROM changes WHERE old_page_id=? AND new_page_id=?", (po["id"], pn["id"]))
    con.execute("""INSERT INTO changes (site, doc_type, url, old_page_id, new_page_id, old_hash, new_hash,
                   detected_at, diff_path) VALUES (?,?,?,?,?,?,?,?,?)""",
                (site, doc, new_url, po["id"], pn["id"], po["content_hash"], pn["content_hash"], now(), rel))
    con.commit()
    ch = para_changes(old, new)
    csv_path = path.with_suffix(".csv")
    write_csv(csv_path, ["kind", "old", "new"], [{k: c[k] for k in ("kind", "old", "new")} for c in ch])
    return {"old": po, "new": pn, "changes": ch, "diff_path": rel, "csv_path": str(csv_path.relative_to(C.ROOT)),
            "n_old": len(old), "n_new": len(new)}


def run() -> list[dict]:
    """Diff every site that lists a `<doc>_prev=` URL in extra_urls against its current <doc>."""
    res = []
    cols = {"terms": "terms_url", "seller": "seller_agreement_url", "privacy": "privacy_url"}
    for s in read_csv(C.SITES_CSV):
        for extra in filter(None, (s.get("extra_urls") or "").split(" | ")):
            d, _, u = extra.partition("=")
            d = d.strip()
            if d.endswith("_prev") and s.get(cols.get(d[:-5], "")):
                r = diff_versions(s["site"], d[:-5], u.strip(), s[cols[d[:-5]]])
                if r:
                    res.append({"site": s["site"], "doc": d[:-5], **r})
                    print(f"diff: {s['site']} {d[:-5]}: {len(r['changes'])} paragraph changes -> {r['diff_path']}")
                else:
                    print(f"diff: {s['site']} {d[:-5]}: a version is not fetched; no diff")
    return res
