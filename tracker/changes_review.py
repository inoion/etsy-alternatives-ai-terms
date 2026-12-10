"""Changes tab + per-site extras for `python -m tracker review`.

Changes: one row per detected change (table changes_detected, filled by `verify-diffs`), with before/after quotes,
dates and the proposed verdict.
Statuses: pending | ai_checked (Claude checked it against both saved copies; ai_verdict real/reject + evidence note) |
confirmed / rejected (a person only). Published: confirmed, plus ai_checked with ai_verdict=real, each marked
"person" or "AI-checked". Every change carries literal_change: the literal text edit ("removed the word 'solely'
..."), never a rules label such as "limited -> broad".
Saved in the DB at once, logged to review/change_decisions_log.csv and exported to review/changes_review.csv
(UTF-8 BOM, Excel-editable while the server is stopped: status pending/confirmed/rejected, literal_change,
reviewer_note).

Site extras (table site_extra):
- opt_out_outside_terms + opt_out_url: free text the reviewer fills in (e.g. a help-centre setting). Published as
  its own column; never used for a group.
- dated_evidence (computed, read-only): for a site whose current terms are incomplete/unreadable, the latest
  full-length Wayback copy and its deciding quote. Shown for context; never used for the current group.
"""
from __future__ import annotations

import difflib
import re

from . import config as C
from .csvio import append_row, edited_since_export, mark_exported, read_csv, write_csv
from .db import now

CHANGES_CSV = C.ROOT / "review" / "changes_review.csv"
CHANGES_LOG = C.ROOT / "review" / "change_decisions_log.csv"
CH_COLS = ["id", "site", "doc_type", "fact", "kind", "from_date", "to_date", "quote_before", "quote_after",
           "literal_change", "proposed_verdict", "diff_file", "status", "ai_verdict", "review", "reviewer_note",
           "reviewed_at"]
CH_LOG_COLS = ["at", "id", "site", "fact", "action", "status", "reviewer_note"]
STATUSES = ("pending", "ai_checked", "confirmed", "rejected")
PERSON_STATUSES = ("pending", "confirmed", "rejected")      # what a person can set (page or CSV)


def review_label(status: str) -> str:
    return {"confirmed": "person", "rejected": "person", "ai_checked": "AI-checked"}.get(status, "")


def literal_change(before: str, after: str) -> str:
    """The literal text edit between two versions of one sentence (full sentences in, short words out)."""
    from .extract import make_quote
    if not before and not after:
        return ""
    if not before:
        return f"added the sentence “{make_quote(after, 0)}”"
    if not after:
        return f"removed the sentence “{make_quote(before, 0)}”"
    a, b = before.split(), after.split()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    if not ops:
        return "no wording change in this sentence"
    if len(ops) > 4 or sm.ratio() < 0.6:
        return f"rewrote the sentence; before: “{make_quote(before, 0)}” after: “{make_quote(after, 0)}”"
    parts = []
    for op, i1, i2, j1, j2 in ops:
        old, new = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if op == "delete":
            parts.append(f"removed the word{'s' if i2 - i1 > 1 else ''} ‘{old}’")
        elif op == "insert":
            parts.append(f"added ‘{new}’" + (f" after ‘{a[i1 - 1]}’" if i1 else ""))
        else:
            parts.append(f"replaced ‘{old}’ with ‘{new}’")
    return "; ".join(parts)


def ensure(con) -> None:
    from .verified import ensure as ensure_changes
    ensure_changes(con)
    cols = {r[1] for r in con.execute("PRAGMA table_info(changes_detected)")}
    for col in ("ai_verdict", "literal_change"):
        if col not in cols:
            con.execute(f"ALTER TABLE changes_detected ADD COLUMN {col} TEXT")
    con.execute("""CREATE TABLE IF NOT EXISTS site_extra (site TEXT PRIMARY KEY, opt_out_outside_terms TEXT,
                   opt_out_url TEXT, updated_at TEXT)""")
    con.commit()


