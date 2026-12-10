"""Static site (python -m tracker publish [--preview]) -> publish/index.html + publish/fine_print_index.csv

Final mode: sites whose group was reviewed (confirmed by a person, or AI-checked by Claude with evidence), with the
key quote tied to that review; a Review column says "person" or "AI-checked". Also writes out/terms.csv,
out/changes.csv and out/README.md.
--preview: every active site with the keyword proposals, under a red DRAFT banner -> publish/preview.html.
Headlines read "X of N sites checked ..." (never a share of all marketplaces); coverage "N checked of M attempted".
Group B headline counts only broad licences (worldwide + perpetual/irrevocable/sublicensable/transferable); other B sites keep B with a tag.
"""
from __future__ import annotations

import html
import json
import urllib.parse
from collections import Counter

from . import config as C
from .csvio import read_csv, write_csv
from .db import connect, now
from .groups import GROUP_NAMES, ai_mentioned_in_terms, doc_state, latest, proposed_group, site_licence
from .changes_review import confirmed_changes, extras
from .site_review import copy_info, final_reviews, key_clause, review_label

OUT_DIR = C.ROOT / "out"
TERMS_COLS = ["site", "group", "licence_strength", "perpetual", "ai_mentioned_in_terms", "key_quote", "source_url",
              "fetched_at", "copy_date", "copy_source", "review", "note", "note_review", "second_quote",
              "second_quote_source"]

# Wording shown under a site's group (user, 2026-12-09). Facts only, each checked against the saved copy.
SITE_NOTES = {
    "Vinted": "The terms do not use the word \"train\". Terms read: vinted.com, US terms, version 08-10-2026 "
              "(8 Oct 2026); Vinted INC. (Delaware), for users in the continental US, Alaska, Hawaii and Puerto Rico.",
    "ArtStation": "Its terms also let it use content to develop its Safety and Discovery Tools, while promising not "
                  "to train generative AI.",
    # 2026-12-10 notes (user wording, each checked by Claude against the saved pages; AI-checked text)
    "eBay": "AI wording: eBay may use AI tools to provide and improve services; sellers are responsible for "
            "AI-generated listing text. No training clause.",
    "Depop": "AI wording: Depop may use AI to provide and improve the service and offers AI listing tools. Nothing "
             "says it trains on seller content.",
    "Poshmark": "One AI sentence, about reviewing Smart List AI output (a seller rule).",
    "DeviantArt": "Sets 'noai' directives by default to signal users do not consent to third-party AI use. No clause "
                  "about DeviantArt training itself.",
    "Zazzle": "AI wording appears only in the rule against scraping (a rule on users). Perpetual only for "
              "'Submissions'; the content licence ends when you remove the content.",
    "Spreadshirt": "One AI sentence: users can modify designs with AI tools (a feature).",
    "Printify": "AI Tools wording added between 2026-09-05 and 2026-12-08 sets rules for using them; none says Printify "
                "trains on seller content. See History.",
    "Gelato": "Broad by the rule (worldwide, transferable, sublicensable). Stated purpose: to provide the Services. "
              "AI wording forbids users applying generative AI or text-and-data mining to the platform.",
    "Teachers Pay Teachers": "Broad by the rule (worldwide, irrevocable, perpetual, sublicensable). Stated purpose: to "
                             "provide the Services.",
    "Webflow": "Marketplace terms mention machine learning to improve the Platform (moderation context), not a "
               "training clause.",
    "WooCommerce": "Licence lets Automattic make publicly posted Content available to select third parties to analyse. "
                   "AI wording covers AI features offered to users; no training clause.",
    "ACGGoods": "Licence is purpose-limited ('solely for…'). AI wording bans AI-generated uploads (a seller rule).",
    "INPRNT": "AI wording bans AI-generated art (a seller rule).",
    "Marmalade Handmade": "AI-generated designs may be removed (seller rule). No licence or training clause found.",
    "Mayhem": "Bans AI-generated products and AI in listings (seller rules). No licence or training clause found.",
    "Fine Art America": "AI wording forbids bots scraping the site to train AI (a rule on users). No seller-content "
                        "licence found.",
    "Cara": "AI-generated media not allowed in portfolios (seller rule). No licence or training clause found.",
    "Displate": "No licence found; consent limited to production and promotion. Platform AI tools mentioned; nothing "
                "on training.",
    "Lemon Squeezy": "The only rights given to Lemon Squeezy cover Feedback (a licence) and Usage Data (which it owns); "
                     "no seller-content licence found.",
    "Bonanza": "No AI wording found.",
    "Sellfy": "No AI wording found.",
    "Fybe": "Promise added between 2026-10-01 and 2026-12-08 (see History).",
    "Creative Fabrica": "Licence added between 2026-02-21 and 2026-03-22 (see History).",
    "Storenvy": "General terms only; seller agreement not read (robots.txt).",
    "Gumroad": "Key quote is section 13.4 (licence to Your Content). Section 6.5 (Products) is non-transferable and "
               "lasts for the term of the agreement. 13.4 is 'subject to any applicable account settings'; the terms do "
               "not say which settings, or whether any setting limits the licence.",
    "Big Cartel": "Irrevocable. The Merchant User Agreement grant runs for the period of service.",
    "Redbubble": "Perpetual only for comments; the content licence ends after you remove the content.",
    "TeePublic": "Perpetual only for comments; the content licence ends after you remove the listing.",
    "Itch.io": "Perpetual only for ratings, reviews and similar UGC; the content licence ends after you remove the content.",
    "Etsy": "Two clauses: Etsy may use seller content to train AI, and it will not train AI models designed to "
            "replace sellers' creativity or copy their items.",
}
# Group wording replaced for one site (user, 2026-12-09): Vinted's terms do not say "train".
GROUP_NAME_SITE = {"Vinted": "licence includes development and improvement of AI"}
# A second clause shown next to the key quote (ckey of a reviewed clause on the same saved page).
# Perpetual value set by review (user, 2026-12-10): Big Cartel's grants are irrevocable, but the Merchant User
# Agreement grant runs "During the period that Big Cartel provides Services", so not shown as perpetual.
PERPETUAL_SITE = {"Big Cartel": "unclear"}
SECOND_QUOTE = {"Etsy": "d23ff078e1142ac7", "Big Cartel": "5439e44730f601ec"}
# "Sites we could not check": one plain sentence per site (user, 2026-12-10). Facts from the logged failure reason.
UNCHECKED_TEXT = {
    "Amazon Handmade": "The seller agreement is not publicly readable; only 751 characters were readable.",
    "Not On The High Street": "Only the shopper terms could be read; no seller terms were readable.",
    "Wix": "The current terms were incomplete when fetched (7,790 characters), because sections load only on click.",
    "Zibbet": "The home page's security certificate does not match the domain, so the domain was not confirmed.",
    "Teespring": "The home page now reads 'Spring Is Shutting Down' (amazecommerce.com), so the domain was not confirmed.",
    "Square Online": "The fetched page (squareup.com) names 'Square', not 'Square Online', so the brand was not confirmed.",
    "GoDaddy": "The home page blocked our fetcher (HTTP 403 direct, HTTP 500 through the proxy), so the domain was not confirmed.",
    "Weebly": "The terms page gave only 202 characters of text; it may need JavaScript.",
    "Faire": "The terms page gave only 267 characters of text; it may need JavaScript.",
    "Uncommon Goods": "Its robots.txt does not allow fetching the terms page, so it was not fetched.",
}
# Dated context for a not-checked site: never counted, never decides a group (checked against Wayback copy, page 448).
UNCHECKED_CONTEXT = {
    "Wix": "Latest readable copy (2024-07-10, AI-checked, dated context only) said Wix may use User Content "
           "'to train our software tools (e.g. artificial intelligence and machine learning models)'. "
           "The current copy is incomplete.",
}
CHANGES_COLS = ["site", "page", "from", "to", "literal_change", "from_source", "to_source", "from_saved",
                "to_saved", "review"]

