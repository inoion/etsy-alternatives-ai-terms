"""Site-level review (second tab of `python -m tracker review`).

One row per active site: proposed group, licence_strength, perpetual, ends_on_deletion, top 2 deciding quotes,
an AI keyword scan of the terms/seller text, links to the saved text and the live URL.
Statuses: pending | ai_checked (set only by Claude, with an evidence note) | confirmed (a person only).
Person actions: confirm group | change group | fix quote (pick another clause, then confirm) | mark unreadable
(= confirmed E1) | undo. Confirming a site also confirms its key quote (the clause shown on the card).
Published: confirmed and ai_checked sites, marked "person" / "AI-checked" in the Review column.
Review queue (round 8): a = all A, D, E1, E2; b = B with ai_mentioned_in_terms yes; c = seeded random sample of 10
other B sites (QUEUE_SEED); d = the rest ("AI-checked, optional").
Saved in table site_reviews and review/sites_review.csv (UTF-8 BOM, Excel-editable while the server is stopped).
"""
from __future__ import annotations

import random
import re

from . import config as C
from .csvio import append_row, edited_since_export, mark_exported, read_csv, write_csv
from .db import now
from .groups import GROUP_NAMES, ai_mentioned_in_terms, doc_state, group_label, proposed_group, site_licence

SITES_CSV_OUT = C.ROOT / "review" / "sites_review.csv"
SITES_LOG = C.ROOT / "review" / "site_decisions_log.csv"
GROUPS = list(GROUP_NAMES)
QUEUE_SEED = 20261209
SAMPLE_SIZE = 10
QUEUE_NAMES = {"a": "a · A, D and E sites", "b": "b · B sites whose terms mention AI",
               "c": f"c · random sample of {SAMPLE_SIZE} other B sites", "d": "d · AI-checked, optional"}
CLAUSE_LOG = C.ROOT / "review" / "decisions_log.csv"
CLAUSE_LOG_COLS = ["at", "ckey", "site", "action", "status", "content_scope", "actor", "direction", "reviewer_note"]
COLS = ["site", "status", "review", "queue", "group", "proposed_group", "key_quote", "key_ckey",
        "licence_strength", "perpetual", "ends_on_deletion",
        "ai_keyword_hits", "ai_hits_strict", "chars_scanned", "reviewer_note", "reviewed_at",
        "opt_out_outside_terms", "opt_out_url", "dated_evidence"]
LOG_COLS = ["at", "site", "action", "status", "group", "reviewer_note"]

# AI keyword scan of terms/seller text (the user's list)
AI_SCAN = re.compile(r"\bAI\b|artificial intelligence|machine[- ]learning|generative|\bLLMs?\b|\btrain\w*"
                     r"|\bmodels?\b|data[- ]mining", re.I)
_AI_UPPER = re.compile(r"\bAI\b")      # "AI" only in capitals (avoid e.g. "ai" in other words/languages)
# strict AI metric (user, round 7): no "train" / "model" / "data mining"; "AI" only in capitals
AI_STRICT = re.compile(r"\bAI\b|(?i:artificial intelligence|machine learning|generative|large language model|\bLLM\b)")


def ai_hits(text: str) -> int:
    return sum(1 for m in AI_SCAN.finditer(text) if m.group(0).lower() != "ai" or _AI_UPPER.match(m.group(0)))


def ai_hits_strict(text: str) -> int:
    return len(AI_STRICT.findall(text))


def store_strict(con) -> int:
    """pages.ai_hits_strict for every saved page (live, manual, Wayback) with text. Offline."""
    if "ai_hits_strict" not in {r[1] for r in con.execute("PRAGMA table_info(pages)")}:
        con.execute("ALTER TABLE pages ADD COLUMN ai_hits_strict INTEGER")
    n = 0
    for pid, tp in con.execute("SELECT id, text_path FROM pages WHERE text_path IS NOT NULL").fetchall():
        f = C.ROOT / tp
        if f.exists():
            con.execute("UPDATE pages SET ai_hits_strict=? WHERE id=?", (ai_hits_strict(f.read_text(encoding="utf-8")), pid))
            n += 1
    con.commit()
    return n