# ------------------------------------------------------------------ changes
def change_rows(con) -> list[dict]:
    ensure(con)
    out = []
    for r in con.execute("SELECT * FROM changes_detected ORDER BY site, doc_type, from_date, fact"):
        d = dict(r)
        d["from_url"] = _archive(con, r["from_page"], r["url"])
        d["to_url"] = _archive(con, r["to_page"], r["url"])
        d["review"] = review_label(r["status"])
        d["published"] = is_published(d)
        out.append(d)
    return out


def _archive(con, pid, url) -> str:
    p = con.execute("SELECT source, snapshot_ts FROM pages WHERE id=?", (pid,)).fetchone()
    if p and p["source"] == "wayback" and p["snapshot_ts"]:
        return f"https://web.archive.org/web/{p['snapshot_ts']}/{url}"
    return url


def is_published(r) -> bool:
    return r["status"] == "confirmed" or (r["status"] == "ai_checked" and r["ai_verdict"] == "real")


def apply_change(con, cid: int, action: str, note: str = "", literal: str | None = None, verdict: str = "") -> dict:
    """Person actions: confirm | reject | reset. Claude: ai_check (verdict real/reject, evidence note required)."""
    ensure(con)
    r = con.execute("SELECT * FROM changes_detected WHERE id=?", (cid,)).fetchone()
    if not r:
        raise KeyError(cid)
    status = {"confirm": "confirmed", "reject": "rejected", "reset": "pending", "ai_check": "ai_checked"}.get(action)
    if not status:
        raise ValueError(f"unknown action {action}")
    ai_verdict = r["ai_verdict"]
    if action == "ai_check":
        if verdict not in ("real", "reject") or not note.strip():
            raise ValueError("ai_check needs verdict real/reject and an evidence note")
        ai_verdict = verdict
    lit = r["literal_change"] if literal is None else literal.strip()
    con.execute("UPDATE changes_detected SET status=?, reviewer_note=?, reviewed_at=?, ai_verdict=?, literal_change=? "
                "WHERE id=?", (status, note, now() if status != "pending" else None, ai_verdict, lit, cid))
    con.commit()
    CHANGES_LOG.parent.mkdir(exist_ok=True)
    append_row(CHANGES_LOG, CH_LOG_COLS, [now(), cid, r["site"], r["fact"], action, status, note])
    return {"id": cid, "status": status, "reviewer_note": note, "ai_verdict": ai_verdict or "",
            "literal_change": lit or "", "review": review_label(status),
            "published": status == "confirmed" or (status == "ai_checked" and ai_verdict == "real")}


def export_changes(con) -> int:
    data = change_rows(con)
    CHANGES_CSV.parent.mkdir(exist_ok=True)
    write_csv(CHANGES_CSV, CH_COLS, [{k: (r.get(k) if r.get(k) is not None else "") for k in CH_COLS} for r in data],
              encoding="utf-8-sig")
    mark_exported(CHANGES_CSV)
    return len(data)


def import_changes(con) -> tuple[int, list[str]]:
    if not edited_since_export(CHANGES_CSV):
        return 0, []
    ensure(con)
    try:
        data = read_csv(CHANGES_CSV, encoding="utf-8-sig")
    except UnicodeDecodeError:
        data = read_csv(CHANGES_CSV, encoding="cp1252")
    n, problems = 0, []
    for i, r in enumerate(data, start=2):
        st, note = (r.get("status") or "").strip().lower(), r.get("reviewer_note") or ""
        lit = r.get("literal_change")
        if st not in STATUSES:
            problems.append(f"line {i}: status '{st}' must be one of {list(STATUSES)}")
            continue
        cur = con.execute("SELECT status, reviewer_note, literal_change FROM changes_detected WHERE id=?",
                          (r.get("id") or "0",)).fetchone() if (r.get("id") or "").isdigit() else None
        if not cur:
            problems.append(f"line {i}: change id {r.get('id')} not found")
            continue
        lit = (cur["literal_change"] or "") if lit is None else lit.strip()
        if cur["status"] == st and (cur["reviewer_note"] or "") == note and (cur["literal_change"] or "") == lit:
            continue
        if st == "ai_checked" and cur["status"] != "ai_checked":
            problems.append(f"line {i}: ai_checked is set by Claude only; use pending/confirmed/rejected")
            continue
        if st == "ai_checked":       # only the literal text or note was edited: keep the AI check
            con.execute("UPDATE changes_detected SET literal_change=?, reviewer_note=? WHERE id=?", (lit, note, r["id"]))
            con.commit()
        else:
            apply_change(con, int(r["id"]), {"confirmed": "confirm", "rejected": "reject", "pending": "reset"}[st],
                         note, lit)
        n += 1
    return n, problems


