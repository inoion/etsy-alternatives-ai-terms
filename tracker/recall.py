"""Recall check list (python -m tracker recall) -> data/recall_check.md

For every site that the keyword rules left in group E, extract.recall_pass stored up to 8 terms/seller
paragraphs matching licen[cs]e|grant|perpetual|irrevocable|sublicens|royalty|worldwide|"your content"|
"user content"|submission. A paragraph is a seller-content licence when it grants (you -> platform) a licence
over your content/submissions with broad/perpetual/use rights; such a site is proposed B.
"""
from __future__ import annotations

from . import config as C
from .csvio import read_csv
from .db import connect
from .groups import doc_state, proposed_group


def run() -> None:
    con = connect()
    L = ["# Recall check: sites left in group E by the keyword rules", "",
         "Pattern: licen[cs]e|grant|perpetual|irrevocable|sublicens|royalty|worldwide|\"your content\"|"
         "\"user content\"|submission (terms + seller pages, up to 8 paragraphs per site; seller-content "
         "licences listed first). SL = seller-content licence (you grant the platform rights over your content).", ""]
    by_site = {}
    for r in con.execute("SELECT * FROM recall_hits ORDER BY id"):
        by_site.setdefault(r["site"], []).append(r)
    for s in read_csv(C.SITES_CSV):
        if s["site"] not in by_site:
            continue
        state, p, why = doc_state(con, s, "terms")
        g, gwhy = proposed_group(con, s)
        hits = by_site[s["site"]]
        n_sl = sum(h["seller_licence"] for h in hits)
        full = "terms fully fetched" if state == "ok" else f"terms NOT fully fetched ({why})"
        L.append(f"## {s['site']} — {full}; proposed now: **{g}** ({gwhy}); {n_sl} seller-content licence "
                 f"paragraph(s) of {len(hits)} listed")
        for h in hits:
            L.append(f"- {'**SL**' if h['seller_licence'] else 'no'} [{h['doc_type']}] ({h['matched']}) "
                     f"\"{h['quote']}\" — {h['url']}")
        L.append("")
    empty = [s["site"] for s in read_csv(C.SITES_CSV) if s["site"] not in by_site
             and not s["url_status"].startswith("skipped")
             and proposed_group(con, s)[0] in ("E1", "E2")]
    if empty:
        L.append("Group E sites with no recall match at all: " + ", ".join(empty))
    text = "\n".join(L)
    (C.DATA / "recall_check.md").write_text(text, encoding="utf-8")
    print(text)
