"""Summarise Wayback history (python -m tracker wayback-report) -> data/wayback_history.md + .csv

Offline only (saved copies). Every version (chosen snapshots, oldest first, then the current copy) is run through
the SAME rules as the live pages (extract.paragraph_rows) and the group rules (groups.keyword_group):
- ai_training: a seller-content paragraph whose direction is permits_training (decides A)
- no_training_promise: a seller-content paragraph that says content is not used to train (decides D)
- licence_strength: strongest seller-content licence (high/medium confidence; broad > limited > unclear > not found)
- ai_hits: broad AI keyword scan (AI|artificial intelligence|machine learning|generative|LLM|train|model|data mining)
- ai_hits_strict: \\bAI\\b|artificial intelligence|machine learning|generative|large language model|\\bLLM\\b
A change between consecutive usable versions is reported with a short quote. Keyword proposals only: a human
checks every change (review page, Changes tab) before anything is published.
"""
from __future__ import annotations

from . import config as C
from .csvio import read_csv, write_csv
from .db import connect
from .extract import best_page, paragraph_rows
from .site_review import ai_hits, ai_hits_strict, store_strict

RANK = {"broad": 3, "limited": 2, "unclear": 1, "not found": 0}
CSV_COLS = ["site", "doc_type", "url", "version", "snapshot", "page_id", "chars", "rules_group", "ai_training",
            "no_training_promise", "licence_strength", "ai_mentions", "ai_hits_strict", "change_vs_previous"]
PREV_CSV = C.DATA / "wayback_history.prev.csv"


def short(q: str, n: int = 25) -> str:
    w = q.split()
    return q if len(w) <= n else " ".join(w[:n]) + " …"


def facts(text: str, doc: str) -> dict:
    rows = [r for r in paragraph_rows(text, doc) if r["content_scope"] == "seller_content"]
    out = {"ai_training": [], "no_training_promise": [], "licence": "not found", "licence_quote": "",
           "licence_row": None, "rows": rows, "ai": ai_hits(text), "strict": ai_hits_strict(text)}
    for r in rows:
        if r["direction"] == "permits_training" and r["quote"] not in out["ai_training"]:
            out["ai_training"].append(r["quote"])
        if r["topic"] == "no_training_promise" and r["quote"] not in out["no_training_promise"]:
            out["no_training_promise"].append(r["quote"])
        if r["topic"] == "licence":      # all confidences, as groups.site_licence
            st = r["licence_strength"] or "unclear"
            if RANK[st] > RANK[out["licence"]]:
                out["licence"], out["licence_quote"], out["licence_row"] = st, r["quote"], r
    opt = any(r["topic"] == "opt_out" for r in rows)
    lic_mh = any(r["topic"] == "licence" and r["confidence"] in ("high", "medium") for r in rows)
    out["group"] = ("A" if out["ai_training"] else "C" if opt else "D" if out["no_training_promise"]
                    else "B" if lic_mh else "E")
    return out


def diff(prev: dict, cur: dict) -> list[str]:
    ch = []
    for k in ("ai_training", "no_training_promise"):
        new = [q for q in cur[k] if q not in prev[k]]
        gone = [q for q in prev[k] if q not in cur[k]]
        if bool(prev[k]) != bool(cur[k]):
            ch.append(f"{k}: {'appeared' if cur[k] else 'disappeared'} — \"{short((cur[k] or prev[k])[0])}\"")
        elif new or gone:
            ch.append(f"{k}: wording changed — now \"{short(new[0]) if new else '…'}\""
                      + (f" (was \"{short(gone[0])}\")" if gone else ""))
    if prev["licence"] != cur["licence"]:
        q = cur["licence_quote"] or prev["licence_quote"]
        ch.append(f"licence_strength: {prev['licence']} → {cur['licence']}" + (f" — \"{short(q)}\"" if q else ""))
    return ch


def versions(con, k) -> list[tuple[str, str, object]]:
    """[(label, snapshot_ts, page)] oldest first, then the current copy."""
    snaps = sorted({r["snapshot_ts"] for r in con.execute(
        "SELECT snapshot_ts FROM wayback_targets WHERE site=? AND doc_type=? AND url=?", tuple(k))})
    extra = [r["snapshot_ts"] for r in con.execute(
        "SELECT DISTINCT snapshot_ts FROM pages WHERE url=? AND source='wayback' AND method='wayback_narrow'",
        (k["url"],))]
    out = []
    for ts in sorted(set(snaps) | set(extra)):
        p = con.execute("SELECT * FROM pages WHERE url=? AND source='wayback' AND method IN ('wayback','wayback_narrow')"
                        " AND snapshot_ts=? ORDER BY id DESC LIMIT 1", (k["url"], ts)).fetchone()
        if p:
            out.append((f"wayback {ts[:4]}-{ts[4:6]}-{ts[6:8]}", ts, p))
    cur = best_page(con, k["url"])
    if cur:
        out.append((f"current ({cur['method']}, {cur['fetched_at'][:10]})", "", cur))
    return out


