"""Split a combined legal page into its current documents (python -m tracker slice).

Poshmark serves one Legal Center page (all documents, every past version) at /terms, /privacy and
/terms?poshmark=seller-policy. For each document we keep only the CURRENT version: the first
"## Effective <date>" heading (without "to <date>") after the document's heading, up to the next
"## Effective" or document heading. Region-specific blocks (e.g. "Canada Residents") are dropped
(US English only) and repeated lines are removed. Slices are stored as pages with method='slice'
(they win over the combined page in best_page); the combined raw HTML stays the source of record.
"""
from __future__ import annotations

import hashlib
import re

from . import config as C
from .csvio import read_csv
from .db import connect, now

SLICES = {"Poshmark": {"terms": "Terms of Service", "seller": "Seller Policy", "privacy": "Privacy Policy"}}
URL_COLS = {"terms": "terms_url", "seller": "seller_agreement_url", "privacy": "privacy_url"}
REGION = re.compile(r"^(Canada|Canadian|Australia|Australian|India|Indian|UK|United Kingdom|EU|EEA)"
                    r"( Residents| Users| Members)?$", re.I)
EFFECTIVE = re.compile(r"^## Effective (.+)$")


def doc_headings(lines: list[str]) -> set[str]:
    """Top-level document headings = '## X' lines whose next '##' line (within 20 lines) is '## Effective'."""
    out = set()
    for i, l in enumerate(lines):
        if l.startswith("## ") and not EFFECTIVE.match(l) and l != "## Table of Contents" \
                and not re.match(r"## \d+\.", l):
            nxt = next((x for x in lines[i + 1:i + 21] if x.startswith("## ")), "")
            if EFFECTIVE.match(nxt):
                out.add(l[3:])
    return out


def cut(lines: list[str], heading: str, tops: set[str]) -> tuple[list[str], str, int]:
    """Current version of one document -> (lines, effective date text, region lines dropped)."""
    start = lines.index(f"## {heading}")
    i = start + 1
    while i < len(lines) and not (EFFECTIVE.match(lines[i]) and " to " not in lines[i]):
        if lines[i].startswith("## ") and lines[i][3:] in tops:
            raise ValueError(f"no current version found for {heading}")
        i += 1
    eff = EFFECTIVE.match(lines[i]).group(1)
    out, dropped, skip, seen = [lines[i]], 0, False, set()
    for l in lines[i + 1:]:
        if EFFECTIVE.match(l) or (l.startswith("## ") and l[3:] in tops):
            break
        if REGION.match(l.strip()):
            skip, dropped = True, dropped + 1
            continue
        if skip:
            if len(l.split()) >= 6:
                dropped += 1
                continue
            skip = False
        if len(l.split()) >= 6 and l in seen:
            continue
        seen.add(l)
        out.append(l)
    return out, eff, dropped


def run() -> list[str]:
    con = connect()
    report = []
    for s in read_csv(C.SITES_CSV):
        cfg = SLICES.get(s["site"])
        if not cfg:
            continue
        src = con.execute("SELECT * FROM pages WHERE url=? AND source='live' AND ok=1 AND method!='slice' "
                          "ORDER BY id DESC LIMIT 1", (s["terms_url"],)).fetchone()
        text = (C.ROOT / src["text_path"]).read_text(encoding="utf-8")
        lines = text.split("\n")
        tops = doc_headings(lines)
        heads = [l for l in lines if l.startswith("## ")]
        flat = re.sub(r"\s+", " ", text)
        report += [f"{s['site']} combined page {src['url']} (page id {src['id']}, {src['text_len']:,} chars)",
                   f"  first 200 chars: {flat[:200]!r}",
                   f"  last 200 chars:  {flat[-200:]!r}",
                   f"  '##' section headings: {len(heads)} ({len(set(heads))} distinct); "
                   f"documents: {len(tops)} ({', '.join(sorted(tops))})",
                   f"  versions (Effective headings): {sum(1 for l in lines if EFFECTIVE.match(l))}"]
        for doc, heading in cfg.items():
            url = s.get(URL_COLS[doc])
            if not url:
                continue
            body, eff, dropped = cut(lines, heading, tops)
            stext = "\n".join([f"## {heading}"] + body) + "\n"
            h = hashlib.sha256(stext.encode("utf-8")).hexdigest()
            path = C.RAW / src["text_path"].replace("\\", "/").split("/")[-2] / f"{doc}_slice_{h[:12]}.txt"
            path.write_text(stext, encoding="utf-8")
            rel = str(path.relative_to(C.ROOT))
            same = con.execute("SELECT id FROM pages WHERE url=? AND method='slice' AND content_hash=?",
                               (url, h)).fetchone()
            if same:   # unchanged slice: keep its page id (reviewed clauses point at it)
                report.append(f"  slice [{doc}] '{heading}' effective {eff}: unchanged ({len(stext):,} chars)")
                continue
            con.execute("""INSERT INTO pages (site, doc_type, url, final_url, source, fetched_at, http_status,
                           content_type, content_hash, method, raw_path, text_path, text_len, ok, error)
                           VALUES (?,?,?,?, 'live', ?, ?, ?, ?, 'slice', ?, ?, ?, ?, NULL)""",
                        (s["site"], doc, url, src["final_url"], src["fetched_at"], src["http_status"],
                         src["content_type"], h, src["raw_path"], rel, len(stext),
                         int(len(stext) >= C.MIN_LEGAL_TEXT)))
            report.append(f"  slice [{doc}] '{heading}' effective {eff}: {len(body)} lines, {len(stext):,} chars, "
                          f"{dropped} region-specific lines dropped -> {rel}")
    con.commit()
    print("\n".join(report))
    return report
