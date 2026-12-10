"""Find legal URLs by reading links on fetched pages (footer first). No URL guessing.

Hop 1: home page. Hop 2: if seller agreement (or terms/privacy) is still missing,
read links on the found terms / legal-hub pages.
All candidates go to data/link_candidates.csv for audit.
"""
from __future__ import annotations

import asyncio
import csv
import re
from urllib.parse import parse_qs, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from . import config as C
from .db import connect, log_failure
from .fetch import Fetcher
from .csvio import read_csv, write_csv

PATTERNS = {
    "terms": (
        re.compile(r"terms of (use|service)|terms (&|and) conditions|user agreement|conditions of use"
                   r"|^terms$|^terms & privacy$|^legal terms$|terms of website use"),
        re.compile(r"terms|/tos\b|conditions-of-use|user-agreement|useragreement|/legal/?$"),
    ),
    "seller": (
        re.compile(r"seller(s)?('s)? (policy|agreement|terms|standards)|selling (policy|terms|agreement)"
                   r"|shop terms|merchant (user )?(terms|agreement)|rules for sellers|artist (agreement|terms)|creator (terms|agreement)"
                   r"|partner (terms|agreement)|vendor (terms|agreement)|maker (terms|agreement)"
                   r"|business solutions agreement|terms of sale for sellers|seller terms"),
        re.compile(r"seller|selling|merchant-terms|artist-agreement|artist-terms|creator-terms|vendor"
                   r"|partner-terms|business-solutions-agreement|shop-terms"),
    ),
    "privacy": (
        re.compile(r"privacy (policy|notice|statement)|^privacy$|privacy & cookies"),
        re.compile(r"privacy"),
    ),
    "hub": (
        re.compile(r"^legal$|legal (center|centre|hub|information|policies)|^policies$|^terms & policies$"
                   r"|^our policies$|^legal & privacy$"),
        re.compile(r"/legal/?$|/policies/?$|/legal-center|/legal-hub"),
    ),
}
NEGATIVE = re.compile(r"cookie|do not sell|your privacy choices|ad choices|accessibility|careers|blog"
                      r"|help center|press|investor|affiliate")
SOCIAL = re.compile(r"(^|\.)(facebook|twitter|x|instagram|pinterest|tiktok|youtube|linkedin|threads)\.(com|net)$")


def norm_url(base: str, href: str) -> str | None:
    if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
        return None
    u = urlsplit(urljoin(base, href))
    if u.scheme not in ("http", "https") or SOCIAL.search(u.netloc):
        return None
    return urlunsplit((u.scheme, u.netloc, u.path, u.query, ""))


