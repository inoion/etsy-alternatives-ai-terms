"""Wayback history, reduced scope (python -m tracker wayback): terms + seller pages only.

Targets: the snapshot nearest BEFORE (on or before) 2023-01-01, 2024-01-01, 2025-01-01, 2026-01-01 and 2026-10-01
(before Etsy's change); if none exists before a target, the first one after it (within 180 days, marked "after").
Sites proposed as group A or D get quarterly targets (2023-01-01 ... 2026-10-01).
One CDX query per URL (status 200, HTML, collapsed by content digest), then one fetch per chosen snapshot.
Small snapshots (< 60% of the URL's largest capture) are skipped: they are usually bot walls / error stubs.
archive.org: max 1 request per second, retries with exponential backoff on 429/5xx/network errors.
Progress goes to data/wayback_history.log; results to the pages table (source='wayback', method='wayback')
and the summary to data/wayback_history.md (python -m tracker wayback-report rebuilds it from the database).
"""
from __future__ import annotations

import asyncio
import hashlib
import re
from datetime import datetime, timedelta

import httpx

from . import config as C
from .csvio import read_csv
from .db import connect, log_failure, now
from .fetch import slug
from .textclean import html_to_text

CDX = "https://web.archive.org/cdx/search/cdx"
INTERVAL = 1.0
LOG = C.DATA / "wayback_history.log"
YEARLY = ["20230101", "20240101", "20250101", "20260101", "20261001"]
QUARTERLY = [f"{y}{m}01" for y in (2023, 2024, 2025, 2026) for m in ("01", "04", "07", "10")]
DOCS = (("terms", "terms_url"), ("seller", "seller_agreement_url"))


def log(msg: str) -> None:
    line = f"{now()} {msg}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


class Archive:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=90, follow_redirects=True, headers={"User-Agent": C.USER_AGENT})
        self.last = 0.0
        self.requests = 0

    async def get(self, endpoint: str, **params):
        for attempt in range(6):
            loop = asyncio.get_running_loop()
            wait = self.last + INTERVAL - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)
            self.last = loop.time()
            self.requests += 1
            try:
                r = await self.client.get(endpoint, params=params or None)
                if r.status_code in (429, 500, 502, 503, 504):
                    back = 5 * 2 ** attempt
                    log(f"  archive.org {r.status_code}; retry {attempt + 1} in {back}s")
                    await asyncio.sleep(back)
                    continue
                return r
            except httpx.HTTPError as e:
                back = 5 * 2 ** attempt
                log(f"  network error {type(e).__name__}; retry {attempt + 1} in {back}s")
                await asyncio.sleep(back)
        return None

    async def close(self):
        await self.client.aclose()


def pick(rows: list[tuple[str, int]], targets: list[str]) -> list[tuple[str, str, str]]:
    """[(target, timestamp, 'before'|'after')] - nearest on/before the target, else first after (<=180 d)."""
    if not rows:
        return []
    biggest = max(n for _, n in rows)
    full = sorted(ts for ts, n in rows if n >= 0.6 * biggest)
    out = []
    for t in targets:
        before = [ts for ts in full if ts[:8] <= t]
        if before:
            out.append((t, before[-1], "before"))
            continue
        limit = (datetime.strptime(t, "%Y%m%d") + timedelta(days=180)).strftime("%Y%m%d")
        after = [ts for ts in full if t < ts[:8] <= limit]
        if after:
            out.append((t, after[0], "after"))
    return out