def confirmed_changes(con) -> list[dict]:
    """Changes that are published: confirmed by a person, or AI-checked as real (marked by `review`)."""
    ensure(con)
    out = []
    for r in con.execute("SELECT * FROM changes_detected ORDER BY site, from_date"):
        if is_published(r):
            out.append({**dict(r), "review": review_label(r["status"]), "from_url": _archive(con, r["from_page"], r["url"]),
                        "to_url": _archive(con, r["to_page"], r["url"])})
    return out


# ------------------------------------------------------------------ site extras
def extras(con, site: str) -> dict:
    ensure(con)
    r = con.execute("SELECT * FROM site_extra WHERE site=?", (site,)).fetchone()
    return {"opt_out_outside_terms": (r["opt_out_outside_terms"] if r else "") or "",
            "opt_out_url": (r["opt_out_url"] if r else "") or ""}


def save_extras(con, site: str, text: str, url: str) -> dict:
    ensure(con)
    url = (url or "").strip()
    if url and not re.match(r"https?://", url):
        raise ValueError("opt_out_url must start with http:// or https://")
    con.execute("""INSERT INTO site_extra (site, opt_out_outside_terms, opt_out_url, updated_at) VALUES (?,?,?,?)
                   ON CONFLICT(site) DO UPDATE SET opt_out_outside_terms=excluded.opt_out_outside_terms,
                   opt_out_url=excluded.opt_out_url, updated_at=excluded.updated_at""",
                (site, (text or "").strip(), url, now()))
    con.commit()
    return {"site": site, "opt_out_outside_terms": (text or "").strip(), "opt_out_url": url}


AI_WORD = re.compile(r"\bAI\b|artificial intelligence|machine learning|generative|\btrain\w*", re.I)


def dated_evidence(con, s: dict) -> str:
    """'latest readable copy YYYY-MM-DD: “quote”' for a site whose current terms are incomplete / unreadable
    (not for robots.txt blocks). Never used for the current group."""
    from .extract import make_quote, text_lines
    from .groups import doc_state
    from .history_report import facts
    state = doc_state(con, s, "terms")[0]
    if state not in ("incomplete", "fail"):
        return ""
    url = s.get("terms_url")
    if not url:
        return ""
    pages = con.execute("""SELECT * FROM pages WHERE url=? AND source='wayback' AND ok=1 AND text_path IS NOT NULL
                           ORDER BY snapshot_ts""", (url,)).fetchall()
    if not pages:
        return ""
    big = max(p["text_len"] or 0 for p in pages)
    full = [p for p in pages if (p["text_len"] or 0) >= 0.6 * big]
    p = full[-1]
    text = (C.ROOT / p["text_path"]).read_text(encoding="utf-8")
    f = facts(text, "terms")
    q = (f["ai_training"] or f["no_training_promise"] or [f["licence_quote"]] or [""])[0]
    if not q:
        return ""
    ts = p["snapshot_ts"]
    out = f"latest readable copy {ts[:4]}-{ts[4:6]}-{ts[6:8]}: “{q}”"
    # the AI wording may sit after word 40 of a long sentence: name it as a marked mid-sentence excerpt
    if f["ai_training"] and not AI_WORD.search(q):
        par = next((l for _, l in text_lines(text) if q.rstrip(" …")[:80] in l), "")
        m = AI_WORD.search(par)
        if m:
            a = par.rfind(",", 0, m.start())
            frag = par[a + 1 if a >= 0 and m.start() - a < 120 else max(0, m.start() - 60):]
            frag = " ".join(re.split(r"(?<=\))[,;]", frag)[0].split()[:20])
            out += f" (AI wording later in the same sentence: “…{frag.strip()}…”)"
    return out + f" [Wayback page {p['id']}; current page incomplete, not used for the group]"