def root_domain(host: str) -> str:
    parts = host.lower().split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "com", "org") and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def candidates(html: str, base: str, where: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    footer_ids = {id(a) for f in soup.find_all("footer") for a in f.find_all("a")}
    base_root = root_domain(urlsplit(base).netloc)
    out = []
    for a in soup.find_all("a", href=True):
        url = norm_url(base, a["href"])
        if not url:
            continue
        text = " ".join(a.get_text(" ").split()).lower()
        path = (urlsplit(url).path + "?" + urlsplit(url).query).lower()
        in_footer = id(a) in footer_ids
        same = root_domain(urlsplit(url).netloc) == base_root
        for doc, (tre, hre) in PATTERNS.items():
            t_hit, h_hit = bool(tre.search(text)), bool(hre.search(path))
            if not t_hit and (doc == "seller" or not (h_hit and in_footer)):
                continue
            score = (3 if t_hit else 0) + (1 if h_hit else 0)
            if NEGATIVE.search(text):
                score -= 3
            if doc != "seller" and re.search(r"seller|selling|merchant|vendor|artist|creator", text):
                score -= 2   # seller docs should not win the terms slot
            if doc == "terms" and "privacy" in text and "terms" not in text:
                score -= 3
            score += (1 if in_footer else 0) + (1 if same else 0)
            if score > 1:
                out.append({"doc_type": doc, "url": url, "text": text[:80], "score": score,
                            "in_footer": in_footer, "found_on": where})
    return out


def best(cands: list[dict], doc: str) -> dict | None:
    c = [x for x in cands if x["doc_type"] == doc]
    return max(c, key=lambda x: (x["score"], x["in_footer"]), default=None)


SITEMAP_PATH = {
    "terms": re.compile(r"/(terms(-of-(use|service))?|tos|user-agreement|legal/terms[^/]*)/?$"),
    "privacy": re.compile(r"/(privacy(-policy|-notice)?|legal/privacy[^/]*)/?$"),
    "seller": re.compile(r"/(seller-(agreement|terms|policy)|legal/sellers?)/?$"),
}
LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")


async def sitemap_candidates(f: Fetcher, site: str, robots_url: str, lang: str) -> dict:
    """Read Sitemap: lines from robots.txt, scan up to 8 sitemap files for legal-page URLs."""
    rob = f.cached(robots_url)
    if not rob or not rob["raw_path"]:
        return {}
    text = (C.ROOT / rob["raw_path"]).read_text(encoding="utf-8", errors="replace")
    queue = [l.split(":", 1)[1].strip() for l in text.splitlines()
             if l.lower().startswith("sitemap:")][:4]
    seen, found = 0, {}
    while queue and seen < 8 and len(found) < 3:
        sm = queue.pop(0)
        seen += 1
        p = await f.fetch_page(site, "sitemap", sm, stage="seed", lang=lang)
        if not p["ok"] or not p["raw_path"] or p["raw_path"].endswith(".pdf"):
            continue
        body = (C.ROOT / p["raw_path"]).read_text(encoding="utf-8", errors="replace")
        locs = LOC.findall(body)
        if "<sitemapindex" in body:
            # prefer child sitemaps that look like static/legal pages
            pref = [u for u in locs if re.search(r"page|static|legal|main|misc|other|general", u, re.I)]
            queue += (pref or locs)[:6]
            continue
        for u in locs:
            path = urlsplit(u).path.lower()
            for doc, rx in SITEMAP_PATH.items():
                if doc not in found and rx.search(path) and not re.search(r"/(blog|help|hc)/", path):
                    found[doc] = {"doc_type": doc, "url": u, "text": "(sitemap)", "score": 2,
                                  "in_footer": False, "found_on": "sitemap"}
    return found


async def page_html(f: Fetcher, site: str, doc: str, url: str, lang: str):
    """Fetch (plain -> proxy); for render-approved sites, fall back to JS rendering.
    Returns (row, html) or (row, None)."""
    row = await f.fetch_page(site, doc, url, stage="seed", lang=lang)
    thin_hub = doc == "hub" and (row["text_len"] or 0) < C.MIN_LEGAL_TEXT
    if (not row["ok"] or thin_hub) and site in C.RENDER_SITES:
        row = await f.render_page(site, doc, url, stage="seed")
    if row["ok"] and (row["raw_path"] or "").endswith(".html"):
        return row, (C.ROOT / row["raw_path"]).read_text(encoding="utf-8", errors="replace")
    return row, None


SELL_LANDING = re.compile(r"^(sell on\b|start selling|become a seller|sell with us|sell your)")
LOGIN_WALL = re.compile(r"signin|sign-in|/login|/ap/register", re.I)


def sell_landing(html: str, base: str) -> str | None:
    """The 'Sell on X' link on a fetched page (unwrapping a redirect's own location= param)."""
    soup = BeautifulSoup(html, "html.parser")
    for a in soup.find_all("a", href=True):
        if SELL_LANDING.search(a.get_text(" ", strip=True).lower()):
            u = norm_url(base, a["href"])
            if not u:
                continue
            loc = parse_qs(urlsplit(u).query).get("location")
            return loc[0] if loc else u
    return None


async def seller_via_landing(f: Fetcher, site: str, html: str, base: str, lang: str):
    """Hop: home -> 'Sell on ...' page -> seller agreement link. Returns (candidate|None, note)."""
    land = sell_landing(html, base)
    if not land:
        return None, "no 'Sell on' link on home"
    p, h = await page_html(f, site, "hub", land, lang)
    if h is None:
        return None, f"sell page failed: {land}"
    allc = candidates(h, p["final_url"] or land, "hop:sell-page")
    cs = [c for c in allc if c["doc_type"] == "seller"]
    # on a seller landing page, a "Terms of Service" link to a seller host (e.g. sellercentral.*)
    # is the seller agreement
    cs = cs or [{**c, "doc_type": "seller"} for c in allc
                if c["doc_type"] == "terms" and "seller" in urlsplit(c["url"]).netloc]
    if not cs:
        return None, f"no seller-agreement link on {land}"
    c = max(cs, key=lambda x: x["score"])
    chk = await f.fetch_page(site, "seller", c["url"], stage="seed", lang=lang)
    if not chk["ok"] and chk["method"] == "plain":   # approved escalation: basic proxy once
        chk = await f.fetch_page(site, "seller", c["url"], stage="seed", lang=lang, force_proxy=True)
    final = chk["final_url"] or c["url"]
    if LOGIN_WALL.search(final) or not chk["ok"]:
        why = "login wall" if LOGIN_WALL.search(final) else (chk["error"] or "fetch failed")
        log_failure(site, "seller", c["url"], "seed", chk["http_status"], chk["method"],
                    f"seller agreement not publicly readable ({why})")
        return None, f"seller link {c['url']} not publicly readable ({why})"
    return c, f"via sell page {land}"


def brand_on_page(site: str, html: str, final_url: str) -> tuple[bool, str]:
    """Candidate domain is confirmed only if the site's name appears in the page title, og:site_name
    or the final host (letters/digits only, case-insensitive)."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    og = soup.find("meta", attrs={"property": "og:site_name"})
    seen = " | ".join(filter(None, [title, og.get("content", "") if og else "", urlsplit(final_url).netloc]))
    key = re.sub(r"[^a-z0-9]", "", site.lower())
    return key in re.sub(r"[^a-z0-9]", "", seen.lower()), seen[:200]


MANUAL = {"terms": "terms_url_manual", "seller": "seller_url_manual", "privacy": "privacy_url_manual"}


async def seed_site(f: Fetcher, row: dict, all_cands: list) -> dict:
    site, home = row["site"], row["home_url"]
    lang = "en-GB,en;q=0.8" if row["region"] == "UK" else "en-US,en;q=0.8"
    out = {**row, "terms_url": "", "seller_agreement_url": "", "privacy_url": "",
           "robots_url": "", "url_status": "", "home_final_url": "", "discovered_urls": ""}
    if row.get("home_url_status") == "domain unconfirmed":
        out["url_status"] = "skipped: domain unconfirmed"
        return out
    if (row.get("home_url_status") or "").startswith("skipped"):   # user decision: not fetched at all
        out["url_status"] = "skipped: " + ((row.get("manual_note") or "").strip() or "skipped by user decision")
        return out
    page = await f.fetch_page(site, "home", home, stage="seed", lang=lang)
    if not page["ok"] and (row.get("home_url_status") or "").startswith("confirmed (browser"):
        # home blocks our fetcher, but brand + footer links were seen in a real browser: manual URLs only
        status = []
        for doc, col in (("terms", "terms_url"), ("seller", "seller_agreement_url"), ("privacy", "privacy_url")):
            manual = (row.get(MANUAL[doc]) or "").strip()
            if manual:
                out[col] = manual
                status.append(f"{doc}:manual")
            else:
                status.append(f"{doc}:not found (home blocked: {(page['error'] or '')[:60]})")
        out["url_status"] = "; ".join(status)
        return out
    if not page["ok"]:
        if row.get("home_url_status") == "candidate":
            out["home_url_status"] = "domain unconfirmed"
            out["url_status"] = f"skipped: domain unconfirmed (home not fetchable: {(page['error'] or '')[:120]})"
            return out
        out["url_status"] = f"home failed: {page['error']}"
        return out
    if row.get("home_url_status") == "candidate":
        ok_brand, seen = brand_on_page(site, (C.ROOT / page["raw_path"]).read_text(encoding="utf-8", errors="replace"),
                                       page["final_url"] or home)
        if not ok_brand:
            out["home_url_status"] = "domain unconfirmed"
            out["url_status"] = f"skipped: domain unconfirmed (brand not on fetched page; saw {seen!r})"
            log_failure(site, "home", home, "seed", page["http_status"], page["method"],
                        f"brand name not found on fetched home page ({seen[:80]})")
            return out
    out["home_url_status"] = "confirmed"
    base = page["final_url"] or home
    out["home_final_url"] = base
    u = urlsplit(base)
    out["robots_url"] = f"{u.scheme}://{u.netloc}/robots.txt"
    html = (C.ROOT / page["raw_path"]).read_text(encoding="utf-8", errors="replace")
    cands = candidates(html, base, "home")
    if not cands and page["method"] == "plain":
        # some sites serve bots a stub page (e.g. eBay "homepage is down"): retry via proxy
        p2 = await f.fetch_page(site, "home", home, stage="seed", lang=lang, force_proxy=True)
        if p2["ok"]:
            html = (C.ROOT / p2["raw_path"]).read_text(encoding="utf-8", errors="replace")
            cands = candidates(html, p2["final_url"] or base, "home(proxy)")
    if not cands and site in C.RENDER_SITES:
        p3 = await f.render_page(site, "home", home, stage="seed")
        if p3["ok"]:
            html = (C.ROOT / p3["raw_path"]).read_text(encoding="utf-8", errors="replace")
            cands = candidates(html, base, "home(render)")
    if not cands:
        log_failure(site, "home", home, "seed", page["http_status"], page["method"],
                    "no legal links in home HTML (JS-only?)")

    found = {d: best(cands, d) for d in ("terms", "seller", "privacy", "hub")}
    # Hop 2: read links on terms page and legal hub
    if not found["seller"] or not found["terms"] or not found["privacy"]:
        for d in ("hub", "terms"):
            if not found[d]:
                continue
            p2, html2 = await page_html(f, site, d, found[d]["url"], lang)
            if html2 is None:
                continue
            c2 = candidates(html2, p2["final_url"] or found[d]["url"], f"hop2:{d}")
            cands += c2
            for doc in ("terms", "seller", "privacy"):
                if not found[doc]:
                    found[doc] = best(c2, doc)
    # Hop 3: sitemap(s) declared in robots.txt (published URL lists, not guesses)
    if not found["terms"] or not found["privacy"]:
        for doc, c in (await sitemap_candidates(f, site, out["robots_url"], lang)).items():
            if not found[doc]:
                found[doc] = c
                cands.append(c)
    # Refine: if the seller link is a section/rules hub, look inside it for the actual policy
    s = found["seller"]
    if s and re.search(r"section|rules for|/sell(ing)?/?$", (s["url"] + " " + s["text"]).lower()):
        p3, html3 = await page_html(f, site, "hub", s["url"], lang)
        if html3 is not None:
            c3 = [c for c in candidates(html3, p3["final_url"] or s["url"], "hop3:seller-hub")
                  if c["doc_type"] == "seller" and c["url"] != s["url"]
                  and re.search(r"seller(s)?('s)? (policy|agreement|terms)", c["text"])]
            cands += c3
            if c3:
                found["seller"] = max(c3, key=lambda x: x["score"])
    sell_note = ""
    if not found["seller"] and not (row.get("seller_url_manual") or "").strip():
        c, sell_note = await seller_via_landing(f, site, html, base, lang)
        if c:
            found["seller"] = c
            cands.append(c)
    if not found["terms"] and found["hub"]:
        # a legal hub counts as the terms page only if it carries real legal text itself
        # (e.g. Printful's /policies index is a list of links, not terms)
        hp = f.cached(found["hub"]["url"])
        if hp and hp["ok"] and (hp["text_len"] or 0) >= C.MIN_LEGAL_TEXT:
            found["terms"] = {**found["hub"], "found_on": found["hub"]["found_on"] + " (legal hub)"}

    status, disc = [], []
    for doc, col in (("terms", "terms_url"), ("seller", "seller_agreement_url"), ("privacy", "privacy_url")):
        c = found[doc]
        if c:
            disc.append(f"{doc}={c['url']}")
        manual = (row.get(MANUAL[doc]) or "").strip()
        if manual:
            out[col] = manual
            status.append(f"{doc}:manual")
        elif c:
            out[col] = c["url"]
            status.append(f"{doc}:found({'footer' if c['in_footer'] else c['found_on']})")
        elif doc == "seller" and out["terms_url"] and not sell_note.startswith("seller link"):
            # no separate seller agreement linked anywhere we looked: the terms page is the main agreement
            status.append("seller:no separate agreement found" + (f" ({sell_note})" if sell_note else ""))
        else:
            # "not found" only where a separate agreement exists but could not be read (or no terms at all)
            status.append(f"{doc}:not found" + (f" ({sell_note})" if doc == "seller" and sell_note else ""))
            log_failure(site, doc, "", "seed", None, None, "legal link not found (home/hop2/sitemap)")
    out["url_status"] = "; ".join(status)
    out["discovered_urls"] = " | ".join(disc)
    for c in cands:
        all_cands.append({"site": site, **c})
    return out


SITE_COLS = ["site", "batch", "category", "region", "region_note", "home_url", "home_url_status",
             "home_final_url", "terms_url", "seller_agreement_url", "privacy_url", "robots_url",
             "url_status", "discovered_urls", "extra_urls", "render_docs", "incomplete_docs", "notes", "manual_note"]


async def run(only: set[str] | None = None) -> None:
    rows = read_csv(C.PILOT_CSV)
    if only:
        rows = [r for r in rows if r["site"].lower() in only]
    con = connect()
    f = Fetcher(con)
    cands: list = []
    try:
        results = await asyncio.gather(*(seed_site(f, r, cands) for r in rows))
    finally:
        await f.close()
    # merge with existing sites.csv so a partial run keeps other rows
    existing = {}
    if C.SITES_CSV.exists():
        existing = {r["site"]: r for r in read_csv(C.SITES_CSV)}
    for r in results:
        existing[r["site"]] = r
    order = [r["site"] for r in read_csv(C.PILOT_CSV)]
    out_rows = [{k: existing[s].get(k, "") for k in SITE_COLS}
                for s in sorted(existing, key=lambda s: order.index(s) if s in order else 999)]
    write_csv(C.SITES_CSV, SITE_COLS, out_rows)
    lc = ["site", "doc_type", "score", "in_footer", "found_on", "text", "url"]
    write_csv(C.LINKS_CSV, lc, [{k: c.get(k, "") for k in lc}
                                for c in sorted(cands, key=lambda c: (c["site"], c["doc_type"], -c["score"]))])
    print(f"seed: {len(results)} sites -> {C.SITES_CSV.name}; fetch stats {f.stats}")
    for r in results:
        print(f"  {r['site']:<24} {r['url_status']}")