OUT = C.ROOT / "publish"
# Page title: an editable placeholder.
TITLE = "Fine Print Index: what Etsy alternatives say about AI training"
COLS = ["site", "category", "group", "group_name", "licence_strength", "perpetual", "ends_on_deletion",
        "ai_mentioned_in_terms", "key_quote", "key_quote_topic", "source_url", "opt_out_outside_terms",
        "opt_out_url", "last_checked", "last_changed", "review"]
# Reference row: shown in the table but not counted in the headlines (headlines count alternatives only).
REFERENCE = "Etsy"
OPT_OUT_SCOPE = "Help-centre pages and account settings were not checked."
TOPIC_RANK = {"ai_training": 0, "no_training_promise": 1, "opt_out": 2, "licence": 3}


def frag(url: str, quote: str) -> str:
    w = quote.replace("…", "").split()[:8]
    return url.split("#")[0] + ("#:~:text=" + urllib.parse.quote(" ".join(w), safe="") if w else "")


def key_quote(con, site: str, confirmed_only: bool):
    rows = con.execute("""SELECT c.topic, c.quote, c.licence_strength, c.review_visible, c.reviewer_status, p.url
                          FROM clauses c JOIN pages p ON p.id=c.page_id WHERE c.site=?
                          AND c.content_scope='seller_content' AND c.doc_type IN ('terms','seller')
                          AND c.topic IN ('ai_training','no_training_promise','opt_out','licence')""",
                       (site,)).fetchall()
    rows = [r for r in rows if (r["topic"] != "opt_out" or r["review_visible"]) and r["reviewer_status"] != "rejected"
            and (not confirmed_only or r["reviewer_status"] == "confirmed")]
    rows.sort(key=lambda r: (TOPIC_RANK[r["topic"]], {"broad": 0, "limited": 1}.get(r["licence_strength"], 2)))
    return rows[0] if rows else None


def last_checked(con, s: dict) -> str:
    ts = []
    for doc in ("terms", "seller"):
        st, p, _ = doc_state(con, s, doc)
        if p is not None and st == "ok":
            ts.append(p["fetched_at"][:10])
    return max(ts) if ts else ""