def store(con, site, doc, url, ts, html, method: str = "wayback") -> int:
    content = html.encode("utf-8")
    chash = hashlib.sha256(content).hexdigest()
    d = C.RAW / slug(site)
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{doc}_{method}_{ts}_{chash[:8]}"
    (d / (stem + ".html")).write_bytes(content)
    text = html_to_text(html)
    (d / (stem + ".txt")).write_text(text, encoding="utf-8")
    ok = len(text) >= C.MIN_LEGAL_TEXT
    cur = con.execute(
        """INSERT INTO pages (site, doc_type, url, final_url, source, snapshot_ts, fetched_at, http_status,
           content_type, content_hash, method, raw_path, text_path, text_len, ok, error)
           VALUES (?,?,?,?, 'wayback', ?, ?, 200, 'text/html', ?, ?, ?, ?, ?, ?, ?)""",
        (site, doc, url, f"https://web.archive.org/web/{ts}/{url}", ts, now(), chash, method,
         str((d / (stem + ".html")).relative_to(C.ROOT)), str((d / (stem + ".txt")).relative_to(C.ROOT)),
         len(text), int(ok), None if ok else f"thin text ({len(text)} chars) in Wayback copy"))
    con.commit()
    return cur.lastrowid


async def run_site(ar: Archive, con, s: dict, quarterly: bool) -> None:
    targets = QUARTERLY if quarterly else YEARLY
    for doc, col in DOCS:
        url = s.get(col)
        if not url:
            continue
        r = await ar.get(CDX, url=url, output="json", filter=["statuscode:200", "mimetype:text/html"],
                         fl="timestamp,length", collapse="digest", **{"from": "2022"})
        if r is None or r.status_code != 200:
            log(f"{s['site']} [{doc}] CDX failed ({r.status_code if r is not None else 'no response'}) {url}")
            log_failure(s["site"], doc, url, "wayback", r.status_code if r is not None else None, "wayback",
                        "CDX query failed")
            continue
        data = r.json() if r.text.strip() else []
        rows = [(ts, int(n)) for ts, n in data[1:] if n.isdigit()]
        chosen = pick(rows, targets)
        log(f"{s['site']} [{doc}] {len(rows)} captures since 2022; {len(set(c[1] for c in chosen))} snapshots "
            f"chosen for {len(targets)} targets")
        if not chosen:
            log_failure(s["site"], doc, url, "wayback", None, "wayback", "no Wayback snapshot since 2022")
        for ts in sorted({c[1] for c in chosen}):
            if con.execute("SELECT 1 FROM pages WHERE url=? AND source='wayback' AND snapshot_ts=? AND method='wayback'",
                           (url, ts)).fetchone():
                continue
            rr = await ar.get(f"https://web.archive.org/web/{ts}id_/{url}")
            if rr is None or rr.status_code != 200:
                log(f"  {ts} fetch failed ({rr.status_code if rr is not None else 'no response'})")
                continue
            pid = store(con, s["site"], doc, url, ts, rr.text)
            log(f"  {ts} stored page {pid}")
        con.execute("CREATE TABLE IF NOT EXISTS wayback_targets (site TEXT, doc_type TEXT, url TEXT, target TEXT, "
                    "snapshot_ts TEXT, side TEXT, PRIMARY KEY (site, doc_type, target))")
        for t, ts, side in chosen:
            con.execute("INSERT OR REPLACE INTO wayback_targets VALUES (?,?,?,?,?,?)", (s["site"], doc, url, t, ts, side))
        con.commit()


async def main(only: set[str] | None = None) -> None:
    from .groups import proposed_group
    con = connect()
    sites = [s for s in read_csv(C.SITES_CSV) if not s["url_status"].startswith("skipped")
             and (not only or s["site"].lower() in only)]
    log(f"=== wayback history start: {len(sites)} sites, terms + seller pages, 1 req/s ===")
    ar = Archive()
    try:
        for i, s in enumerate(sites, 1):
            g = proposed_group(con, s)[0]
            log(f"--- [{i}/{len(sites)}] {s['site']} (proposed {g}{', quarterly' if g in ('A', 'D') else ''})")
            await run_site(ar, con, s, g in ("A", "D"))
    finally:
        await ar.close()
    log(f"=== done: {ar.requests} archive.org requests ===")
    from . import history_report
    history_report.run()


def run(only: set[str] | None = None) -> None:
    asyncio.run(main(only))
