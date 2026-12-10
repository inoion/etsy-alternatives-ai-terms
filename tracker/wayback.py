"""Wayback copies used as the CURRENT text of a page we cannot read live (user-approved list only).

Not the history run (that is a later step). For each approved (site, doc):
- find the newest snapshot via the CDX API (status 200, text/html),
- fetch the original bytes (`id_` URL) from web.archive.org,
- store as pages(source='wayback', method='wayback_current', snapshot_ts=...).
A copy is used only if it is complete: >= 1500 chars of text and, for docs listed in
`incomplete_docs`, more than section 1 present. Otherwise it is stored with ok=0 and a reason.
Mercari's legal URLs are unknown (live site blocks us), so they are read from the footer links
of the newest Wayback copy of its home page - links seen on a fetched page, not guessed.
archive.org gets its own slow limit (one request per 5 s).
"""
from __future__ import annotations

import asyncio
import hashlib
import re

import httpx

from . import config as C
from .csvio import read_csv, write_csv
from .db import connect, log_failure, now
from .fetch import slug
from .seed import best, candidates
from .textclean import html_to_text

CDX = "https://web.archive.org/cdx/search/cdx"
INTERVAL = 5.0
MIN_TS = "20260608"   # a "current" copy must be < ~6 months old (from 2026-06-08)
APPROVED = {("Wix", "terms"), ("Mercari", "home"), ("Mercari", "terms"), ("Mercari", "privacy")}
URL_COLS = {"terms": ("terms_url_manual", "terms_url"), "privacy": ("privacy_url_manual", "privacy_url")}


class WB:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60, follow_redirects=True,
                                         headers={"User-Agent": C.USER_AGENT})
        self.last = 0.0
        self.requests = 0

    async def get(self, endpoint, **params):
        loop = asyncio.get_running_loop()
        wait = self.last + INTERVAL - loop.time()
        if wait > 0:
            await asyncio.sleep(wait)
        self.last = loop.time()
        self.requests += 1
        for attempt in range(3):
            try:
                r = await self.client.get(endpoint, params=params or None)
                if r.status_code in (429, 503):
                    await asyncio.sleep(15 * (attempt + 1))
                    continue
                return r
            except httpx.HTTPError:
                await asyncio.sleep(10)
        return None

    async def newest(self, url: str) -> str | None:
        """Newest full-size snapshot: block/stub pages archived from bot walls are much smaller
        than the real page, so skip snapshots under 60% of the largest recent one."""
        r = await self.get(CDX, url=url, output="json", filter=["statuscode:200", "mimetype:text/html"],
                           fl="timestamp,length", collapse="digest", limit="-12")
        if not r or r.status_code != 200 or not r.text.strip():
            return None
        rows = [(ts, int(n)) for ts, n in r.json()[1:] if n.isdigit()]
        if not rows:
            return None
        biggest = max(n for _, n in rows)
        return [ts for ts, n in rows if n >= 0.6 * biggest][-1]

    async def redirect_target(self, url: str) -> str | None:
        """If the URL's newest archived capture is a 301/302, the Location it pointed to."""
        r = await self.get(CDX, url=url, output="json", filter=["statuscode:30[12]"], fl="timestamp",
                           limit="-1")
        if not r or r.status_code != 200 or not r.text.strip() or len(r.json()) < 2:
            return None
        ts = r.json()[-1][0]
        self.client.follow_redirects = False
        try:
            rr = await self.get(f"https://web.archive.org/web/{ts}id_/{url}")
        finally:
            self.client.follow_redirects = True
        loc = rr.headers.get("location", "") if rr is not None else ""
        m = re.search(r"/web/\d+(?:id_)?/(https?://.+)$", loc)
        return m.group(1) if m else None

    async def close(self):
        await self.client.aclose()


def section2(text: str) -> bool:
    return bool(re.search(r"^(## )?(2\.|2\.1\.?|Section 2)\s", text, re.M))