def last_changed(con, site: str, preview: bool) -> str:
    """Only reviewer-confirmed changes count ("between A and B"). Preview also names unreviewed ones, marked."""
    pub = [c for c in confirmed_changes(con) if c["site"] == site]
    if pub:
        r = max(pub, key=lambda c: c["to_date"])
        return f"between {r['from_date']} and {r['to_date']}" + (" (AI-checked)" if r["review"] == "AI-checked" else "")
    if preview:
        r = con.execute("SELECT from_date, to_date FROM changes_detected WHERE site=? AND status='pending' "
                        "AND proposed_verdict!='artefact' ORDER BY to_date DESC LIMIT 1", (site,)).fetchone()
        if r:
            return f"between {r['from_date']} and {r['to_date']} (unreviewed)"
    return "no confirmed change"


HOW = {"appeared": "added", "disappeared": "removed", "wording changed": "changed"}
FACT_NAMES = {"ai_training": "AI-training clause", "no_training_promise": "promise not to train AI",
              "licence_strength": "content licence"}


def history_items(con) -> list[str]:
    """Literal text changes only ("removed the word 'solely' ..."), never rules labels such as "limited -> broad"."""
    from .changes_review import literal_change
    e = html.escape
    out = []
    for c in confirmed_changes(con):
        lit = c.get("literal_change") or literal_change(c["quote_before"] or "", c["quote_after"] or "")
        mark = "person" if c["review"] == "person" else "AI-checked"
        out.append(f'<li><b>{e(c["site"])}</b> [{e(c["doc_type"])}], between {e(c["from_date"])} and '
                   f'{e(c["to_date"])}: {e(lit)} <span class="rv {"p" if mark == "person" else "ai"}">{mark}</span>'
                   f' <a href="{e(c["from_url"])}" target="_blank" rel="noopener">before</a> · '
                   f'<a href="{e(c["to_url"])}" target="_blank" rel="noopener">after</a></li>')
    return out


def second_quote(con, site: str, preview: bool) -> dict | None:
    ck = SECOND_QUOTE.get(site)
    if not ck:
        return None
    r = con.execute("""SELECT c.quote, c.reviewer_status, c.page_id, p.url FROM clauses c JOIN pages p ON p.id=c.page_id
                       WHERE c.ckey=?""", (ck,)).fetchone()
    if not r or (not preview and r["reviewer_status"] not in ("confirmed", "ai_checked")):
        return None
    cp = copy_info(con, r["page_id"])
    return {"quote": r["quote"], "source": frag(cp["copy_url"] or r["url"], r["quote"]),
            "review": review_label(r["reviewer_status"])}


def build(preview: bool) -> tuple[list[dict], list[dict], int]:
    con = connect()
    sites = read_csv(C.SITES_CSV)
    reviewed = final_reviews(con)
    confirmed = {k: v["group"] for k, v in reviewed.items()}
    rows, unchecked = [], []
    for s in sites:
        if s["url_status"].startswith("skipped"):
            unchecked.append({"site": s["site"], "reason": s["url_status"].replace("skipped: ", "")})
            continue
        pg, why = proposed_group(con, s)
        g = confirmed.get(s["site"]) or (pg if preview else None)
        if g is None:
            continue
        rv = reviewed.get(s["site"])
        mark = "" if not rv else (" (confirmed by a person)" if rv["review"] == "person" else " (AI-checked)")
        if g == "E1":   # terms not readable: only in "Sites we could not check", never in the table or terms.csv
            unchecked.append({"site": s["site"], "reason": ((rv or {}).get("reason") or why) + mark})
            continue
        li = site_licence(con, s)
        q = key_clause(con, s["site"])
        if q and not preview and q["reviewer_status"] not in ("confirmed", "ai_checked"):
            q = None
        _, tp, _ = doc_state(con, s, "terms")
        cp = copy_info(con, q["page_id"] if q else (tp["id"] if tp is not None else None))
        saved = (q["text_path"] if q else (tp["text_path"] if tp is not None else "")) or ""
        if not saved:   # every row must link to a saved page
            unchecked.append({"site": s["site"], "reason": "no saved copy of the terms" + mark})
            continue
        ex = extras(con, s["site"])
        sq = second_quote(con, s["site"], preview)
        rows.append({"note": SITE_NOTES.get(s["site"], ""), "second_quote": sq["quote"] if sq else "",
                     "second_source": sq["source"] if sq else "", "second_review": sq["review"] if sq else "","site": s["site"], "category": s.get("category", ""), "group": g,
                     "group_name": GROUP_NAME_SITE.get(s["site"], GROUP_NAMES[g]), "licence_strength": li["licence_strength"],
                     "perpetual": PERPETUAL_SITE.get(s["site"], li["perpetual"]), "ends_on_deletion": li["ends_on_deletion"],
                     "ai_mentioned_in_terms": ai_mentioned_in_terms(con, s["site"]),
                     "key_quote": q["quote"] if q else "", "key_quote_topic": q["topic"] if q else "",
                     "source_url": frag(cp["copy_url"] or q["url"], q["quote"]) if q
                     else (cp["copy_url"] or s.get("terms_url") or ""),
                     "copy_date": cp["copy_date"], "copy_source": cp["copy_source"], "older_copy": cp["older_copy"],
                     "opt_out_outside_terms": ex["opt_out_outside_terms"], "opt_out_url": ex["opt_out_url"],
                     "last_checked": last_checked(con, s), "last_changed": last_changed(con, s["site"], preview),
                     "review": rv["review"] if rv else "DRAFT (unreviewed)",
                     "_saved": saved, "_fetched": (q["fetched_at"] if q else tp["fetched_at"]) or ""})
    for u in unchecked:
        u["reason"] = UNCHECKED_TEXT.get(u["site"], u["reason"])
        u["context"] = UNCHECKED_CONTEXT.get(u["site"], "")
    return rows, unchecked, len(sites)