TOPIC_RANK = {"ai_training": 0, "no_training_promise": 1, "opt_out": 2, "licence": 3}


def ensure(con) -> None:
    con.execute("""CREATE TABLE IF NOT EXISTS site_reviews (site TEXT PRIMARY KEY, status TEXT, group_final TEXT,
                   proposed_group TEXT, unreadable INTEGER DEFAULT 0, note TEXT, reviewed_at TEXT)""")
    if "key_ckey" not in {r[1] for r in con.execute("PRAGMA table_info(site_reviews)")}:
        con.execute("ALTER TABLE site_reviews ADD COLUMN key_ckey TEXT")
    if "public_reason" not in {r[1] for r in con.execute("PRAGMA table_info(site_reviews)")}:
        con.execute("ALTER TABLE site_reviews ADD COLUMN public_reason TEXT")   # E1 reason shown on the page
    con.commit()


def review_label(status: str) -> str:
    return {"confirmed": "person", "ai_checked": "AI-checked"}.get(status, "")


YOU_GRANT = re.compile(r"\b(you|users?|sellers?|creators?|customers?)\b[^.]{0,30}\bgrant\w*\b", re.I)
LEAD_IN = re.compile(r"\b(the|this) (below|following) licen[cs]e|licen[cs]e (set forth )?below\b|\bas follows\b", re.I)
GRANT_RX = re.compile(r"\bgrant\w*\b[^.]*\blicen[cs]e|\blicen[cs]e\w*\b[^.]*\bgrant", re.I)


def display_quote(c: dict) -> dict:
    """A licence clause whose stored quote is a heading or a lead-in ("License.", "we need licenses from you ...")
    is shown with the first sentence of the SAME paragraph that grants the licence (exact text, sentence start,
    40-word cap). The clause row itself is unchanged; quote_rule says when this was applied."""
    from .extract import make_quote
    from .verified import sentences
    c = dict(c)
    c["quote_rule"] = ""
    q = c["quote"] or ""
    lead_in = not YOU_GRANT.search(q) or LEAD_IN.search(q)
    if c.get("topic") != "licence" or not lead_in or not c.get("paragraph"):
        return c
    for sn in sentences(c["paragraph"]):
        if sn != q and GRANT_RX.search(sn) and YOU_GRANT.search(sn) and not LEAD_IN.search(sn):
            c["stored_quote"], c["quote"] = c["quote"], make_quote(sn, 0)
            c["quote_rule"] = "grant sentence of the same paragraph (stored quote was a heading or lead-in)"
            break
    return c


def copy_info(con, page_id) -> dict:
    """Which copy a quote was read from. Not every "current" copy is a live fetch: Wayback snapshots
    (wayback-current, e.g. Mercari) and hand-saved browser copies (manual) carry their own date and source."""
    p = con.execute("SELECT url, final_url, source, method, snapshot_ts, fetched_at FROM pages WHERE id=?",
                    (page_id,)).fetchone() if page_id else None
    if not p:
        return {"copy_date": "", "copy_source": "", "copy_url": "", "older_copy": False}
    if p["source"] == "wayback" and p["snapshot_ts"]:
        ts = p["snapshot_ts"]
        return {"copy_date": f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", "copy_url": p["final_url"] or p["url"],
                "copy_source": "Wayback Machine snapshot (live page not readable by our fetcher)", "older_copy": True}
    if p["method"] == "manual":
        return {"copy_date": (p["fetched_at"] or "")[:10], "copy_url": p["url"], "older_copy": True,
                "copy_source": "saved by hand from a browser (live page not readable by our fetcher)"}
    if p["method"] == "slice":
        return {"copy_date": (p["fetched_at"] or "")[:10], "copy_url": p["url"], "older_copy": False,
                "copy_source": "live page (section cut from a combined page)"}
    return {"copy_date": (p["fetched_at"] or "")[:10], "copy_url": p["url"], "copy_source": "live", "older_copy": False}


