"""Fetch every legal URL in data/sites.csv (plain -> basic proxy), plus robots.txt."""
from __future__ import annotations

import asyncio
import csv

from . import config as C
from .csvio import read_csv
from .db import connect
from .fetch import Fetcher
from .extract import site_docs
from .robots import record_robots

URL_COLS = {"terms": "terms_url", "seller": "seller_agreement_url", "privacy": "privacy_url"}


def load_sites(only: set[str] | None = None) -> list[dict]:
    rows = read_csv(C.SITES_CSV)
    return [r for r in rows if not only or r["site"].lower() in only]


async def fetch_legal(f: Fetcher, site: str, doc: str, url: str, lang: str, force: bool):
    row = await f.fetch_page(site, doc, url, stage="collect", lang=lang, force=force)
    if not row["ok"] and site in C.RENDER_SITES:
        row = await f.render_page(site, doc, url, stage="collect")
    return row


async def run(only: set[str] | None = None, force: bool = False) -> None:
    sites = load_sites(only)
    con = connect()
    f = Fetcher(con)
    jobs = []
    sites = [s for s in sites if not s["url_status"].startswith("skipped")]
    for s in sites:
        lang = "en-GB,en;q=0.8" if s["region"] == "UK" else "en-US,en;q=0.8"
        for doc, url in site_docs(s):
            jobs.append(fetch_legal(f, s["site"], doc, url, lang, force))
    try:
        # Approved forced renders first (e.g. Wix terms: sections load with JS), so the small
        # shared pool is spent on the pages the user approved before any automatic fallback.
        for s in sites:
            if s["site"] not in C.RENDER_SITES:
                continue
            want = {d.strip() for d in (s.get("render_docs") or "").split(",") if d.strip()}
            for doc, url in site_docs(s):
                if doc in want:
                    await f.fetch_page(s["site"], doc, url, stage="collect", force=force)
                    await f.render_page(s["site"], doc, url, stage="collect")
        pages = await asyncio.gather(*jobs)
        # robots.txt was fetched during seed/collect via Fetcher.robots_for; record AI rules
        await asyncio.gather(*(record_robots(f, con, s) for s in sites))
    finally:
        await f.close()
    ok = sum(1 for p in pages if p["ok"] and (p["text_len"] or 0) >= C.MIN_LEGAL_TEXT)
    pools = ", ".join(f"{p} {f.pool_used[p]}/{c}" for p, c in C.RENDER_CAPS.items())
    print(f"collect: {ok}/{len(pages)} legal pages with >= 1500 chars; fetch stats {f.stats}; render requests: {pools}")