def headline_sets(rows: list[dict]) -> list[dict]:
    """Headline counts computed twice: (a) every checked site in the table (person or AI-checked),
    (b) person-confirmed sites only; each with the share of table rows it covers."""
    rows = [r for r in rows if r["site"] != REFERENCE]
    total = len(rows)
    out = []
    for name, sub in (("all checked alternatives (person or AI-checked)", [r for r in rows if r["review"] in ("person", "AI-checked")]),
                      ("person-confirmed alternatives only", [r for r in rows if r["review"] == "person"])):
        cnt = Counter(r["group"] for r in sub)
        out.append({"name": name, "n": len(sub), "total": total,
                    "share": f"{len(sub) / total:.0%}" if total else "0%",
                    "A": cnt["A"], "D": cnt["D"], "C": cnt["C"],
                    "B_broad": sum(1 for r in sub if r["group"] == "B" and r["licence_strength"] == "broad"),
                    "B_limited": sum(1 for r in sub if r["group"] == "B" and r["licence_strength"] != "broad"),
                    "E2": cnt["E2"]})
    return out


def headline_text(h: dict) -> str:
    n = h["n"]
    opt = (f"{h['C']} of {n} offer an opt-out in the terms read" if h["C"]
           else "opt-out: none found in the terms read")
    return (f"{h["name"][0].upper() + h["name"][1:]}: {n} of {h['total']} alternatives ({h['share']}). "
            f"{h['A']} of {n} say they may use seller content to train or develop AI; {h['D']} of {n} promise not to; "
            f"{opt}; {h['B_broad']} of {n} take a broad licence without mentioning AI "
            f"training (plus {h["B_limited"]} limited or unclear); {h['E2']} of {n} readable with nothing found.")


def method_counts(rows: list[dict], con) -> str:
    """The review sentence of the method note, generated from counts (never a fixed claim)."""
    ref = [r for r in rows if r["site"] == REFERENCE]
    rows = [r for r in rows if r["site"] != REFERENCE]
    n = len(rows)
    x = sum(1 for r in rows if r["review"] == "person")
    y = sum(1 for r in rows if r["review"] == "AI-checked")
    d = n - x - y
    pub = confirmed_changes(con)
    m, x2 = len(pub), sum(1 for c in pub if c["review"] == "person")
    out = (f"{x} of {n} alternatives confirmed by a person; the rest AI-checked ({y})"
           + (f", {d} unreviewed (draft)" if d else "")
           + (f". {REFERENCE} (reference row, not counted): {ref[0]['review']}" if ref else "")
           + f"; {x2} of {m} changes confirmed by a person.")
    return out + (" AI-checked means Claude compared the proposal with the saved page and recorded its evidence; "
                  "a person has not yet confirmed it." if y or m - x2 else "")