def store(con, site, doc, url, ts, html, incomplete_check) -> dict:
    content = html.encode("utf-8")
    chash = hashlib.sha256(content).hexdigest()
    d = C.RAW / slug(site)
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{doc}_wayback_{ts}_{chash[:8]}"
    (d / (stem + ".html")).write_bytes(content)
    text = html_to_text(html)
    (d / (stem + ".txt")).write_text(text, encoding="utf-8")
    reason = ""
    if doc != "home" and len(text) < C.MIN_LEGAL_TEXT:
        reason = f"thin text ({len(text)} chars) in Wayback copy"
    elif incomplete_check and not section2(text):
        reason = f"Wayback copy incomplete too ({len(text)} chars; no section 2)"
    con.execute(
        """INSERT INTO pages (site, doc_type, url, final_url, source, snapshot_ts, fetched_at, http_status,
           content_type, content_hash, method, raw_path, text_path, text_len, ok, error)
           VALUES (?,?,?,?, 'wayback', ?, ?, 200, 'text/html', ?, 'wayback_current', ?, ?, ?, ?, ?)""",
        (site, doc, url, f"https://web.archive.org/web/{ts}/{url}", ts, now(), chash,
         str((d / (stem + ".html")).relative_to(C.ROOT)), str((d / (stem + ".txt")).relative_to(C.ROOT)),
         len(text), 0 if reason else 1, reason or None))
    con.commit()
    if reason:
        log_failure(site, doc, url, "wayback-current", 200, "wayback_current", reason)
    return {"site": site, "doc": doc, "url": url, "ts": ts, "chars": len(text), "ok": not reason,
            "reason": reason, "html": html}


async def copy(wb: WB, con, site, doc, url, incomplete_check=False) -> dict:
    assert (site, doc) in APPROVED, "Wayback-current not approved for this page"
    ts = await wb.newest(url)
    if (not ts or ts < MIN_TS) and doc != "home":
        target = await wb.redirect_target(url)
        if target and target != url:
            log_failure(site, doc, url, "wayback-current", 301, "wayback_current", f"redirects to {target}")
            url = target
            ts = await wb.newest(url)
    if ts and ts < MIN_TS:
        log_failure(site, doc, url, "wayback-current", None, "wayback_current", f"newest full snapshot too old ({ts})")
        return {"site": site, "doc": doc, "url": url, "ok": False, "reason": f"too old ({ts[:8]})", "chars": 0, "ts": ts}
    if not ts:
        log_failure(site, doc, url, "wayback-current", None, "wayback_current", "no Wayback snapshot")
        return {"site": site, "doc": doc, "url": url, "ok": False, "reason": "no snapshot", "chars": 0, "ts": ""}
    r = await wb.get(f"https://web.archive.org/web/{ts}id_/{url}")
    if not r or r.status_code != 200:
        log_failure(site, doc, url, "wayback-current", r.status_code if r else None, "wayback_current",
                    "Wayback fetch failed")
        return {"site": site, "doc": doc, "url": url, "ok": False, "reason": "fetch failed", "chars": 0, "ts": ts}
    return store(con, site, doc, url, ts, r.text, incomplete_check)


async def main() -> list[dict]:
    con = connect()
    sites = {r["site"]: r for r in read_csv(C.SITES_CSV)}
    wb = WB()
    out = []
    try:
        wix = sites["Wix"]
        out.append(await copy(wb, con, "Wix", "terms", wix["terms_url"], incomplete_check=True))
        merc = sites["Mercari"]
        home = await copy(wb, con, "Mercari", "home", merc["home_final_url"] or merc["home_url"])
        out.append(home)
        found = {}
        if home.get("html"):
            cands = candidates(home["html"], merc["home_url"], f"wayback-home:{home['ts']}")
            found = {d: best(cands, d) for d in ("terms", "privacy")}
        for doc in ("terms", "privacy"):
            c = found.get(doc)
            if not c:
                out.append({"site": "Mercari", "doc": doc, "url": "", "ok": False, "chars": 0, "ts": "",
                            "reason": "no link in Wayback home footer"})
                continue
            res = await copy(wb, con, "Mercari", doc, c["url"])
            res["link_text"] = c["text"]
            out.append(res)
    finally:
        await wb.close()
    # record Mercari URLs seen in the archived footer (manual columns, with a note)
    pilot = read_csv(C.PILOT_CSV)
    cols = list(pilot[0])
    for r in pilot:
        if r["site"] != "Mercari":
            continue
        for res in out:
            if res["site"] == "Mercari" and res["doc"] in URL_COLS and res.get("url"):
                r[URL_COLS[res["doc"]][0]] = res["url"]
                note = (f"{res['doc']} URL from footer of Wayback copy of mercari.com ({home.get('ts')}); "
                        f"text = Wayback {res['ts']} ({'complete' if res['ok'] else res['reason']})")
                if note not in r["manual_note"]:
                    r["manual_note"] = "; ".join(filter(None, [r["manual_note"], note]))
    write_csv(C.PILOT_CSV, cols, pilot)
    print(f"wayback-current: {wb.requests} archive.org requests")
    for res in out:
        print(f"  {res['site']:<8} {res['doc']:<8} {res.get('ts', ''):<15} {res['chars']:>7,} chars  "
              f"{'USE' if res['ok'] else 'not used: ' + res['reason']}  {res.get('url', '')}")
    return out


def run() -> list[dict]:
    return asyncio.run(main())
