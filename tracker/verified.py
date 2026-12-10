"""Verified diffs (python -m tracker verify-diffs [--no-narrow]).

For the sites in SITES: every change between consecutive versions of a terms/seller page (same rules as
history_report.facts) becomes one paragraph-level diff file data/diffs/<site>_<page>_<from>_<to>.md with the section
heading, before/after quotes (< 40 words, sentence starts), snapshot dates and links to the saved copies.
A change window longer than 6 months is narrowed first by binary search over Wayback captures inside it
(at most NARROW_BUDGET extra snapshot fetches in total, 1 request/second, stored as method=wayback_narrow).
Each diff carries a PROPOSED verdict (real / artefact / unclear); the human decides in the Changes tab.
Detected changes are saved in table `changes_detected` (status pending until the reviewer confirms/rejects).
"""
from __future__ import annotations

import asyncio
import difflib
import re
from datetime import datetime

from . import config as C
from .db import connect, now
from .extract import best_page, make_quote, sentence_starts, text_lines
from .history_report import facts, versions

SITES = ["Printify", "Creative Fabrica", "ACGGoods", "Fybe", "ArtStation", "DeviantArt", "Vinted", "Wix"]
NARROW_BUDGET = 20
NOTES: dict = {}
LONG_DAYS = 183
DIFFS = C.DATA / "diffs"


def sig(f: dict) -> tuple:
    return (tuple(sorted(f["ai_training"])), tuple(sorted(f["no_training_promise"])), f["licence"])


def day(ts: str) -> str:
    return f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"


def ts_of(label: str, p) -> str:
    return p["snapshot_ts"] if p["source"] == "wayback" and p["snapshot_ts"] else p["fetched_at"][:10].replace("-", "") + "000000"


def ensure(con) -> None:
    con.execute("""CREATE TABLE IF NOT EXISTS changes_detected (id INTEGER PRIMARY KEY, ckey TEXT UNIQUE, site TEXT,
                   doc_type TEXT, url TEXT, fact TEXT, kind TEXT, from_date TEXT, to_date TEXT, from_page INTEGER,
                   to_page INTEGER, heading_before TEXT, heading_after TEXT, quote_before TEXT, quote_after TEXT,
                   proposed_verdict TEXT, verdict_reason TEXT, diff_file TEXT, narrowed TEXT,
                   status TEXT DEFAULT 'pending', reviewer_note TEXT, reviewed_at TEXT)""")
    con.commit()


# ---------------------------------------------------------------- narrowing (network: archive.org only)
async def narrow_window(ar, con, site, doc, url, lo, hi, budget: list[int]) -> tuple[str, str, int]:
    """lo/hi = (ts, sig) of the last-before and first-after versions. Returns (lo_ts, hi_ts, fetched)."""
    from .history import CDX, log, store
    lo_ts, lo_sig = lo
    hi_ts, hi_sig = hi
    r = await ar.get(CDX, url=url, output="json", filter=["statuscode:200", "mimetype:text/html"],
                     fl="timestamp,length", collapse="digest", **{"from": lo_ts[:14], "to": hi_ts[:14]})
    if r is None or r.status_code != 200:
        log(f"narrow {site} [{doc}] CDX failed")
        return lo_ts, hi_ts, 0
    data = r.json() if r.text.strip() else []
    rows = [(ts, int(n)) for ts, n in data[1:] if n.isdigit() and lo_ts < ts < hi_ts]
    if rows:
        big = max(n for _, n in rows)
        cand = [ts for ts, n in sorted(rows) if n >= 0.6 * big]
    else:
        cand = []
    log(f"narrow {site} [{doc}] {day(lo_ts)} → {day(hi_ts)}: {len(cand)} candidate captures")
    fetched = 0
    while cand and budget[0] > 0:
        t_lo = datetime.strptime(lo_ts[:14], "%Y%m%d%H%M%S").timestamp()
        t_hi = datetime.strptime(hi_ts[:14], "%Y%m%d%H%M%S").timestamp()
        target = (t_lo + t_hi) / 2
        mid = min(cand, key=lambda c: abs(datetime.strptime(c[:14], "%Y%m%d%H%M%S").timestamp() - target))
        p = con.execute("SELECT * FROM pages WHERE url=? AND source='wayback' AND snapshot_ts=? ORDER BY id DESC LIMIT 1",
                        (url, mid)).fetchone()
        if not p:
            rr = await ar.get(f"https://web.archive.org/web/{mid}id_/{url}")
            budget[0] -= 1
            fetched += 1
            if rr is None or rr.status_code != 200:
                cand.remove(mid)
                continue
            pid = store(con, site, doc, url, mid, rr.text, method="wayback_narrow")
            p = con.execute("SELECT * FROM pages WHERE id=?", (pid,)).fetchone()
            log(f"  narrow {mid} stored page {pid}")
        if not p["ok"]:
            cand.remove(mid)
            continue
        s = sig(facts((C.ROOT / p["text_path"]).read_text(encoding="utf-8"), doc))
        i = cand.index(mid)
        if s == hi_sig:
            hi_ts, cand = mid, cand[:i]
        elif s == lo_sig:
            lo_ts, cand = mid, cand[i + 1:]
        else:                       # a third state: stop, keep the window as it is now
            log(f"  narrow {mid}: neither before nor after state; stop")
            break
    return lo_ts, hi_ts, fetched