def page(rows: list[dict], unchecked: list[dict], attempted: int, preview: bool, hist: list[str],
         pending: int, review_line: str = "", awaiting: list[str] | None = None) -> str:
    e = html.escape
    awaiting = awaiting or []
    hs = headline_sets(rows)
    a_set, p_set = hs[0], hs[1]
    n, np_ = a_set["n"], p_set["n"]
    checked = len(rows)            # E1 sites are never in rows: "checked" = terms readable and reviewed
    heads = [
        ("A", f"of {n} alternatives checked say they may use seller content to train or develop AI (or let partners do so)"),
        ("D", f"of {n} alternatives checked promise not to train AI on seller content"),
        ("C", (f"of {n} alternatives checked offer an opt-out in the terms read. " if a_set["C"] else
               f"in the terms read, for an opt-out ({n} alternatives checked). ") + OPT_OUT_SCOPE),
        ("B_broad", f"of {n} alternatives checked take a broad licence over seller content without mentioning AI training"
                    + (f" (plus {a_set['B_limited']} with a limited or unclear licence, tagged in the table)"
                       if a_set["B_limited"] else "")),
    ]
    banner = ('<div class="draft">DRAFT PREVIEW — includes unreviewed keyword proposals. Not for publication.</div>'
              if preview else "")
    trs = []
    for r in rows:
        tag = (f' <span class="tag">{e(r["licence_strength"])} licence</span>'
               if r["group"] == "B" and r["licence_strength"] != "broad" else "")
        rvc = "p" if r["review"] == "person" else "ai" if r["review"] == "AI-checked" else "dr"
        q = (f'“{e(r["key_quote"])}” <a href="{e(r["source_url"])}" target="_blank" rel="noopener">source</a>'
             f' <span class="rv {rvc}">{e(r["review"])}</span>'
             if r["key_quote"] else '<span class="muted">not found</span>')
        if r.get("second_quote"):
            q += (f'<div style="margin-top:6px">“{e(r["second_quote"])}” <a href="{e(r["second_source"])}" target="_blank"'
                  f' rel="noopener">source</a> <span class="rv {"p" if r["second_review"] == "person" else "ai"}">'
                  f'{e(r["second_review"])}</span></div>')
        if r.get("older_copy"):
            q += f'<div class="muted">Read from: {e(r["copy_source"])}, {e(r["copy_date"])}</div>'
        trs.append(
            f'<tr data-g="{e(r["group"])}" data-r="{e(r["review"])}" class="{"draftrow" if rvc == "dr" else ""}">'
            f'<td>{e(r["site"])}<div class="muted">{e(r["category"])}</div></td>'
            f'<td data-v="{e(r["group"])}"><b>{e(r["group"])}</b> {e(r["group_name"])}{tag}'
            + (f'<div class="muted">{e(r["note"])} <span class="rv ai">AI-checked note</span></div>' if r.get("note") else "") + '</td>'
            f'<td>{e(r["licence_strength"])}</td><td>{e(r["perpetual"])}</td><td>{e(r["ends_on_deletion"])}</td>'
            f'<td>{e(r["ai_mentioned_in_terms"])}</td><td class="q">{q}</td>'
            + (f'<td>{e(r["opt_out_outside_terms"])}'
               + (f' <a href="{e(r["opt_out_url"])}" target="_blank" rel="noopener">source</a>' if r["opt_out_url"] else "")
               + '</td>' if r["opt_out_outside_terms"] else '<td class="muted">not recorded</td>') +
            f'<td>{e(r["copy_date"])}</td><td>{e(r["last_checked"])}</td><td>{e(r["last_changed"])}</td>'
            f'<td><span class="rv {rvc}">{e(r["review"])}</span></td></tr>')
    un = "".join(f"<li><b>{e(u['site'])}</b>: {e(u['reason'])}"
                 + (f'<div class="muted">{e(u["context"])}</div>' if u.get("context") else "") + "</li>"
                 for u in unchecked) or "<li>none</li>"
    groups_legend = "".join(f"<li><b>{g}</b> — {e(nm)}</li>" for g, nm in GROUP_NAMES.items())
    dates = sorted(r["copy_date"] for r in rows if r["copy_date"])
    checks = sorted(r["last_checked"] for r in rows if r["last_checked"])
    span = lambda xs: (f"{xs[0]} to {xs[-1]}" if xs[0] != xs[-1] else xs[0]) if xs else "not recorded"
    alts = [r for r in rows if r["site"] != REFERENCE]
    x_person = sum(1 for r in alts if r["review"] == "person")
    has_ref = len(alts) != len(rows)
    downloads = (f'<a href="fine_print_index_preview.csv" download>Download CSV (draft)</a>' if preview else
                 '<a href="terms.csv" download>terms.csv</a> · <a href="changes.csv" download>changes.csv</a> · '
                 '<a href="README.md" download>README.md</a>')
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{'DRAFT — ' if preview else ''}{e(TITLE)}</title>
<style>
body{{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1d1d1b;background:#fbfbf9}}
.wrap{{max-width:1240px;margin:0 auto;padding:24px 20px 60px}}
h1{{font-size:28px;margin:0 0 4px;line-height:1.2}}h2{{font-size:20px;margin:0 0 8px}}.muted{{color:#6b6b66;font-size:13px}}
.draft{{background:#b3261e;color:#fff;font-weight:700;text-align:center;padding:10px;letter-spacing:.02em}}
.box{{background:#fff;border:1px solid #e3e2dd;border-radius:10px;padding:14px 16px;margin:16px 0}}
.heads{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}}
.head{{border-left:3px solid #2f4f9e;padding:4px 0 4px 12px}}.head b{{font-size:30px;display:block;line-height:1.1}}
.cannot{{border-color:#d9b36c;background:#fffaf0}}
.controls{{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:16px 0 8px}}
.controls input,.controls select{{padding:6px 8px;border:1px solid #d8d7d1;border-radius:6px;font:inherit}}
.tw{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e3e2dd;font-size:14px}}
th,td{{padding:8px;border-bottom:1px solid #eceae4;text-align:left;vertical-align:top}}
th{{background:#f3f2ee;cursor:pointer;white-space:nowrap;position:sticky;top:0}}th:after{{content:" ↕";color:#aaa}}
th[aria-sort=ascending]:after{{content:" ↑";color:#1d1d1b}}th[aria-sort=descending]:after{{content:" ↓";color:#1d1d1b}}
td.q{{min-width:300px;max-width:440px;font-family:Georgia,serif}}
.tag{{font-size:11px;background:#fcf1dc;color:#8a5a00;border-radius:10px;padding:1px 6px;margin-left:4px;font-family:system-ui,sans-serif}}
tr.draftrow td:first-child{{border-left:3px solid #b3261e}}
.rv{{font-size:11px;border-radius:10px;padding:1px 7px;white-space:nowrap;font-family:system-ui,sans-serif}}
.rv.p{{background:#e6f4ec;color:#1f7a4d}}.rv.ai{{background:#eef0f6;color:#2f4f9e}}.rv.dr{{background:#f8e9e6;color:#a33b2b}}
a{{color:#2f4f9e}}section{{margin-top:32px}}#count{{margin-left:auto}}
</style></head><body>{banner}<div class="wrap">
<!-- TITLE: edit TITLE in tracker/publish.py -->
<h1>{e(TITLE)}</h1>
<div class="muted">What published terms said on the dates shown. Generated {now()[:10]}. Coverage: {checked} sites checked of {attempted} attempted ({len(unchecked)} could not be checked{f", {len(awaiting)} awaiting review" if awaiting else ""}).</div>

<div class="box"><div class="heads">{''.join(f'<div class="head"><b>{a_set[k] if a_set[k] or k != "C" else "none found"}</b>{e(t)}<div class="muted">person-confirmed only: {p_set[k]} of {np_}</div></div>' for k, t in heads)}</div>
<p class="muted" style="margin:10px 0 0">Review: {x_person} of {len(alts)} alternatives confirmed by a person; the rest AI-checked. Counts use every alternative checked; the smaller line under each number counts person-confirmed alternatives only.{f" {e(REFERENCE)} is shown as a reference row and is not counted." if has_ref else ""}</p></div>

<div class="box"><h2>How to read this table</h2>
<p style="margin:0">One row per site whose terms we could read. <b>Group</b> sums up what the seller-content clauses say
(A–E, defined under Method). <b>Licence</b> is broad, limited or unclear by the rule below. <b>Key clause</b> is an exact quote
(at most 40 words) with a link that opens the page we read and highlights the words where the browser supports it.
<b>Review</b> says who checked the row: "person" (confirmed by a person) or "AI-checked" (checked by Claude against the saved
page, not yet confirmed by a person). <b>Copy date</b> is the date of the text we quoted; <b>Last checked</b> is the newest
fetch of the page. Click a column heading to sort; use the box and menus to filter.</p></div>

<div class="controls"><input id="q" placeholder="Filter sites or quotes…" aria-label="Filter">
<select id="g" aria-label="Group"><option value="">All groups</option>{''.join(f'<option value="{g}">{g} — {e(nm)}</option>' for g, nm in GROUP_NAMES.items() if g != "E1")}</select>
<select id="r" aria-label="Review"><option value="">Any review</option><option value="person">person</option><option value="AI-checked">AI-checked</option></select>
<span class="muted">Download: {downloads}</span><span id="count" class="muted"></span></div>
<div class="tw"><table id="t"><thead><tr><th>Site</th><th>Group</th><th>Licence</th><th>Perpetual</th><th>Ends on deletion</th>
<th>AI mentioned in terms</th><th>Key clause</th><th>Opt-out outside the terms</th><th>Copy date</th><th>Last checked</th><th>Last changed</th><th>Review</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table></div>

<section><h2>History</h2>
<p class="muted">Changes found by comparing Wayback Machine snapshots and our saved copies of each terms or seller page
since 2023-01-01. Each entry states the literal text edit and is marked "person" or "AI-checked". A change is dated by
the two copies it falls between, not by the day it was made.</p>
<ul>{''.join(hist) or '<li class="muted">No confirmed changes yet.</li>'}</ul>
{f'<p class="muted">{pending} detected change(s) are awaiting review and are not shown.</p>' if pending else ''}</section>

<section><h2>Sites we could not check</h2>
<p class="muted">Coverage: {checked} sites checked of {attempted} attempted. These sites are not counted anywhere above.</p><ul>{un}</ul>
{f'<p class="muted">Awaiting review, not shown: {e(", ".join(awaiting))}.</p>' if awaiting else ''}</section>

<section><h2>Method</h2>
<p>We found each site's legal pages by following links on its home page footer (then linked pages and sitemaps); we
did not guess URLs. Pages were fetched directly, through a proxy when blocked, and in a few listed cases rendered,
read from a recent Wayback Machine snapshot, or saved by hand from a browser (the table says which). Keyword rules
flagged clauses about AI, training, content licences and opt-outs; every row was then reviewed. Only the
seller-content clauses in each site's terms or seller agreement decide its group; AI mentions in privacy policies
are not counted.</p>
<p><b>Dates.</b> Quoted copies date from {span(dates)}; pages last checked {span(checks)}; this page generated {now()[:10]}.
History uses Wayback Machine snapshots from 2023-01-01.</p>
<p><b>Groups.</b></p><ul>{groups_legend}</ul>
<p><b>Licence strength.</b> <i>Broad</i> = the licence is worldwide <i>and</i> at least one of perpetual, irrevocable,
sublicensable or transferable, whatever purpose it states. <i>Limited</i> = tied to a narrow stated purpose (for example
"solely to operate the service") with none of those four words, or described as "limited". Anything else is
<i>unclear</i>. Negated words ("non-transferable") do not count. Broad markers take precedence over the word
"limited" in the text. The group B headline counts broad licences only.</p>
<p><b>Review.</b> {e(review_line)}</p>
<p><b>Headline counts, computed twice.</b></p><ul>{''.join(f'<li>{e(headline_text(h))}</li>' for h in hs)}</ul>
<p>"Opt-out outside the terms" is a reviewer's note on settings or pages outside the terms (for example a help-centre
setting). It is shown separately and never changes a site's group. Opt-outs were searched for in the terms read
only. {e(OPT_OUT_SCOPE)}</p>
<div class="box cannot"><h2>What this data cannot say</h2><ul style="margin:0">
<li>What any company actually does with seller content: only what its published terms said on the dates shown.</li>
<li>Anything about terms we could not read (listed above), private contracts, or app-only terms.</li>
<li>Whether a clause is enforceable or what it means for you. This is not legal advice.</li>
<li>Anything about marketplaces outside this list: counts are "X of N sites checked", never a share of all marketplaces.</li>
<li>When a change was made: only the two dated copies it falls between.</li></ul></div></section>
</div>
<script>
const t=document.getElementById("t"),q=document.getElementById("q"),g=document.getElementById("g"),rv=document.getElementById("r"),cnt=document.getElementById("count");
function f(){{const s=q.value.toLowerCase(),gv=g.value,rr=rv.value;let k=0;for(const r of t.tBodies[0].rows){{r.hidden=(gv&&r.dataset.g!==gv)||(rr&&r.dataset.r!==rr)||(s&&!r.textContent.toLowerCase().includes(s));if(!r.hidden)k++}}cnt.textContent=k+" of "+t.tBodies[0].rows.length+" rows shown"}}
q.oninput=f;g.onchange=f;rv.onchange=f;f();
[...t.tHead.rows[0].cells].forEach((th,i)=>{{let asc=true;th.onclick=()=>{{const rows=[...t.tBodies[0].rows];
rows.sort((a,b)=>{{const x=(a.cells[i].dataset.v||a.cells[i].textContent).trim(),y=(b.cells[i].dataset.v||b.cells[i].textContent).trim();
return (asc?1:-1)*x.localeCompare(y,undefined,{{numeric:true}})}});
[...t.tHead.rows[0].cells].forEach(c=>c.removeAttribute("aria-sort"));th.setAttribute("aria-sort",asc?"ascending":"descending");
asc=!asc;rows.forEach(r=>t.tBodies[0].appendChild(r))}}}});
</script></body></html>"""


def run(preview: bool = False) -> None:
    rows, unchecked, attempted = build(preview)
    con = connect()
    hist = history_items(con)
    pending = con.execute("SELECT COUNT(*) FROM changes_detected WHERE status='pending'").fetchone()[0]
    OUT.mkdir(exist_ok=True)
    name = "preview" if preview else "index"
    csv_name = "fine_print_index_preview.csv" if preview else "fine_print_index.csv"
    write_csv(OUT / csv_name, COLS, [{k: r[k] for k in COLS} for r in rows], encoding="utf-8-sig")
    line = method_counts(rows, con)
    shown = {r["site"] for r in rows} | {u["site"] for u in unchecked}
    awaiting = [x["site"] for x in read_csv(C.SITES_CSV) if x["site"] not in shown]
    (OUT / f"{name}.html").write_text(page(rows, unchecked, attempted, preview, hist, pending, line, awaiting),
                                      encoding="utf-8")
    if not preview:
        export_out(con, rows)
        import shutil
        for fn in ("terms.csv", "changes.csv", "README.md"):     # the page links these next to index.html
            shutil.copyfile(OUT_DIR / fn, OUT / fn)
        dist = C.ROOT / "dist"                                     # self-contained static folder (never deployed here)
        dist.mkdir(exist_ok=True)
        for old in dist.iterdir():                                 # only our own generated files live here
            if old.is_file() and old.name != "summary.md":   # summary.md is written separately
                old.unlink()
        for fn in ("index.html", "terms.csv", "changes.csv", "README.md"):
            shutil.copyfile(OUT / fn, dist / fn)
        from .summary import write as write_summary
        write_summary()                                            # dist/summary.md
        print(f"  dist/: {', '.join(sorted(x.name for x in dist.iterdir()))}")
        print(f"  out/: terms.csv ({len(rows)} rows), changes.csv ({len(confirmed_changes(con))} rows), README.md")
    print("  review:", line)
    for h in headline_sets(rows):
        print("  headlines,", headline_text(h))
    c = Counter(r["group"] for r in rows)
    print(f"publish{' --preview' if preview else ''}: {len(rows)} sites in table ({dict(sorted(c.items()))}); "
          f"{len(unchecked)} in 'could not check'; {len(hist)} published change(s) in History ({pending} pending); "
          f"-> {(OUT / (name + '.html')).relative_to(C.ROOT)}")
    if not preview and not rows:
        print("  (no site has a confirmed group yet: confirm groups in the Sites tab of `python -m tracker review`)")


README = """# Etsy-alternatives AI-training terms: data exports

Written by `python -m tracker publish`. Both files are UTF-8 with BOM (opens in Excel).

Every row links to a page we saved: `source_url` / `from_source` / `to_source` are the live page or Wayback Machine
snapshot the quote was read from. In changes.csv, `from_saved` / `to_saved` are the paths of our saved text of
that exact copy (in data/raw/ of this project; that folder is not in the public repository because of its size,
so use source_url to check a quote). A claim without a saved page is never exported. Rows with no key quote
(group E2, key_quote "not found") point at the terms copy we read.

{headlines}
## terms.csv (one row per reviewed site whose terms we could read)

Sites whose terms we could not read (group E1, for example blocked by robots.txt) are not in terms.csv; they are
listed under "Sites we could not check" on the page. A site without a saved copy is never exported.


| column | meaning |
|---|---|
| site | marketplace or shop builder |
| group | A trains and says so · B broad licence, no AI-training clause · C opt-out available · D explicit ban / promise not to train · E2 readable, nothing found |
| licence_strength | broad / limited / unclear / not found: strength of the seller-content licence in the terms (rule below) |
| perpetual | yes / no / unclear: a sentence granting a licence over seller content says perpetual or irrevocable (sentences covering only comments, reviews, feedback, Submissions or UGC do not count); no = the licence ends when content is removed |
| ai_mentioned_in_terms | yes / no: AI wording anywhere in the terms or seller agreement |
| key_quote | exact quote of the deciding clause (starts at a sentence start; over 40 words is cut to 40 + " …"); "not found" if none |
| source_url | the page the quote was read from (with a text fragment that highlights it) |
| fetched_at | when we fetched or saved that copy (UTC) |
| copy_date | date of the text the quote was read from: the snapshot date for a Wayback Machine copy (for example Mercari, whose live terms our fetcher could not read), the save date for a copy saved by hand from a browser, otherwise the fetch date |
| copy_source | live / live page (section cut from a combined page) / Wayback Machine snapshot / saved by hand from a browser |
| review | "person" = group and key quote confirmed by a person; "AI-checked" = checked by Claude against the saved page, with its evidence note, not yet confirmed by a person |
| note_review | "AI-checked": every note is text written by Claude and checked against the saved page, not confirmed by a person |
| note | extra wording shown under the group (for example Vinted's licence wording, ArtStation's Safety and Discovery Tools licence) |
| second_quote / second_quote_source | a second exact clause shown next to the key quote (Etsy's no-copycat promise); its review status is AI-checked unless a person confirmed it |

## Licence rule

- broad = the licence is worldwide AND at least one of perpetual, irrevocable, sublicensable, transferable,
  regardless of the stated purpose.
- limited = tied to a narrow stated purpose (for example "solely to operate the service") with none of those four
  words, or described as "limited".
- unclear = anything else. Negated words ("non-transferable") never count.
- Broad markers take precedence over the word "limited" in the text.

## changes.csv (one row per published change)

| column | meaning |
|---|---|
| site, page | site and page (terms / seller) |
| from, to | dates of the two saved copies the change falls between (not the day it was made) |
| literal_change | the literal text edit, e.g. "removed the word 'solely' ..." |
| from_source, to_source | the two copies (Wayback snapshot or live URL) |
| from_saved, to_saved | our saved text of each copy |
| review | "person" or "AI-checked" (as above) |

The data says what published terms said on the dates checked. It does not say what a company does in practice and
is not legal advice.
"""


def export_out(con, rows: list[dict]) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    write_csv(OUT_DIR / "terms.csv", TERMS_COLS, [{
        "site": r["site"], "group": r["group"], "licence_strength": r["licence_strength"], "perpetual": r["perpetual"],
        "ai_mentioned_in_terms": r["ai_mentioned_in_terms"], "key_quote": r["key_quote"] or "not found",
        "source_url": r["source_url"], "fetched_at": r["_fetched"],
        "copy_date": r["copy_date"], "copy_source": r["copy_source"], "review": r["review"],
        "note": r.get("note", ""), "note_review": "AI-checked" if r.get("note") else "",
        "second_quote": r.get("second_quote", ""),
        "second_quote_source": r.get("second_source", "")}
        for r in rows], encoding="utf-8-sig")
    def saved(pid):
        p = con.execute("SELECT text_path FROM pages WHERE id=?", (pid,)).fetchone()
        return p["text_path"] if p else ""
    from .changes_review import change_rows
    urls = {c["id"]: c for c in change_rows(con)}
    write_csv(OUT_DIR / "changes.csv", CHANGES_COLS, [{
        "site": c["site"], "page": c["doc_type"], "from": c["from_date"], "to": c["to_date"],
        "literal_change": c["literal_change"] or "", "from_source": urls[c["id"]]["from_url"],
        "to_source": urls[c["id"]]["to_url"], "from_saved": saved(c["from_page"]), "to_saved": saved(c["to_page"]),
        "review": c["review"]} for c in confirmed_changes(con)], encoding="utf-8-sig")
    hs = headline_sets(rows)
    nl = chr(10)
    block = ("## Headline counts (computed twice)" + nl * 2 + "".join(f"- {headline_text(h)}{nl}" for h in hs)
             + nl + f"Counts are of the alternatives in terms.csv; {REFERENCE} is a reference row and is not counted. "
             + "The published headline boxes use the first set. " + OPT_OUT_SCOPE + nl)
    (OUT_DIR / "README.md").write_text(README.replace("{headlines}", block), encoding="utf-8")