def key_candidates(con, site: str) -> list[dict]:
    """Seller-content clauses from terms/seller pages that can be a site's key quote, best first."""
    rows = con.execute("""SELECT c.ckey, c.topic, c.quote, c.paragraph, c.doc_type, c.licence_strength, c.review_visible,
                          c.reviewer_status, p.url, p.fetched_at, p.text_path, p.id AS page_id FROM clauses c JOIN pages p ON p.id=c.page_id WHERE c.site=?
                          AND c.content_scope='seller_content' AND c.doc_type IN ('terms','seller')
                          AND c.topic IN ('ai_training','no_training_promise','opt_out','licence')""",
                       (site,)).fetchall()
    rows = [display_quote(r) for r in rows if (r["topic"] != "opt_out" or r["review_visible"])
            and r["reviewer_status"] != "rejected"]
    rows.sort(key=lambda r: (TOPIC_RANK[r["topic"]], {"broad": 0, "limited": 1}.get(r["licence_strength"], 2)))
    return rows


def key_clause(con, site: str, rv=None) -> dict | None:
    """The clause shown as the site's key quote: the one a reviewer (or Claude) tied to the site, else the best."""
    rv = rv if rv is not None else con.execute("SELECT * FROM site_reviews WHERE site=?", (site,)).fetchone()
    if rv and rv["key_ckey"]:
        r = con.execute("""SELECT c.ckey, c.topic, c.quote, c.paragraph, c.doc_type, c.licence_strength, c.reviewer_status, p.url,
                           p.fetched_at, p.text_path, p.id AS page_id FROM clauses c JOIN pages p ON p.id=c.page_id WHERE c.ckey=?""", (rv["key_ckey"],)).fetchone()
        if r:
            return display_quote(r)
    if rv and rv["unreadable"]:
        return None
    c = key_candidates(con, site)
    return c[0] if c else None


def _set_clause(con, ckey: str, status: str, site: str, action: str, note: str) -> None:
    r = con.execute("SELECT * FROM clauses WHERE ckey=?", (ckey,)).fetchone()
    if not r or r["reviewer_status"] == status:
        return
    con.execute("UPDATE clauses SET reviewer_status=?, notes=?, reviewed_at=? WHERE ckey=?",
                (status, note, now() if status != "pending" else None, ckey))
    CLAUSE_LOG.parent.mkdir(exist_ok=True)
    append_row(CLAUSE_LOG, CLAUSE_LOG_COLS, [now(), ckey, site, action, status, r["content_scope"], r["actor"],
                                              r["direction"], note])


def queue_of(con, sites: list[dict]) -> dict[str, str]:
    """site -> queue bucket a/b/c/d (see module doc). The sample is seeded, so it is the same on every run."""
    out, rest_b = {}, []
    for s in sites:
        g, _ = proposed_group(con, s)
        if g != "B":
            out[s["site"]] = "a"
        elif ai_mentioned_in_terms(con, s["site"]).startswith("yes"):
            out[s["site"]] = "b"
        else:
            rest_b.append(s["site"])
    sample = set(random.Random(QUEUE_SEED).sample(sorted(rest_b), min(SAMPLE_SIZE, len(rest_b))))
    for site in rest_b:
        out[site] = "c" if site in sample else "d"
    return out