async def narrow_all(con, events: list[dict]) -> None:
    from .history import Archive, log
    def full(e):   # an incomplete copy on either side is an artefact: not worth narrowing
        a, b = e["from_page"]["text_len"] or 0, e["to_page"]["text_len"] or 0
        return min(a, b) >= 0.3 * max(a, b)
    long_ev = [e for e in events if e["days"] > LONG_DAYS and e["from_page"]["source"] == "wayback" and full(e)]
    long_ev.sort(key=lambda e: -e["days"])
    if not long_ev:
        return
    used = con.execute("SELECT COUNT(*) FROM pages WHERE method='wayback_narrow'").fetchone()[0]
    budget = [NARROW_BUDGET - used]
    if budget[0] <= 0:
        return
    ar = Archive()
    log(f"=== narrowing {len(long_ev)} change windows > 6 months; budget {NARROW_BUDGET} snapshots, 1 req/s ===")
    try:
        for n, e in enumerate(long_ev):
            share = [max(1, budget[0] // (len(long_ev) - n))]   # spread the budget over the remaining windows
            used_before = share[0]
            lo, hi, _ = await narrow_window(ar, con, e["site"], e["doc"], e["url"], (e["from_ts"], e["from_sig"]),
                                            (e["to_ts"], e["to_sig"]), share)
            budget[0] -= used_before - share[0]
            NOTES[(e["site"], e["doc"], e["to_sig"])] = (f"window {day(e['from_ts'])} → {day(e['to_ts'])} narrowed to "
                                                          f"{day(lo)} → {day(hi)} with extra Wayback snapshots")
    finally:
        await ar.close()
    log(f"=== narrowing done: {NARROW_BUDGET - budget[0]} extra snapshots in total ===")


# ---------------------------------------------------------------- events + paragraph diffs (offline)
def events_for(con, site: str) -> list[dict]:
    ev = []
    keys = con.execute("SELECT DISTINCT site, doc_type, url FROM wayback_targets WHERE site=?", (site,)).fetchall()
    for k in keys:
        prev = None
        for label, ts, p in versions(con, k):
            if not p["ok"] or not p["text_path"]:
                continue
            f = facts((C.ROOT / p["text_path"]).read_text(encoding="utf-8"), k["doc_type"])
            if prev and sig(prev[2]) != sig(f):
                a, b = ts_of(prev[0], prev[1]), ts_of(label, p)
                days = (datetime.strptime(b[:8], "%Y%m%d") - datetime.strptime(a[:8], "%Y%m%d")).days
                n_extra = con.execute("SELECT COUNT(*) FROM pages WHERE url=? AND method='wayback_narrow'",
                                      (k["url"],)).fetchone()[0]
                note = (f"narrowed with {n_extra} extra Wayback snapshot(s) of this page"
                        if "wayback_narrow" in (prev[1]["method"], p["method"]) else "")
                ev.append({"site": site, "doc": k["doc_type"], "url": k["url"], "from_page": prev[1], "to_page": p,
                           "from_ts": a, "to_ts": b, "from_sig": sig(prev[2]), "to_sig": sig(f), "days": days,
                           "before": prev[2], "after": f, "narrowed": note})
            prev = (label, p, f)
    return ev


def para_of(text: str, quote: str) -> tuple[str, str]:
    """(heading, paragraph) containing a quote (quote may end in ' …')."""
    q = quote.rstrip(" …")[:120]
    for h, line in text_lines(text):
        if q and q in line:
            return h, line
    return "", ""


def best_match(text: str, para: str) -> tuple[str, str, float]:
    best = ("", "", 0.0)
    for h, line in text_lines(text):
        sm = difflib.SequenceMatcher(None, para, line, autojunk=False)
        if sm.real_quick_ratio() <= best[2] or sm.quick_ratio() <= best[2]:
            continue
        r = sm.ratio()
        if r > best[2]:
            best = (h, line, r)
    return best


def sentences(par: str) -> list[str]:
    st = sentence_starts(par) + [len(par)]
    return [par[st[i]:st[i + 1]].strip() for i in range(len(st) - 1) if par[st[i]:st[i + 1]].strip()]


def q40(s: str) -> str:
    return make_quote(s, 0) if s else ""


def changed_sentences(before: str, after: str) -> tuple[list[str], list[str]]:
    b, a = sentences(before), sentences(after)
    return [s for s in b if s not in a], [s for s in a if s not in b]


AI_RX = re.compile(r"\bAI\b|artificial intelligence|machine learning|generative|\btrain", re.I)
LIC_RX = re.compile(r"licen[cs]e|\bgrant", re.I)


def ranked(sents: list[str], fact: str) -> list[str]:
    """sentences that carry the fact first (AI wording for AI facts, licence wording for licence facts)."""
    rx = LIC_RX if fact == "licence_strength" else AI_RX
    return sorted(sents, key=lambda s: 0 if rx.search(s) else 1)


def word_diff(before: str, after: str, n: int = 12) -> str:
    """Changed words between two versions of one sentence: 'removed "…" · added "…"' (short fragments)."""
    a, b = before.split(), after.split()
    parts = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        old, new = " ".join(a[i1:i2][:n]), " ".join(b[j1:j2][:n])
        parts.append((f'removed "{old}"' if old else "") + (" · " if old and new else "") + (f'added "{new}"' if new else ""))
    return "; ".join(parts[:4])


def facts_changed(e: dict) -> list[tuple[str, str, str, str]]:
    """[(fact, kind, quote_before, quote_after)] using the quotes the rules picked."""
    out, bf, af = [], e["before"], e["after"]
    for k in ("ai_training", "no_training_promise"):
        new = [q for q in af[k] if q not in bf[k]]
        gone = [q for q in bf[k] if q not in af[k]]
        if new or gone:
            kind = "appeared" if not bf[k] else "disappeared" if not af[k] else "wording changed"
            out.append((k, kind, gone[0] if gone else "", new[0] if new else ""))
    if bf["licence"] != af["licence"]:
        out.append(("licence_strength", f"{bf['licence']} → {af['licence']}", bf["licence_quote"], af["licence_quote"]))
    return out


def verdict(e: dict, fb: str, fa: str, ratio: float, hb: str = "", ha: str = "") -> tuple[str, str]:
    lb, la = e["from_page"]["text_len"] or 0, e["to_page"]["text_len"] or 0
    short = min(lb, la) < 0.5 * max(lb, la)
    if fb and fa and (ratio >= 0.6 or (ratio >= 0.5 and hb and hb == ha)):
        return "real", (f"the same paragraph is in both copies (similarity {ratio:.0%}"
                        + (", same section" if hb and hb == ha else "") + "); its wording differs")
    if short:
        return "artefact", (f"one copy is much shorter ({min(lb, la):,} vs {max(lb, la):,} chars) and the paragraph "
                            "has no counterpart in it: an incomplete copy, not a change in the terms")
    if "render" in (e["to_page"]["method"], e["from_page"]["method"]):
        return "unclear", "one copy is a JS-rendered page; check it against the saved text"
    if (fb and not fa) or (fa and not fb):
        return "real", "the paragraph is in one copy only, and both copies are full-length"
    return "unclear", f"the paragraphs could not be matched with confidence (similarity {ratio:.0%})"


def link(p) -> str:
    return f"page {p['id']} ({p['method']}, {p['text_len']:,} chars, `{p['text_path']}`)"


def write_event(con, e: dict) -> list[dict]:
    tb = (C.ROOT / e["from_page"]["text_path"]).read_text(encoding="utf-8")
    ta = (C.ROOT / e["to_page"]["text_path"]).read_text(encoding="utf-8")
    fname = f"{re.sub(r'[^A-Za-z0-9]+', '', e['site'])}_{e['doc']}_{e['from_ts'][:8]}_{e['to_ts'][:8]}.md"
    L = [f"# {e['site']} [{e['doc']}]: change between {day(e['from_ts'])} and {day(e['to_ts'])}", "",
         f"- URL: {e['url']}",
         f"- Before: {day(e['from_ts'])}: {link(e['from_page'])}"
         + (f" · archive: https://web.archive.org/web/{e['from_ts']}/{e['url']}" if e['from_page']['source'] == 'wayback' else ""),
         f"- After: {day(e['to_ts'])}: {link(e['to_page'])}"
         + (f" · archive: https://web.archive.org/web/{e['to_ts']}/{e['url']}" if e['to_page']['source'] == 'wayback' else ""),
         f"- Window: {e['days']} days" + (f" ({e['narrowed']})" if e["narrowed"] else ""), ""]
    rows = []
    for fact, kind, qb, qa in facts_changed(e):
        if qa:
            ha, pa = para_of(ta, qa)
            hb, pb, ratio = best_match(tb, pa) if pa else ("", "", 0.0)
        else:
            hb, pb = para_of(tb, qb)
            ha, pa, ratio = best_match(ta, pb) if pb else ("", "", 0.0)
        other = False
        if ratio < 0.5:          # no real counterpart: the paragraph is new / gone
            if qa:
                hb, pb = para_of(tb, qb) if qb else ("", "")
            else:
                ha, pa = para_of(ta, qa) if qa else ("", "")
            other = bool(pb and pa)   # the fact sits in a different paragraph in each copy
        gone, new = changed_sentences(pb, pa)
        gone, new = ranked(gone, fact), ranked(new, fact)
        wd = []
        if not other:
            for s in new[:2]:
                m = max(gone, key=lambda g: difflib.SequenceMatcher(None, g, s).ratio(), default="")
                if m and difflib.SequenceMatcher(None, m, s).ratio() >= 0.6:
                    wd.append(word_diff(m, s))
        v, why = verdict(e, pb, pa, ratio, hb, ha)
        L += [f"## {fact}: {kind}", "",
              f"- Section before: {hb or '(not found)'}", f"- Section after: {ha or '(not found)'}",
              f"- Paragraph match: {ratio:.0%}", ""]
        L += ["**Before** (" + day(e["from_ts"]) + "):", ""]
        L += [f"> \"{q40(s)}\"" for s in (gone or (sentences(pb) if pb and (other or not pa) else []))[:4]] \
            or ["> (no matching paragraph)"]
        L += ["", "**After** (" + day(e["to_ts"]) + "):", ""]
        L += [f"> \"{q40(s)}\"" for s in (new or (sentences(pa) if pa and (other or not pb) else []))[:4]] \
            or ["> (no matching paragraph)"]
        if wd:
            L += ["", "Changed words: " + " | ".join(wd)]
        if other:
            L += ["", "Note: the fact is carried by a different paragraph in each copy (no direct counterpart)."]
        L += ["", f"**Proposed verdict: {v}**: {why}. A human confirms or rejects this in the Changes tab.", ""]
        qbf = q40((gone or [pb])[0]) if (gone or pb) else ""
        qaf = q40((new or [pa])[0]) if (new or pa) else ""
        rows.append({"fact": fact, "kind": kind, "hb": hb, "ha": ha, "qb": qbf, "qa": qaf, "v": v, "why": why})
    DIFFS.mkdir(parents=True, exist_ok=True)
    (DIFFS / fname).write_text("\n".join(L), encoding="utf-8")
    for r in rows:
        key = f"{e['site']}|{e['doc']}|{r['fact']}|{e['from_ts'][:8]}|{e['to_ts'][:8]}"
        con.execute("""INSERT INTO changes_detected (ckey, site, doc_type, url, fact, kind, from_date, to_date, from_page,
                       to_page, heading_before, heading_after, quote_before, quote_after, proposed_verdict,
                       verdict_reason, diff_file, narrowed) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(ckey) DO UPDATE SET quote_before=excluded.quote_before,
                       quote_after=excluded.quote_after, heading_before=excluded.heading_before,
                       heading_after=excluded.heading_after, proposed_verdict=excluded.proposed_verdict,
                       verdict_reason=excluded.verdict_reason, diff_file=excluded.diff_file,
                       narrowed=excluded.narrowed""",
                    (key, e["site"], e["doc"], e["url"], r["fact"], r["kind"], day(e["from_ts"]), day(e["to_ts"]),
                     e["from_page"]["id"], e["to_page"]["id"], r["hb"], r["ha"], r["qb"], r["qa"], r["v"], r["why"],
                     f"data/diffs/{fname}", e["narrowed"]))
        r["file"] = f"data/diffs/{fname}"
    con.commit()
    return rows


def vinted_file(con) -> dict:
    """Vinted: no readable earlier copy (Wayback copies are JS shells); write the current AI licence paragraph."""
    p = best_page(con, "https://www.vinted.com/terms_and_conditions")
    text = (C.ROOT / p["text_path"]).read_text(encoding="utf-8")
    h, par = next(((h, l) for h, l in text_lines(text) if "you all grant us" in l), ("", ""))
    olds = con.execute("SELECT snapshot_ts, text_len FROM pages WHERE site='Vinted' AND doc_type='terms' "
                       "AND source='wayback' ORDER BY snapshot_ts").fetchall()
    d = p["fetched_at"][:10].replace("-", "")
    fname = f"Vinted_terms_none_{d}.md"
    ai = [s for s in sentences(par) if re.search(r"artificial intelligence|\bAI\b|machine learning", s)]
    L = [f"# Vinted [terms]: current licence paragraph that mentions AI", "",
         f"- URL: https://www.vinted.com/terms_and_conditions",
         f"- Copy: {link(p)} (saved by the user, {p['fetched_at'][:10]})",
         "- Earlier copies: none readable. Wayback copies are JS shells: "
         + ", ".join(f"{day(o['snapshot_ts'])} ({o['text_len']} chars)" for o in olds) + ". No before/after diff possible.",
         f"- Section: {h or '(no heading)'}", "", "## Full paragraph (for verification; not for publication)", "",
         f"> {par}", "", "## Quotes (< 40 words)", ""]
    L += [f"> \"{q40(s)}\"" for s in sentences(par)[:1] + ai]
    L += ["", "**Proposed verdict: unclear (no earlier copy)**: the clause exists now; when it was added cannot be "
          "shown from saved copies.", ""]
    (DIFFS / fname).write_text("\n".join(L), encoding="utf-8")
    return {"file": f"data/diffs/{fname}", "heading": h, "quotes": [q40(s) for s in ai]}


def run(narrow: bool = True) -> None:
    con = connect()
    ensure(con)
    events = [e for s in SITES if s != "Vinted" for e in events_for(con, s)]
    if narrow:
        asyncio.run(narrow_all(con, events))
        events = [e for s in SITES if s != "Vinted" for e in events_for(con, s)]   # re-read with the new copies
    out = []
    for e in events:
        for r in write_event(con, e):
            out.append((e, r))
    vin = vinted_file(con)
    print(f"verify-diffs: {len(out)} fact changes in {len({r['file'] for _, r in out})} diff files + {vin['file']}")
    for e, r in out:
        print(f"  {e['site']:<17} {e['doc']:<6} {r['fact']:<20} {r['kind']:<24} {day(e['from_ts'])} → "
              f"{day(e['to_ts'])}  {r['v']}")
