"""Re-fetch live legal pages and report what changed (python -m tracker recheck --sites a,b,c).

For each site's terms / seller / privacy URL: remember the newest live copy, fetch again (plain -> proxy,
same politeness rules; never JS rendering), then compare the cleaned text paragraph by paragraph.
A changed page is recorded in the `changes` table with a .diff file in data/diffs/; the summary lists
paragraphs added / removed / changed and the changes that touch a tracked topic, with short quotes.
"""
from __future__ import annotations

import asyncio
import difflib

from . import config as C
from .collect import load_sites
from .db import connect, now
from .diff import para_changes, paragraphs
from .extract import classify, make_quote, site_docs
from .fetch import Fetcher


def prev_live(con, url: str):
    return con.execute("SELECT * FROM pages WHERE url=? AND source='live' AND ok=1 AND method IN ('plain','proxy') "
                       "AND text_path IS NOT NULL ORDER BY id DESC LIMIT 1", (url,)).fetchone()


EN = {"the", "and", "you", "your", "to", "of", "we", "our", "or", "in", "for", "with", "this", "that", "is"}


def english_share(text: str) -> float:
    words = [w.lower().strip(".,;:()\"'") for w in text.split()[:3000]]
    return sum(w in EN for w in words) / max(1, len(words))


def suspicious(old, new) -> str:
    """A re-fetch that is a different language/geo variant or far shorter is not a real edit."""
    a = (C.ROOT / old["text_path"]).read_text(encoding="utf-8")
    b = (C.ROOT / new["text_path"]).read_text(encoding="utf-8")
    ea, eb = english_share(a), english_share(b)
    if ea > 0.15 and eb < ea / 2:
        return f"different language variant (English word share {eb:.2f} vs {ea:.2f})"
    if len(b) < 0.5 * len(a):
        return f"much shorter copy ({len(b):,} vs {len(a):,} chars)"
    return ""


def short(q: str, n: int = 20) -> str:
    w = q.split()
    return q if len(w) <= n else " ".join(w[:n]) + " …"


async def main(only: set[str]) -> list[str]:
    con = connect()
    f = Fetcher(con)
    out = [f"recheck {now()}"]
    try:
        for s in load_sites(only):
            if s["url_status"].startswith("skipped"):
                out.append(f"{s['site']}: skipped ({s['url_status']})")
                continue
            lang = "en-GB,en;q=0.8" if s["region"] == "UK" else "en-US,en;q=0.8"
            for doc, url in site_docs(s):
                if doc.endswith("_prev"):
                    continue
                old = prev_live(con, url)
                new = await f.fetch_page(s["site"], doc, url, stage="recheck", lang=lang, force=True)
                if not new["ok"] or not new["text_path"]:
                    out.append(f"{s['site']} [{doc}]: fetch failed ({new['error']}) — {url}")
                    continue
                if not old:
                    out.append(f"{s['site']} [{doc}]: no earlier live copy to compare (now {new['text_len']:,} chars)")
                    continue
                bad = suspicious(old, new)
                if bad:
                    con.execute("UPDATE pages SET ok=0, error=? WHERE id=?", (f"recheck: {bad}; not used", new["id"]))
                    con.commit()
                    out.append(f"{s['site']} [{doc}]: NOT COMPARED — {bad} (copy marked unusable; earlier copy kept)")
                    continue
                if old["content_hash"] == new["content_hash"]:
                    out.append(f"{s['site']} [{doc}]: unchanged (identical bytes; {new['text_len']:,} chars, "
                               f"{new['method']})")
                    continue
                a, b = paragraphs(old["text_path"]), paragraphs(new["text_path"])
                if a == b:
                    out.append(f"{s['site']} [{doc}]: text unchanged (page bytes differ: markup/scripts only)")
                    continue
                ch = para_changes(a, b)
                kinds = {k: sum(1 for c in ch if c["kind"] == k) for k in ("added", "removed", "changed")}
                rel = [c for c in ch if classify(c["par"])]
                ddir = C.DATA / "diffs"
                ddir.mkdir(exist_ok=True)
                dpath = ddir / f"recheck_{s['site'].lower().replace(' ', '_')}_{doc}_{old['id']}_{new['id']}.diff"
                dpath.write_text("".join(difflib.unified_diff([x + "\n" for x in a], [x + "\n" for x in b],
                                                              f"page {old['id']} ({old['fetched_at']})",
                                                              f"page {new['id']} ({new['fetched_at']})")),
                                 encoding="utf-8")
                con.execute("""INSERT INTO changes (site, doc_type, url, old_page_id, new_page_id, old_hash, new_hash,
                               detected_at, diff_path) VALUES (?,?,?,?,?,?,?,?,?)""",
                            (s["site"], doc, url, old["id"], new["id"], old["content_hash"], new["content_hash"], now(),
                             str(dpath.relative_to(C.ROOT))))
                con.commit()
                out.append(f"{s['site']} [{doc}]: CHANGED — {kinds['added']} added, {kinds['removed']} removed, "
                           f"{kinds['changed']} changed paragraphs; {len(rel)} touch a tracked topic -> "
                           f"{dpath.relative_to(C.ROOT)}")
                for c in rel[:5]:
                    t = classify(c["par"])
                    out.append(f"    [{t[0]}] {c['kind']}: \"{short(make_quote(c['par'], t[2]))}\"")
    finally:
        await f.close()
    print("\n".join(out))
    return out


