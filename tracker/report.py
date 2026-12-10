"""Pilot checkpoint report -> stdout + data/pilot_report.md"""
from __future__ import annotations

import csv
import re
from collections import Counter

from . import config as C
from .csvio import read_csv, write_csv
from .db import connect, now
from .extract import classify, site_docs
from .groups import (GROUP_NAMES, ai_mentioned_in_terms, doc_state, group_label, latest, privacy_ai,
                     proposed_group, site_licence)
from .fetch import renders_used

URL_COLS = {"terms": "terms_url", "seller": "seller_agreement_url", "privacy": "privacy_url"}
TOPICS = ["ai_training", "no_training_promise", "ai_use_by_platform", "seller_ai_rules", "licence", "opt_out",
          "anti_scraping"]
SHORT = {"ai_training": "train", "ai_use_by_platform": "ai-use", "opt_out": "opt-out",
         "licence": "licence", "anti_scraping": "scrape"}


def site_in_pool(site: str) -> bool:
    return site in C.RENDER_POOLS


def conf_str(con, where: str, args: tuple) -> dict:
    """{topic: 'n (h/m/l)'} for clauses matching where (current docs only, not *_prev)."""
    out = {}
    q = (f"SELECT topic, confidence, COUNT(*) n FROM clauses WHERE {where} AND doc_type NOT LIKE '%_prev' "
         "GROUP BY topic, confidence")
    q = q.replace("COUNT(*) n", "COUNT(*) n, SUM(review_visible) v")
    agg: dict = {}
    vis: Counter = Counter()
    for r in con.execute(q, args):
        agg.setdefault(r["topic"], Counter())[r["confidence"]] += r["n"]
        vis[r["topic"]] += r["v"] or 0
    for t, c in agg.items():
        n = sum(c.values())
        out[t] = f"{n} ({c['high']}/{c['medium']}/{c['low']})" + (f" [{vis[t]} shown]" if vis[t] != n else "")
    return out


SUMMARY_COLS = ["site", "batch", "proposed_group", "group_name", "group_reason", "licence_strength", "perpetual",
                "ends_on_deletion", "ai_mentioned_in_terms", "privacy_ai_mentions", "improve_wording_rows",
                "seller_ai_rules"]


def write_site_summary(con) -> None:
    """data/site_summary.csv for ALL active sites (not just the current batch)."""
    out = []
    for s in read_csv(C.SITES_CSV):
        if s["url_status"].startswith("skipped"):
            continue
        g, why = proposed_group(con, s)
        imp = con.execute("SELECT COUNT(*) FROM clauses WHERE site=? AND improve_wording='yes'",
                          (s["site"],)).fetchone()[0]
        sar = con.execute("SELECT COUNT(*) FROM clauses WHERE site=? AND topic='seller_ai_rules'",
                          (s["site"],)).fetchone()[0]
        li = site_licence(con, s)
        out.append({"site": s["site"], "batch": s.get("batch", ""), "proposed_group": g,
                    "group_name": group_label(g, li["licence_strength"]), "group_reason": why,
                    "licence_strength": li["licence_strength"], "perpetual": li["perpetual"],
                    "ends_on_deletion": li["ends_on_deletion"],
                    "ai_mentioned_in_terms": ai_mentioned_in_terms(con, s["site"]),
                    "privacy_ai_mentions": privacy_ai(con, s["site"]), "improve_wording_rows": imp,
                    "seller_ai_rules": sar})
    write_csv(C.DATA / "site_summary.csv", SUMMARY_COLS, out)


