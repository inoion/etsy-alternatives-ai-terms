"""Async fetcher: global concurrency 200, 1 req / 2 s per target host, robots.txt,
cache in SQLite, plain first then basic ScrapeOps proxy for pages that fail.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import re
import sqlite3
import time
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from . import config as C
from .db import log_failure, now
from .textclean import html_to_text

BLOCK_MARKERS = (
    "captcha", "access denied", "pardon our interruption", "are you a robot",
    "request blocked", "enable javascript and cookies", "datadome", "px-captcha",
    "just a moment...", "attention required", "verify you are human", "bot detection",
)


@dataclass
class Result:
    url: str
    final_url: str | None = None
    status: int | None = None
    content: bytes = b""
    content_type: str = ""
    method: str = "plain"
    error: str = ""

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")


def host_of(url: str) -> str:
    return urlsplit(url).netloc.lower()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def failure_reason(r: Result) -> str:
    """'' if the response looks like a real page, else a short reason."""
    if r.error:
        return r.error
    if r.status is None:
        return "no response"
    if r.status >= 400:
        return f"http {r.status}"
    low = r.text[:20000].lower()
    if len(r.content) < 20000 and any(m in low for m in BLOCK_MARKERS):
        return "bot wall / captcha"
    if not r.content.strip() or (len(r.content) < 200 and "html" in r.content_type):
        return "empty body"
    return ""


RENDER_COLS = ["n", "at", "site", "doc_type", "url", "http_status", "ok", "reason"]


def renders_used(pool: str | None = None) -> int:
    """Render requests logged so far: total, or for one pool (by site)."""
    if not C.RENDER_LOG.exists():
        return 0
    rows = list(csv.DictReader(C.RENDER_LOG.open(encoding="utf-8")))
    if pool is None:
        return len(rows)
    return sum(1 for r in rows if C.RENDER_POOLS.get(r["site"]) == pool)


def renders_used_site(site: str) -> int:
    if not C.RENDER_LOG.exists():
        return 0
    return sum(1 for r in csv.DictReader(C.RENDER_LOG.open(encoding="utf-8")) if r["site"] == site)


def log_render(n: int, site: str, doc_type: str, url: str, r: "Result") -> None:
    from .csvio import append_row
    reason = failure_reason(r)
    append_row(C.RENDER_LOG, RENDER_COLS, [n, now(), site, doc_type, url, r.status or "", int(not reason), reason])


class Fetcher:
    def __init__(self, con: sqlite3.Connection):
        C.require_fetch_env()   # stops (naming the variable) if .env is incomplete
        self.con = con
        self.sem = asyncio.Semaphore(C.GLOBAL_CONCURRENCY)
        self.host_locks: dict[str, asyncio.Lock] = {}
        self.host_last: dict[str, float] = {}
        self.robots: dict[str, RobotFileParser | None] = {}
        self.robots_locks: dict[str, asyncio.Lock] = {}
        self.client = httpx.AsyncClient(
            http2=True, follow_redirects=True, timeout=C.PLAIN_TIMEOUT,
            headers={"User-Agent": C.USER_AGENT,
                     "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8"},
        )
        self.proxy_client = httpx.AsyncClient(timeout=C.PROXY_TIMEOUT)
        self.stats = {"plain": 0, "proxy": 0, "proxy_calls": 0, "render_calls": 0}
        self.render_lock = asyncio.Lock()
        self.pool_used = {p: renders_used(p) for p in C.RENDER_CAPS}

    @property
    def renders_used(self) -> int:
        return sum(self.pool_used.values())

    async def close(self):
        await self.client.aclose()
        await self.proxy_client.aclose()

    # ---- politeness -------------------------------------------------------
    async def _wait_turn(self, host: str):
        lock = self.host_locks.setdefault(host, asyncio.Lock())
        async with lock:
            wait = self.host_last.get(host, 0) + C.PER_HOST_INTERVAL - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self.host_last[host] = time.monotonic()

    async def _plain(self, url: str, lang: str) -> Result:
        await self._wait_turn(host_of(url))
        try:
            resp = await self.client.get(url, headers={"Accept-Language": lang})
            return Result(url, str(resp.url), resp.status_code, resp.content,
                          resp.headers.get("content-type", ""), "plain")
        except Exception as e:  # noqa: BLE001
            return Result(url, error=C.scrub(f"{type(e).__name__}: {e}")[:200], method="plain")

    async def _proxy(self, url: str) -> Result:
        if not C.SCRAPEOPS_API_KEY:
            return Result(url, error="proxy skipped: SCRAPEOPS_API_KEY missing", method="proxy")
        last = Result(url, error="proxy not tried", method="proxy")
        for _ in range(C.PROXY_RETRIES):
            await self._wait_turn(host_of(url))
            self.stats["proxy_calls"] += 1
            try:
                resp = await self.proxy_client.get(
                    C.SCRAPEOPS_ENDPOINT, params={"api_key": C.SCRAPEOPS_API_KEY, "url": url})
                # final URL after redirects is not reported by the basic proxy
                last = Result(url, None, resp.status_code, resp.content,
                              resp.headers.get("content-type", ""), "proxy")
            except Exception as e:  # noqa: BLE001
                last = Result(url, error=C.scrub(f"{type(e).__name__}: {e}")[:200], method="proxy")
            if not failure_reason(last) or last.status == 404:
                break
        return last

    async def get(self, url: str, lang: str = "en-US,en;q=0.8", force_proxy: bool = False) -> Result:
        """Plain first; basic proxy only if plain fails. Returns the better result."""
        async with self.sem:
            if force_proxy:
                p = await self._proxy(url)
                if not failure_reason(p):
                    self.stats["proxy"] += 1
                return p
            r = await self._plain(url, lang)
            if not failure_reason(r):
                self.stats["plain"] += 1
                return r
            p = await self._proxy(url)
            if not failure_reason(p):
                self.stats["proxy"] += 1
                return p
            # keep the plain result's reason but note the proxy outcome
            r.error = f"plain: {failure_reason(r)}; proxy: {failure_reason(p)}"
            return r

    # ---- robots.txt -------------------------------------------------------
    async def robots_for(self, url: str, site: str) -> RobotFileParser | None:
        parts = urlsplit(url)
        key = f"{parts.scheme}://{parts.netloc}"
        lock = self.robots_locks.setdefault(key, asyncio.Lock())
        async with lock:
            if key not in self.robots:
                row = await self.fetch_page(site, "robots", key + "/robots.txt",
                                            stage="robots", check_robots=False)
                rp = None
                if row["ok"] and "html" not in (row["content_type"] or ""):
                    rp = RobotFileParser()
                    rp.parse((C.ROOT / row["raw_path"]).read_text(
                        encoding="utf-8", errors="replace").splitlines())
                self.robots[key] = rp   # None = unavailable -> allowed
        return self.robots[key]

    async def allowed(self, url: str, site: str) -> bool:
        rp = await self.robots_for(url, site)
        return True if rp is None else rp.can_fetch(C.UA_TOKEN, url)

    # ---- cached page fetch -------------------------------------------------
    def cached(self, url: str, source: str = "live", method: str | None = None) -> sqlite3.Row | None:
        q = "SELECT * FROM pages WHERE url=? AND source=? AND ok=1"
        args: list = [url, source]
        if method:
            q += " AND method=?"
            args.append(method)
        return self.con.execute(q + " ORDER BY id DESC LIMIT 1", args).fetchone()

    # ---- JS rendering (paid, capped, allow-listed sites only) ---------------
    async def render_page(self, site: str, doc_type: str, url: str, *, stage: str) -> sqlite3.Row:
        if site not in C.RENDER_SITES:
            raise RuntimeError(f"JS rendering not approved for {site}; ask the user first")
        row = self.cached(url, method="render")
        if row:
            return row
        # never pay twice for the same URL: a completed render (even a thin one) is reused
        row = self.con.execute("SELECT * FROM pages WHERE url=? AND method='render' AND http_status IS NOT NULL "
                               "ORDER BY id DESC LIMIT 1", (url,)).fetchone()
        if row:
            return row
        if not await self.allowed(url, site):
            log_failure(site, doc_type, url, stage, None, None, "robots-disallowed")
            return self._insert(site, doc_type, url, Result(url, error="robots-disallowed", method="none"))
        async with self.render_lock:
            pool = C.RENDER_POOLS[site]
            cap = C.RENDER_CAPS[pool]
            site_cap = C.RENDER_SITE_CAPS.get(site)
            if site_cap is not None and renders_used_site(site) >= site_cap:
                log_failure(site, doc_type, url, stage, None, "render", f"render cap reached ({site}, {site_cap})")
                return self._insert(site, doc_type, url, Result(url, error=f"render cap reached ({site})",
                                                                method="render"))
            if self.pool_used[pool] >= cap:
                log_failure(site, doc_type, url, stage, None, "render", f"render cap reached ({pool} pool, {cap})")
                return self._insert(site, doc_type, url,
                                    Result(url, error=f"render cap reached ({pool} pool)", method="render"))
            self.pool_used[pool] += 1
            n = sum(self.pool_used.values())
        await self._wait_turn(host_of(url))
        self.stats["render_calls"] += 1
        try:
            resp = await self.proxy_client.get(C.SCRAPEOPS_ENDPOINT, params={
                "api_key": C.SCRAPEOPS_API_KEY, "url": url, "render_js": "true"})
            r = Result(url, None, resp.status_code, resp.content,
                       resp.headers.get("content-type", ""), "render")
        except Exception as e:  # noqa: BLE001
            r = Result(url, error=C.scrub(f"{type(e).__name__}: {e}")[:200], method="render")
        log_render(n, site, doc_type, url, r)
        reason = failure_reason(r)
        if reason:
            log_failure(site, doc_type, url, stage, r.status, "render", reason)
        return self._insert(site, doc_type, url, r)

    async def fetch_page(self, site: str, doc_type: str, url: str, *, stage: str,
                         lang: str = "en-US,en;q=0.8", force: bool = False,
                         check_robots: bool = True, force_proxy: bool = False) -> sqlite3.Row:
        if not force and not force_proxy:
            row = self.cached(url)
            if row:
                return row
        if check_robots and not await self.allowed(url, site):
            log_failure(site, doc_type, url, stage, None, None, "robots-disallowed")
            return self._insert(site, doc_type, url, Result(url, error="robots-disallowed", method="none"))
        r = await self.get(url, lang, force_proxy)
        reason = failure_reason(r)
        if reason:
            log_failure(site, doc_type, url, stage, r.status, r.method, reason)
        return self._insert(site, doc_type, url, r)

    def _insert(self, site: str, doc_type: str, url: str, r: Result) -> sqlite3.Row:
        reason = failure_reason(r)
        raw_path = text_path = chash = None
        thin = False
        text_len = 0
        if r.content:
            chash = hashlib.sha256(r.content).hexdigest()
            d = C.RAW / slug(site)
            d.mkdir(parents=True, exist_ok=True)
            ext = ".pdf" if "pdf" in r.content_type else (".txt" if "text/plain" in r.content_type else ".html")
            stem = f"{doc_type}_{chash[:12]}"
            raw = d / (stem + ext)
            raw.write_bytes(r.content)
            raw_path = str(raw.relative_to(C.ROOT))
            if ext == ".html":
                txt = html_to_text(r.text)
                tp = d / (stem + ".txt")
                tp.write_text(txt, encoding="utf-8")
                text_path, text_len = str(tp.relative_to(C.ROOT)), len(txt)
                thin = doc_type not in ("home", "hub", "robots", "sitemap") and not reason and text_len < C.MIN_LEGAL_TEXT
        if thin:
            reason = f"thin text ({text_len} chars; JS-only?)"
            log_failure(site, doc_type, url, "collect", r.status, r.method, reason)
        cur = self.con.execute(
            """INSERT INTO pages (site, doc_type, url, final_url, source, fetched_at, http_status,
               content_type, content_hash, method, raw_path, text_path, text_len, ok, error)
               VALUES (?,?,?,?, 'live', ?,?,?,?,?,?,?,?,?,?)""",
            (site, doc_type, url, r.final_url, now(), r.status, r.content_type, chash, r.method,
             raw_path, text_path, text_len, 0 if reason else 1, reason or None))
        self.con.commit()
        return self.con.execute("SELECT * FROM pages WHERE id=?", (cur.lastrowid,)).fetchone()