def ai_scan(con, s: dict) -> dict:
    from .extract import current_docs, make_quote, page_lines
    hits, quotes, chars, pages, strict = 0, [], 0, [], 0
    for doc, url, page in current_docs(con, s):
        if doc not in ("terms", "seller"):
            continue
        chars += page["text_len"] or 0
        # both counts use the same unit: sentences/paragraphs of 6+ words (menus and headings are skipped)
        pages.append({"doc": doc, "url": url, "page_id": page["id"], "method": page["method"],
                      "fetched_at": page["fetched_at"], "chars": page["text_len"]})
        for _, line in page_lines(page):
            strict += ai_hits_strict(line)
            ms = [m for m in AI_SCAN.finditer(line) if m.group(0).lower() != "ai" or _AI_UPPER.match(m.group(0))]
            if not ms:
                continue
            hits += len(ms)
            q = make_quote(line, ms[0].start())
            if q not in quotes and len(quotes) < 8:
                quotes.append(q)
    return {"hits": hits, "quotes": quotes, "chars": chars, "pages": pages, "strict": strict}


def top_quotes(con, site: str) -> list[dict]:
    rows = con.execute("""SELECT topic, quote, doc_type, licence_strength, review_visible FROM clauses WHERE site=?
                          AND content_scope='seller_content' AND doc_type IN ('terms','seller')
                          AND reviewer_status!='rejected' AND topic IN ('ai_training','no_training_promise','opt_out',
                          'licence')""", (site,)).fetchall()
    rows = [r for r in rows if r["topic"] != "opt_out" or r["review_visible"]]
    rows.sort(key=lambda r: (TOPIC_RANK[r["topic"]], {"broad": 0, "limited": 1}.get(r["licence_strength"], 2)))
    return [{"topic": r["topic"], "doc": r["doc_type"], "quote": r["quote"],
             "strength": r["licence_strength"] or ""} for r in rows[:2]]


def site_rows(con) -> list[dict]:
    from .changes_review import dated_evidence, extras
    ensure(con)
    out = []
    active = [s for s in read_csv(C.SITES_CSV) if not s["url_status"].startswith("skipped")]
    queue = queue_of(con, active)
    for s in active:
        g, why = proposed_group(con, s)
        li = site_licence(con, s)
        scan = ai_scan(con, s)
        rv = con.execute("SELECT * FROM site_reviews WHERE site=?", (s["site"],)).fetchone()
        tstate = doc_state(con, s, "terms")
        out.append({
            "site": s["site"], "batch": s.get("batch", ""), "proposed_group": g,
            "proposed_label": group_label(g, li["licence_strength"]), "why": why, **li,
            "top_quotes": top_quotes(con, s["site"]), "ai_hits": scan["hits"], "ai_quotes": scan["quotes"],
            "chars": scan["chars"], "pages": scan["pages"], "terms_state": tstate[0],
            "ai_note": (f"0 AI keyword hits in {scan['chars']:,} characters" if scan["hits"] == 0 and scan["chars"]
                        else f"{scan['hits']} AI keyword hits in {scan['chars']:,} characters"),
            "status": rv["status"] if rv else "pending", "group": (rv["group_final"] if rv else "") or "",
            "unreadable": bool(rv and rv["unreadable"]), "reviewer_note": (rv["note"] if rv else "") or "",
            "reviewed_at": (rv["reviewed_at"] if rv else "") or "",
            "stale": bool(rv and rv["status"] != "pending" and rv["proposed_group"] != g),
            "ai_hits_strict": scan["strict"], "dated_evidence": dated_evidence(con, s), **extras(con, s["site"]),
            "review": review_label(rv["status"] if rv else ""), "queue": queue[s["site"]],
            "queue_name": QUEUE_NAMES[queue[s["site"]]], "key": (kc := key_clause(con, s["site"], rv)),
            "copy": copy_info(con, kc["page_id"] if kc else (tstate[1]["id"] if tstate[1] is not None else None)),
            "candidates": [{"ckey": c["ckey"], "topic": c["topic"], "doc": c["doc_type"], "quote": c["quote"],
                            "strength": c["licence_strength"] or "", "status": c["reviewer_status"]}
                           for c in key_candidates(con, s["site"])[:15]],
        })
    out.sort(key=lambda r: (r["queue"], {"A": 0, "D": 1, "C": 2, "E1": 3, "E2": 4}.get(r["proposed_group"], 5),
                            r["site"].lower()))
    return out