def run(only: set[str]) -> list[str]:
    if not only:
        raise SystemExit("recheck: name the sites, e.g. --sites etsy,ko-fi,carrd")
    return asyncio.run(main(only))


# ---- recheck of all checked sites (terms + seller only), 2026-12-09 ------------------------------------------
# Etsy first, then every other checked site in parallel (the Fetcher's per-domain lock keeps 1 request / 2 s per
# domain; robots.txt is checked before each fetch; plain first, proxy only where plain fails; never rendering).
# Page text never goes to the terminal: literal edits are written to data/diffs/recheck_<date>.md.

def literal_edits(old_par: str, new_par: str) -> list[str]:
    """Sentence-level literal edits between two versions of one paragraph."""
    from .changes_review import literal_change
    from .diff import sentences
    a, b = sentences(old_par), sentences(new_par)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        olds, news = a[i1:i2], b[j1:j2]
        for k in range(max(len(olds), len(news))):
            o = olds[k] if k < len(olds) else ""
            n = news[k] if k < len(news) else ""
            out.append(literal_change(o, n))
    return [x for x in out if x and x != "no wording change in this sentence"]


async def _check_doc(f, con, s, doc, url, lang) -> dict:
    old = prev_live(con, url)
    cur = None
    from .extract import best_page
    cur = best_page(con, url)
    new = await f.fetch_page(s["site"], doc, url, stage="recheck", lang=lang, force=True)
    r = {"site": s["site"], "doc": doc, "url": url, "method": new["method"], "status": "", "edits": [],
         "current": (cur["method"] if cur else "")}
    if (new["error"] or "").startswith("robots-disallowed"):
        r["status"] = "robots-disallowed (not fetched)"
        return r
    if not new["ok"] or not new["text_path"]:
        r["status"] = f"FAILED ({new['error']})"
        return r
    if not old:
        r["status"] = f"fetched ({new['text_len']:,} chars); no earlier live copy to compare"
        return r
    bad = suspicious(old, new)
    if bad:
        con.execute("UPDATE pages SET ok=0, error=? WHERE id=?", (f"recheck: {bad}; not used", new["id"]))
        con.commit()
        r["status"] = f"NOT COMPARED: {bad} (copy marked unusable; earlier copy kept)"
        return r
    if old["content_hash"] == new["content_hash"]:
        r["status"] = "unchanged (identical bytes)"
        return r
    a, b = paragraphs(old["text_path"]), paragraphs(new["text_path"])
    if a == b:
        r["status"] = "unchanged text (markup/scripts differ only)"
        return r
    ch = para_changes(a, b)
    for c in ch:
        if c["kind"] == "changed":
            old_par = next((x for x in a if x.startswith(c["old"].replace(" …", "")[:60])), "")
            edits = literal_edits(old_par, c["par"]) if old_par else []
            r["edits"] += [(c["kind"], bool(classify(c["par"])), e) for e in edits] or \
                [(c["kind"], bool(classify(c["par"])), f"changed paragraph; before: “{c['old']}” after: “{c['new']}”")]
        else:
            from .changes_review import literal_change
            e = literal_change(c["par"], "") if c["kind"] == "removed" else literal_change("", c["par"])
            r["edits"].append((c["kind"], bool(classify(c["par"])), e.replace("sentence", "paragraph", 1)))
    ddir = C.DATA / "diffs"
    dpath = ddir / f"recheck_{s['site'].lower().replace(' ', '_')}_{doc}_{old['id']}_{new['id']}.diff"
    dpath.write_text("".join(difflib.unified_diff([x + "\n" for x in a], [x + "\n" for x in b],
                                                  f"page {old['id']} ({old['fetched_at']})",
                                                  f"page {new['id']} ({new['fetched_at']})")), encoding="utf-8")
    con.execute("""INSERT INTO changes (site, doc_type, url, old_page_id, new_page_id, old_hash, new_hash,
                   detected_at, diff_path) VALUES (?,?,?,?,?,?,?,?,?)""",
                (s["site"], doc, url, old["id"], new["id"], old["content_hash"], new["content_hash"], now(),
                 str(dpath.relative_to(C.ROOT))))
    con.commit()
    n_t = sum(1 for e in r["edits"] if e[1])
    r["status"] = (f"CHANGED: {sum(1 for c in ch if c['kind'] == 'added')} added, "
                   f"{sum(1 for c in ch if c['kind'] == 'removed')} removed, "
                   f"{sum(1 for c in ch if c['kind'] == 'changed')} changed paragraphs; {n_t} edit(s) touch a tracked topic")
    r["diff"] = str(dpath.relative_to(C.ROOT))
    return r