def run(diffs: list[dict] | None = None, only: set[str] | None = None, title: str = "Pilot") -> None:
    con = connect()
    sites = [s for s in read_csv(C.SITES_CSV) if not only or s["site"].lower() in only]
    active = [s for s in sites if not s["url_status"].startswith("skipped")]
    L = [f"# {title} checkpoint report ({now()})", ""]
    fetched = ok = 0
    methods = Counter()
    rows, fails = [], []
    found_n, manual_n = Counter(), Counter()
    for s in sites:
        skipped = s["url_status"].startswith("skipped")
        st = {}
        for doc in URL_COLS:
            state, p, why = doc_state(con, s, doc)
            url = s.get(URL_COLS[doc]) or "-"
            is_manual = f"{doc}:manual" in s["url_status"]
            tag = "M " if is_manual else ""
            if state == "skipped":
                st[doc] = "skipped"
                continue
            if state == "no_separate":
                st[doc] = "no separate agreement found"
                continue
            if state == "not_found":
                st[doc] = "not found"
                fails.append((s["site"], doc, "-", why))
                continue
            (manual_n if is_manual else found_n)[doc] += 1
            fetched += 1
            if state == "ok":
                ok += 1
                methods[p["method"]] += 1
                st[doc] = f"{tag}ok {p['method']} {p['text_len']:,}"
            elif state == "robots":
                st[doc] = "not fetched (robots.txt)"
                fails.append((s["site"], doc, url, why))
            else:
                if p and site_in_pool(s["site"]) and "thin" in why:
                    pool = C.RENDER_POOLS[s["site"]]
                    if renders_used(pool) >= C.RENDER_CAPS[pool]:
                        why += f"; render pool {pool} exhausted"
                st[doc] = f"{tag}FAIL"
                fails.append((s["site"], doc, url, why))
        rb = con.execute("SELECT ai_summary FROM robots WHERE site=?", (s["site"],)).fetchone()
        rows.append((s, st, conf_str(con, "site=?", (s["site"],)), rb["ai_summary"] if rb else "n/a"))

    na = len(active)
    names = [s["site"] for s in sites]
    tot = conf_str(con, "site IN (%s)" % ",".join("?" * len(names)), tuple(names)) if names else {}
    used = {p: renders_used(p) for p in C.RENDER_CAPS}
    L += [
        "## Headline",
        f"- Sites: {len(sites)} checked, {na} active ({len(sites) - na} skipped: domain unconfirmed)",
        f"- Legal URLs: terms {found_n['terms'] + manual_n['terms']}, seller {found_n['seller'] + manual_n['seller']}, "
        f"privacy {found_n['privacy'] + manual_n['privacy']} of {na} sites (manual: {sum(manual_n.values())})",
        f"- Legal pages fetched with >= {C.MIN_LEGAL_TEXT:,} chars of text: {ok} of {fetched} "
        f"(by method: {dict(methods)})",
        "- JS render requests: " + "; ".join(
            f"{p} pool ({', '.join(k for k, v in C.RENDER_POOLS.items() if v == p)}) {used[p]} used, "
            f"{C.RENDER_CAPS[p] - used[p]} left of {C.RENDER_CAPS[p]}" for p in C.RENDER_CAPS),
        "- LLM label suggestions: off (keyword flags only); every row pending human review",
        "",
        "## Fetch table (M = manual URL; number = chars of cleaned text)",
        "| site | terms | seller | privacy | robots.txt AI rules |",
        "|---|---|---|---|---|",
    ]
    for s, st, tc, rb in rows:
        L.append(f"| {s['site']} | {st['terms']} | {st['seller']} | {st['privacy']} | {rb} |")
    L += ["", f"### Failures ({len(fails)})"]
    for site, doc, url, why in fails:
        L.append(f"- {site} [{doc}] {why}" + (f" — {url}" if url != "-" else ""))

    L += ["", "## Legal URLs per site (manual marked)"]
    for s, st, tc, rb in rows:
        if s["url_status"].startswith("skipped"):
            L.append(f"- **{s['site']}**: skipped ({s['url_status']})")
            continue
        parts = []
        for doc, col in URL_COLS.items():
            u = s.get(col)
            parts.append(f"{doc}: " + ((u + (" (manual)" if f"{doc}:manual" in s["url_status"] else "")) if u
                                       else st[doc]))
        L.append(f"- **{s['site']}**: " + " · ".join(parts))

    L += ["", "## Manual URLs (confirmed = fetched with real text)"]
    for s, st, tc, rb in rows:
        for doc, col in URL_COLS.items():
            if f"{doc}:manual" in s["url_status"] and s.get(col):
                p = latest(con, s[col])
                good = p and p["ok"] and (p["text_len"] or 0) >= C.MIN_LEGAL_TEXT
                state = (f"confirmed ({p['method']}, {p['text_len']:,} chars, {p['fetched_at']}"
                         + (f", snapshot {p['snapshot_ts']}" if p["snapshot_ts"] else "") + ")") if good \
                    else f"unconfirmed until fetched ({(p['error'] if p else None) or 'not fetched'})"
                L.append(f"- {s['site']} [{doc}] {s[col]} — {state}")

    L += ["", "## Proposed group (seller_content clauses from terms/seller only) + AI mentions",
          "| site | proposed group | licence_strength | perpetual | ends_on_deletion | why | ai_mentioned_in_terms "
          "| privacy_ai_mentions |", "|---|---|---|---|---|---|---|---|"]
    for s, st, tc, rb in rows:
        if s["url_status"].startswith("skipped"):
            continue
        g, why = proposed_group(con, s)
        li = site_licence(con, s)
        L.append(f"| {s['site']} | {group_label(g, li['licence_strength'])} | {li['licence_strength']} | "
                 f"{li['perpetual']} | {li['ends_on_deletion']} | {why} | {ai_mentioned_in_terms(con, s['site'])} | "
                 f"{privacy_ai(con, s['site'])} |")
    write_site_summary(con)

    L += ["", "## Topic counts: n (high/medium/low confidence) [shown for review if fewer]",
          "| site | " + " | ".join(TOPICS) + " |", "|---" * (len(TOPICS) + 1) + "|"]
    for s, st, tc, rb in rows:
        L.append(f"| {s['site']} | " + " | ".join(tc.get(t, "0") for t in TOPICS) + " |")
    L.append("| **total** | " + " | ".join(f"**{tot.get(t, '0')}**" for t in TOPICS) + " |")

    if any(s["site"] == "Etsy" for s in sites):
        L += ["", "## Etsy reference version"]
    for doc, url in (site_docs(next(s for s in sites if s["site"] == "Etsy")) if any(
            s["site"] == "Etsy" for s in sites) else []):
        p = latest(con, url)
        if not p or not p["ok"]:
            L.append(f"- [{doc}] {url}: not fetched ({p['error'] if p else '-'})")
            continue
        text = (C.ROOT / p["text_path"]).read_text(encoding="utf-8")
        dates = re.findall(r"(?:effective (?:on|through|as of|from)|in effect through|last updated(?: on)?|"
                           r"last revised)[: ]+[A-Z][a-z]+\.? \d{1,2},? \d{4}", text, re.I)[:3]
        L.append(f"- [{doc}] {url} — fetched_at {p['fetched_at']} ({p['method']}), sha256 "
                 f"{p['content_hash'][:12]}…, dates on page: {dates or 'none found'}")

    for d in diffs or []:
        ch = d["changes"]
        kinds = Counter(c["kind"] for c in ch)
        rel = [c for c in ch if classify(c["par"])]
        L += ["", f"## {d['site']} {d['doc']} diff: previous vs current",
              f"- {d['n_old']} -> {d['n_new']} paragraphs; {kinds['added']} added, {kinds['removed']} removed, "
              f"{kinds['changed']} changed. Full diff: {d['diff_path']}; list: {d['csv_path']}",
              f"- Changes that touch a tracked topic: {len(rel)}"]
        for c in rel:
            t = classify(c["par"])[0]
            if c["kind"] == "changed" and not c["old"]:
                L.append(f"  - CHANGED [{t}] sentence added: \"{c['new']}\"")
            elif c["kind"] == "changed" and not c["new"]:
                L.append(f"  - CHANGED [{t}] sentence removed: \"{c['old']}\"")
            elif c["kind"] == "changed":
                L.append(f"  - CHANGED [{t}] was: \"{c['old']}\" → now: \"{c['new']}\"")
            elif c["kind"] == "added":
                L.append(f"  - ADDED [{t}] \"{c['new']}\"")
            else:
                L.append(f"  - REMOVED [{t}] \"{c['old']}\"")

    L += ["", "## Example rows (proposed labels; pending review)"]
    picks = [(site, topic) for site, topic in (("Carrd", "no_training_promise"), ("Etsy", "ai_training"),
             ("eBay", "ai_training"), ("Redbubble", "ai_training"), ("Gumroad", "no_training_promise"))
             if site in names]
    if not picks:   # a batch: the strongest AI rows from its own sites, one per site
        q = ("SELECT site, topic FROM clauses WHERE site IN (%s) AND topic IN "
             "('ai_training','no_training_promise','ai_use_by_platform') ORDER BY topic='ai_use_by_platform', "
             "confidence='high' DESC, content_scope='seller_content' DESC" % ",".join("?" * len(names)))
        for r in con.execute(q, tuple(names)):
            if r["site"] not in {x[0] for x in picks}:
                picks.append((r["site"], r["topic"]))
        picks = picks[:5]
    for site, topic in picks:
        e = con.execute("""SELECT c.*, p.url, p.fetched_at, p.method FROM clauses c JOIN pages p ON p.id=c.page_id
                           WHERE c.site=? AND c.topic=? ORDER BY c.confidence='high' DESC, c.id LIMIT 1""",
                        (site, topic)).fetchone()
        if e:
            L.append(f"- **{e['site']}** [{e['doc_type']}] topic={e['topic']} · scope={e['content_scope']} · "
                     f"actor={e['actor']} · direction={e['direction']} · conf={e['confidence']}: "
                     f"\"{e['quote']}\" ({e['url']}; {e['method']}, {e['fetched_at']})")
    text = "\n".join(L)
    (C.DATA / f"{title.lower().replace(' ', '_')}_report.md").write_text(text, encoding="utf-8")
    print(text)