def apply_site(con, site: str, action: str, group: str = "", note: str = "", ckey: str = "",
               reason: str = "") -> dict:
    """Person: confirm | change | fix_quote (ckey = the clause to use) | unreadable | reset.
    Claude: ai_check (group + evidence note required); never sets confirmed.
    confirm/change/fix_quote also confirm the key clause; ai_check marks it ai_checked; reset puts it back to pending."""
    ensure(con)
    s = next((r for r in read_csv(C.SITES_CSV) if r["site"] == site), None)
    if not s:
        raise KeyError(site)
    pg, _ = proposed_group(con, s)
    cur = con.execute("SELECT * FROM site_reviews WHERE site=?", (site,)).fetchone()
    if ckey:
        ok = {c["ckey"] for c in key_candidates(con, site)}
        if ckey not in ok:
            raise ValueError("that clause is not a seller-content clause of this site")
    if action == "confirm":
        status, final, unread = "confirmed", pg, 0
    elif action in ("change", "fix_quote", "ai_check"):
        group = group or pg
        if group not in GROUPS:
            raise ValueError(f"group must be one of {GROUPS}")
        status, final, unread = ("ai_checked" if action == "ai_check" else "confirmed"), group, 0
        if action == "fix_quote" and not ckey:
            raise ValueError("fix_quote needs the clause to use")
        if action == "ai_check":
            if not note.strip():
                raise ValueError("ai_check needs an evidence note")
            if cur and cur["status"] == "confirmed":
                raise ValueError("already confirmed by a person; Claude does not overwrite that")
            unread = 1 if group == "E1" else 0
    elif action == "unreadable":
        status, final, unread = "confirmed", "E1", 1
        note = note or "marked unreadable by reviewer"
    elif action == "reset":
        status, final, unread = "pending", "", 0
    else:
        raise ValueError(f"unknown action {action}")
    old_key = cur["key_ckey"] if cur else None
    if status == "pending" or unread:
        key = None
    else:
        key = ckey or old_key or ((key_candidates(con, site) or [{}])[0].get("ckey"))
    con.execute("""INSERT INTO site_reviews (site, status, group_final, proposed_group, unreadable, note, reviewed_at,
                   key_ckey, public_reason) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(site) DO UPDATE SET status=excluded.status,
                   group_final=excluded.group_final, proposed_group=excluded.proposed_group,
                   unreadable=excluded.unreadable, note=excluded.note, reviewed_at=excluded.reviewed_at,
                   key_ckey=excluded.key_ckey, public_reason=excluded.public_reason""",
                (site, status, final, pg, unread, note, now() if status != "pending" else None, key,
                 reason if unread else ""))
    tag = "site " + action
    if old_key and old_key != key:            # the old key quote is no longer tied to this site
        _set_clause(con, old_key, "pending", site, tag + " (key quote released)", "")
    if key:
        kc = con.execute("SELECT reviewer_status FROM clauses WHERE ckey=?", (key,)).fetchone()
        if status == "confirmed":
            _set_clause(con, key, "confirmed", site, tag, f"key quote of site {site}, confirmed with its group")
        elif kc and kc["reviewer_status"] != "confirmed":
            _set_clause(con, key, "ai_checked", site, tag, f"key quote of site {site} (AI-checked)")
    con.commit()
    SITES_LOG.parent.mkdir(exist_ok=True)
    append_row(SITES_LOG, LOG_COLS, [now(), site, action, status, final, note])
    return {"site": site, "status": status, "group": final, "unreadable": bool(unread), "reviewer_note": note,
            "review": review_label(status), "key": key_clause(con, site)}