async def main_checked(sites: list[dict]) -> list[dict]:
    con = connect()
    f = Fetcher(con)
    results = []

    async def one(s):
        lang = "en-GB,en;q=0.8" if s["region"] == "UK" else "en-US,en;q=0.8"
        out = []
        for doc, url in site_docs(s):
            if doc in ("terms", "seller"):
                out.append(await _check_doc(f, con, s, doc, url, lang))
        return out
    try:
        etsy = [s for s in sites if s["site"] == "Etsy"]
        for s in etsy:
            results += await one(s)
        for rs in await asyncio.gather(*(one(s) for s in sites if s["site"] != "Etsy")):
            results += rs
    finally:
        await f.close()
    return results


def run_checked() -> list[dict]:
    from .site_review import final_reviews
    rv = final_reviews(connect())
    sites = [s for s in load_sites(None) if not s["url_status"].startswith("skipped")
             and (rv.get(s["site"]) or {}).get("group") != "E1"]
    res = asyncio.run(main_checked(sites))
    day = now()[:10]
    lines = [f"# Recheck of checked sites, {now()}\n\n",
             f"{len(sites)} sites, terms + seller pages; plain first, proxy only where plain failed; robots.txt "
             f"respected; 1 request / 2 s per domain; no rendering. Literal edits versus our earlier live copy "
             f"(quotes from a sentence start, cut at 40 words). [topic] marks an edit in a paragraph that touches a "
             f"tracked topic (AI, training, licence, opt-out).\n"]
    for r in res:
        lines.append(f"\n## {r['site']} [{r['doc']}]: {r['status']}\n{r['url']} (fetch method {r['method']}; "
                     f"copy used in the table: {r['current'] or 'none'})\n")
        for kind, topic, e in r["edits"]:
            lines.append(f"- {'[topic] ' if topic else ''}{kind}: {e}\n")
        if r.get("diff"):
            lines.append(f"- full diff: {r['diff']}\n")
    path = C.DATA / "diffs" / f"recheck_{day}.md"
    path.write_text("".join(lines), encoding="utf-8")
    for r in res:       # statuses only; no page text in the terminal
        print(f"{r['site']} [{r['doc']}]: {r['status']} ({r['method']})")
    print(f"-> {path.relative_to(C.ROOT)}")
    return res