def run() -> None:
    con = connect()
    print(f"ai_hits_strict stored for {store_strict(con)} saved pages")
    tgt = con.execute("SELECT name FROM sqlite_master WHERE name='wayback_targets'").fetchone()
    if not tgt:
        print("wayback-report: no history yet")
        return
    prev_rows = {(r["site"], r["doc_type"], r["snapshot"] or "current"): r
                 for r in (read_csv(PREV_CSV) if PREV_CSV.exists() else [])}
    L = ["# Wayback history (terms + seller pages)", "",
         "Snapshots nearest before 2023-01-01, 2024-01-01, 2025-01-01, 2026-01-01, 2026-10-01 (quarterly for A/D sites),"
         " extra snapshots used to narrow long change windows, then the current copy. Every version is read with the"
         " same rules as the live pages. Keyword proposals: check every change against the saved copies.", ""]
    csv_rows, n_changed, n_sites, vs_prev, strict_up = [], 0, set(), [], []
    keys = con.execute("SELECT DISTINCT site, doc_type, url FROM wayback_targets ORDER BY site, doc_type").fetchall()
    for k in keys:
        n_sites.add(k["site"])
        L.append(f"## {k['site']} [{k['doc_type']}] — {k['url']}")
        prev, prev_label, site_changes = None, "", []
        for label, ts, p in versions(con, k):
            base = {"site": k["site"], "doc_type": k["doc_type"], "url": k["url"], "version": label, "snapshot": ts,
                    "page_id": p["id"], "chars": p["text_len"] or 0}
            if not p["ok"] or not p["text_path"]:
                L.append(f"- {label}: not usable ({p['error'] or 'no text'})")
                csv_rows.append({**base, "change_vs_previous": "not usable"})
                continue
            f = facts((C.ROOT / p["text_path"]).read_text(encoding="utf-8"), k["doc_type"])
            ch = diff(prev, f) if prev else []
            site_changes += ch
            if prev and prev["strict"] == 0 and f["strict"] > 0:
                strict_up.append(f"{k['site']} [{k['doc_type']}]: 0 → {f['strict']} between {prev_label} and {label}")
            row = {**base, "rules_group": f["group"], "ai_training": "yes" if f["ai_training"] else "no",
                   "no_training_promise": "yes" if f["no_training_promise"] else "no",
                   "licence_strength": f["licence"], "ai_mentions": f["ai"], "ai_hits_strict": f["strict"],
                   "change_vs_previous": " | ".join(ch)}
            csv_rows.append(row)
            old = prev_rows.get((k["site"], k["doc_type"], ts or "current"))
            if old and old.get("change_vs_previous") != "not usable":
                d = [f"{c} {old[c] or '-'} → {row[c]}" for c in ("ai_training", "no_training_promise", "licence_strength")
                     if (old.get(c) or "") != row[c]]
                if d:
                    vs_prev.append(f"{k['site']} [{k['doc_type']}] {label}: " + "; ".join(d))
            L.append(f"- {label}: {p['text_len']:,} chars · rules group {f['group']} · ai_training "
                     f"{'yes' if f['ai_training'] else 'no'} · no_training_promise "
                     f"{'yes' if f['no_training_promise'] else 'no'} · licence {f['licence']} · AI hits {f['ai']}"
                     f" (strict {f['strict']})" + "".join(f"\n  - CHANGE {c}" for c in ch))
            prev, prev_label = f, label
        if site_changes:
            n_changed += 1
        L.append(f"- **Result:** {'changed: ' + str(len(site_changes)) + ' change(s)' if site_changes else 'no change in AI / no_training_promise / licence_strength across the versions read'}")
        L.append("")
    head = [f"**{n_changed} of {len(keys)} pages ({len(n_sites)} sites) changed AI training, no_training_promise or "
            f"licence_strength between versions.**", ""]
    head += ["### Strict AI hits going from 0 to more than 0", ""] + [f"- {x}" for x in strict_up or ["none"]] + [""]
    if prev_rows:
        head += ["### Versions whose result differs from the previous report (old extractor → current rules)", ""]
        head += [f"- {x}" for x in vs_prev or ["none"]] + [""]
    L[4:4] = head
    (C.DATA / "wayback_history.md").write_text("\n".join(L), encoding="utf-8")
    write_csv(C.DATA / "wayback_history.csv", CSV_COLS, csv_rows)
    (C.DATA / "wayback_vs_previous.txt").write_text("\n".join(vs_prev), encoding="utf-8")
    (C.DATA / "wayback_strict_up.txt").write_text("\n".join(strict_up), encoding="utf-8")
    print(f"wayback-report: {len(keys)} pages, {n_changed} with changes; {len(vs_prev)} versions differ from the "
          f"previous report; {len(strict_up)} strict 0→>0 -> data/wayback_history.md")