def export_sites(con, data: list[dict] | None = None) -> int:
    data = data if data is not None else site_rows(con)
    SITES_CSV_OUT.parent.mkdir(exist_ok=True)
    write_csv(SITES_CSV_OUT, COLS, [{
        "site": r["site"], "status": r["status"], "review": r["review"], "queue": r["queue"], "group": r["group"],
        "proposed_group": r["proposed_group"], "key_quote": (r["key"] or {}).get("quote", ""),
        "key_ckey": (r["key"] or {}).get("ckey", ""),
        "licence_strength": r["licence_strength"], "perpetual": r["perpetual"],
        "ends_on_deletion": r["ends_on_deletion"], "ai_keyword_hits": r["ai_hits"],
        "ai_hits_strict": r["ai_hits_strict"], "chars_scanned": r["chars"],
        "reviewer_note": r["reviewer_note"], "reviewed_at": r["reviewed_at"],
        "opt_out_outside_terms": r["opt_out_outside_terms"], "opt_out_url": r["opt_out_url"],
        "dated_evidence": r["dated_evidence"]} for r in data], encoding="utf-8-sig")
    mark_exported(SITES_CSV_OUT)
    return len(data)


def import_sites(con) -> tuple[int, list[str]]:
    """Edits made in Excel (server stopped): status pending/confirmed and group."""
    if not edited_since_export(SITES_CSV_OUT):
        return 0, []
    ensure(con)
    try:
        data = read_csv(SITES_CSV_OUT, encoding="utf-8-sig")
    except UnicodeDecodeError:
        data = read_csv(SITES_CSV_OUT, encoding="cp1252")
    from .changes_review import extras, save_extras
    n, problems = 0, []
    for i, r in enumerate(data, start=2):
        if "opt_out_outside_terms" in r:      # reviewer-filled, independent of the group decision
            ex = extras(con, r["site"])
            txt, url = (r.get("opt_out_outside_terms") or "").strip(), (r.get("opt_out_url") or "").strip()
            if (txt, url) != (ex["opt_out_outside_terms"], ex["opt_out_url"]):
                try:
                    save_extras(con, r["site"], txt, url)
                    n += 1
                except ValueError as e:
                    problems.append(f"line {i}: {e}")
        cur = con.execute("SELECT * FROM site_reviews WHERE site=?", (r["site"],)).fetchone()
        status, group, note = (r.get("status") or "").strip().lower(), (r.get("group") or "").strip(), \
            r.get("reviewer_note") or ""
        if status == "ai_checked" and cur and cur["status"] == "ai_checked":
            if (cur["group_final"] or "") != group or (cur["note"] or "") != note:
                problems.append(f"line {i}: an ai_checked row can only become pending or confirmed")
            continue
        if status not in ("pending", "confirmed"):
            problems.append(f"line {i}: status '{status}' must be pending or confirmed (ai_checked is set by Claude)")
            continue
        if status == "confirmed" and group not in GROUPS:
            problems.append(f"line {i}: group '{group}' must be one of {GROUPS}")
            continue
        same = (cur and cur["status"] == status and (cur["group_final"] or "") == group
                and (cur["note"] or "") == note) or (not cur and status == "pending")
        if same:
            continue
        try:
            if status == "pending":
                apply_site(con, r["site"], "reset", note=note)
            else:
                apply_site(con, r["site"], "change", group, note)
            n += 1
        except KeyError:
            problems.append(f"line {i}: site {r['site']} not in sites.csv")
    return n, problems


def final_groups(con) -> dict[str, str]:
    """Reviewed site groups (confirmed by a person or AI-checked): what the published table uses."""
    ensure(con)
    return {r["site"]: r["group_final"] for r in con.execute(
        "SELECT site, group_final FROM site_reviews WHERE status IN ('confirmed','ai_checked')")}


def final_reviews(con) -> dict[str, dict]:
    ensure(con)
    return {r["site"]: {"group": r["group_final"], "review": review_label(r["status"]), "status": r["status"],
                        "reason": r["public_reason"] or ""}
            for r in con.execute("SELECT * FROM site_reviews WHERE status IN ('confirmed','ai_checked')")}
