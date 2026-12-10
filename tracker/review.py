"""Local review page: python -m tracker review [--port 8765] [--no-browser]

Serves http://127.0.0.1:<port>/ (this machine only). One row per clause candidate (opt_out rows that do
not mention AI/ML/training/models or a content licence stay hidden, as in the reports).

- Confirm: accept the labels shown (if you changed a label first, it is saved as a fix).
- Fix: save the edited content_scope / actor / direction and confirm the row (fixed = yes).
- Reject: not a real clause / wrong topic; never published.
Only reviewer_status = confirmed rows feed the final table.

Saving: every click is written to the database at once and appended to review/decisions_log.csv;
review/clauses_review.csv (all rows, UTF-8 with BOM for Excel) is rewritten at most every 30 s and on exit,
with a backup in data/backups/ before each rewrite.

Excel: edit review/clauses_review.csv only while this server is stopped. Editable columns: status
(pending/confirmed/rejected), content_scope, actor, direction, reviewer_note. On the next start the edits
are validated and imported (changed labels on a confirmed row = fixed).
"""
from __future__ import annotations

import json
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import config as C
from .csvio import append_row, edited_since_export, mark_exported, read_csv, write_csv
from .db import connect, now
from . import changes_review as CR
from . import site_review as SR

REVIEW_DIR = C.ROOT / "review"
REVIEW_CSV = REVIEW_DIR / "clauses_review.csv"
LOG_CSV = REVIEW_DIR / "decisions_log.csv"

SCOPES = ["seller_content", "personal_data", "support_or_other", "unclear"]
ACTORS = ["platform", "partners_vendors", "outside_ai_firms", "third_party_tool", "sellers_users", "unclear"]
DIRECTIONS = ["permits_training", "prohibits_training", "ai_feature_only", "rule_on_sellers", "unclear"]
STATUSES = ["pending", "ai_checked", "confirmed", "rejected"]   # ai_checked: set by Claude only
TOPIC_ORDER = ["ai_training", "no_training_promise", "licence", "opt_out", "seller_ai_rules", "ai_use_by_platform",
               "anti_scraping"]

CSV_COLS = ["ckey", "status", "fixed", "site", "doc_type", "topic", "confidence", "content_scope", "actor",
            "direction", "improve_wording", "quote", "url", "source_link", "fetched_at", "method",
            "reviewer_note", "reviewed_at", "proposed_content_scope", "proposed_actor", "proposed_direction"]
LOG_COLS = ["at", "ckey", "site", "action", "status", "content_scope", "actor", "direction", "reviewer_note"]
EDITABLE = ("status", "content_scope", "actor", "direction", "reviewer_note")

_lock = threading.Lock()
_dirty = threading.Event()


def ensure_cols(con) -> None:
    cols = {r[1] for r in con.execute("PRAGMA table_info(clauses)")}
    for col in ("reviewed_at", "fixed", "proposed_content_scope", "proposed_actor", "proposed_direction"):
        if col not in cols:
            con.execute(f"ALTER TABLE clauses ADD COLUMN {col} TEXT")
    # remember the machine proposal once, so a fix can always be compared with it
    con.execute("""UPDATE clauses SET proposed_content_scope=content_scope, proposed_actor=actor,
                   proposed_direction=direction WHERE proposed_direction IS NULL""")
    con.commit()


def text_fragment_link(url: str, quote: str) -> str:
    """Link that highlights the quote's first words in Chrome/Edge (#:~:text=)."""
    words = quote.replace("…", "").split()[:8]
    if not words:
        return url
    return url.split("#")[0] + "#:~:text=" + urllib.parse.quote(" ".join(words), safe="")


def rows(con) -> list[dict]:
    q = """SELECT c.*, p.url, p.fetched_at, p.method FROM clauses c JOIN pages p ON p.id = c.page_id
           WHERE c.review_visible = 1 AND c.doc_type NOT LIKE '%_prev'"""
    out = []
    for r in con.execute(q):
        d = dict(r)
        out.append({
            "ckey": d["ckey"], "status": d["reviewer_status"], "fixed": d.get("fixed") or "",
            "site": d["site"], "doc_type": d["doc_type"], "topic": d["topic"], "confidence": d["confidence"],
            "content_scope": d["content_scope"], "actor": d["actor"], "direction": d["direction"],
            "improve_wording": d.get("improve_wording") or "", "quote": d["quote"], "url": d["url"],
            "source_link": text_fragment_link(d["url"], d["quote"]), "fetched_at": d["fetched_at"],
            "method": d["method"], "reviewer_note": d.get("notes") or "", "reviewed_at": d.get("reviewed_at") or "",
            "proposed_content_scope": d.get("proposed_content_scope") or "",
            "proposed_actor": d.get("proposed_actor") or "", "proposed_direction": d.get("proposed_direction") or "",
        })
    out.sort(key=lambda x: (
        not (x["content_scope"] == "seller_content" and x["doc_type"] in ("terms", "seller")),
        x["doc_type"] not in ("terms", "seller"),
        TOPIC_ORDER.index(x["topic"]) if x["topic"] in TOPIC_ORDER else 99,
        {"high": 0, "medium": 1, "low": 2}.get(x["confidence"], 3), x["site"].lower()))
    return out


def export_csv(con) -> int:
    REVIEW_DIR.mkdir(exist_ok=True)
    data = rows(con)
    write_csv(REVIEW_CSV, CSV_COLS, data, encoding="utf-8-sig")
    mark_exported(REVIEW_CSV)
    return len(data)


def apply(con, ckey: str, action: str, fields: dict) -> dict:
    """action: confirm | fix | reject | reset. Returns the updated row."""
    r = con.execute("SELECT * FROM clauses WHERE ckey=?", (ckey,)).fetchone()
    if not r:
        raise KeyError(ckey)
    labels = {k: fields.get(k, r[k]) for k in ("content_scope", "actor", "direction")}
    for k, allowed in (("content_scope", SCOPES), ("actor", ACTORS), ("direction", DIRECTIONS)):
        if labels[k] not in allowed:
            raise ValueError(f"{k} must be one of {allowed}")
    changed = any(labels[k] != r[f"proposed_{k}"] for k in labels)
    note = fields.get("reviewer_note", r["notes"] or "")
    if action == "reset":
        status, fixed = "pending", ""
        labels = {k: r[f"proposed_{k}"] for k in labels}
    elif action == "reject":
        status, fixed = "rejected", ""
    elif action in ("confirm", "fix"):
        status, fixed = "confirmed", "yes" if changed else ""
    else:
        raise ValueError(f"unknown action {action}")
    con.execute("""UPDATE clauses SET reviewer_status=?, fixed=?, content_scope=?, actor=?, direction=?, notes=?,
                   reviewed_at=? WHERE ckey=?""",
                (status, fixed, labels["content_scope"], labels["actor"], labels["direction"], note,
                 now() if status != "pending" else None, ckey))
    con.commit()
    REVIEW_DIR.mkdir(exist_ok=True)
    append_row(LOG_CSV, LOG_COLS, [now(), ckey, r["site"], action, status, labels["content_scope"],
                                   labels["actor"], labels["direction"], note])
    _dirty.set()
    return {"ckey": ckey, "status": status, "fixed": fixed, **labels, "reviewer_note": note}


def import_csv(con) -> tuple[int, list[str]]:
    """Apply edits made in Excel (server stopped) to the database. Returns (changes, problems)."""
    if not edited_since_export(REVIEW_CSV):      # unchanged since our export: nothing to import
        return 0, []
    try:
        data = read_csv(REVIEW_CSV, encoding="utf-8-sig")
    except UnicodeDecodeError:          # Excel "CSV (Comma delimited)" saves in the Windows code page
        data = read_csv(REVIEW_CSV, encoding="cp1252")
    problems, n = [], 0
    for i, row in enumerate(data, start=2):
        key = (row.get("ckey") or "").strip()
        r = con.execute("SELECT * FROM clauses WHERE ckey=?", (key,)).fetchone()
        if not r:
            problems.append(f"line {i}: ckey {key or '(empty)'} not found (clause no longer extracted)")
            continue
        status = (row.get("status") or "").strip().lower()
        labels = {k: (row.get(k) or "").strip() for k in ("content_scope", "actor", "direction")}
        note = row.get("reviewer_note") or ""
        if status not in STATUSES:
            problems.append(f"line {i}: status '{status}' not one of {STATUSES}")
            continue
        if status == "ai_checked":
            if r["reviewer_status"] != "ai_checked":
                problems.append(f"line {i}: ai_checked is set by Claude only; use pending/confirmed/rejected")
            continue
        bad = [k for k, allowed in (("content_scope", SCOPES), ("actor", ACTORS), ("direction", DIRECTIONS))
               if labels[k] not in allowed]
        if bad:
            problems.append(f"line {i}: invalid {', '.join(bad)}")
            continue
        same = (status == r["reviewer_status"] and note == (r["notes"] or "")
                and all(labels[k] == r[k] for k in labels))
        if same:
            continue
        action = {"pending": "reset", "rejected": "reject", "confirmed": "confirm"}[status]
        apply(con, key, action, {**labels, "reviewer_note": note})
        n += 1
    return n, problems


def flusher(stop: threading.Event) -> None:
    con = connect()
    while not stop.wait(30):
        if _dirty.is_set():
            with _lock:
                _dirty.clear()
                export_csv(con)
                SR.export_sites(con)
                CR.export_changes(con)


def progress(con) -> dict:
    r = con.execute("""SELECT COUNT(*) n, SUM(reviewer_status IN ('confirmed','rejected')) done,
                       SUM(reviewer_status='confirmed') conf, SUM(reviewer_status='rejected') rej
                       FROM clauses WHERE review_visible=1 AND doc_type NOT LIKE '%_prev'""").fetchone()
    return {"n": r["n"], "done": r["done"] or 0, "confirmed": r["conf"] or 0, "rejected": r["rej"] or 0}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):   # quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if self.path == "/api/sites":
            con = connect()
            data = SR.site_rows(con)
            return self._send(200, json.dumps({"sites": data, "groups": SR.GROUPS,
                                               "group_names": SR.GROUP_NAMES}).encode("utf-8"), "application/json")
        if self.path == "/api/changes":
            con = connect()
            return self._send(200, json.dumps({"changes": CR.change_rows(con)}).encode("utf-8"), "application/json")
        if self.path.startswith("/saved/"):
            # saved text of a fetched page (only ids that exist in the pages table)
            pid = self.path.split("/")[-1]
            con = connect()
            r = con.execute("SELECT text_path FROM pages WHERE id=?", (pid,)).fetchone() if pid.isdigit() else None
            if not r or not r["text_path"]:
                return self._send(404, b"not found", "text/plain")
            return self._send(200, (C.ROOT / r["text_path"]).read_bytes(), "text/plain; charset=utf-8")
        if self.path == "/api/rows":
            con = connect()
            payload = {"rows": rows(con), "progress": progress(con),
                       "options": {"content_scope": SCOPES, "actor": ACTORS, "direction": DIRECTIONS}}
            return self._send(200, json.dumps(payload).encode("utf-8"), "application/json")
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path not in ("/api/save", "/api/site_save", "/api/change_save", "/api/site_extra_save"):
            return self._send(404, b"not found", "text/plain")
        if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{self.server.server_port}",
                                              f"http://localhost:{self.server.server_port}"):
            return self._send(403, b"forbidden", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            with _lock:
                con = connect()
                if self.path == "/api/change_save":
                    if body["action"] not in ("confirm", "reject", "reset"):
                        raise ValueError("the page can confirm, reject or undo")
                    out = CR.apply_change(con, int(body["id"]), body["action"], body.get("note", ""),
                                          body.get("literal"))
                    _dirty.set()
                elif self.path == "/api/site_extra_save":
                    out = CR.save_extras(con, body["site"], body.get("text", ""), body.get("url", ""))
                    _dirty.set()
                elif self.path == "/api/site_save":
                    if body["action"] not in ("confirm", "change", "fix_quote", "unreadable", "reset"):
                        raise ValueError("the page can confirm, change, fix the quote, mark unreadable or undo")
                    out = SR.apply_site(con, body["site"], body["action"], body.get("group", ""),
                                        body.get("note", ""), body.get("ckey", ""))
                    _dirty.set()
                else:
                    out = apply(con, body["ckey"], body["action"], body.get("fields", {}))
                    out["progress"] = progress(con)
            self._send(200, json.dumps(out).encode("utf-8"), "application/json")
        except (KeyError, ValueError, json.JSONDecodeError) as e:
            self._send(400, json.dumps({"error": str(e)}).encode("utf-8"), "application/json")


def run(port: int = 8765, open_browser: bool = True) -> None:
    con = connect()
    ensure_cols(con)
    n, problems = import_csv(con)
    if n or problems:
        print(f"review: imported {n} edit(s) from {REVIEW_CSV.relative_to(C.ROOT)}")
        for p in problems[:20]:
            print("  skipped:", p)
    total = export_csv(con)
    sn, sprob = SR.import_sites(con)
    if sn or sprob:
        print(f"review: imported {sn} site edit(s) from {SR.SITES_CSV_OUT.relative_to(C.ROOT)}")
        for x in sprob[:20]:
            print("  skipped:", x)
    print(f"review: {SR.export_sites(con)} sites in the Sites tab; CSV {SR.SITES_CSV_OUT.relative_to(C.ROOT)}")
    cn, cprob = CR.import_changes(con)
    if cn or cprob:
        print(f"review: imported {cn} change edit(s) from {CR.CHANGES_CSV.relative_to(C.ROOT)}")
        for x in cprob[:20]:
            print("  skipped:", x)
    print(f"review: {CR.export_changes(con)} detected changes in the Changes tab; CSV "
          f"{CR.CHANGES_CSV.relative_to(C.ROOT)}")
    p = progress(con)
    print(f"review: {total} rows ({p['done']} reviewed); CSV {REVIEW_CSV.relative_to(C.ROOT)}")
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    stop = threading.Event()
    t = threading.Thread(target=flusher, args=(stop,), daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}/"
    print(f"review: open {url}  (Ctrl+C to stop; the CSV is written again on exit)")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        srv.server_close()
        with _lock:
            export_csv(connect())
            SR.export_sites(connect())
            CR.export_changes(connect())
        print("review: saved", REVIEW_CSV.relative_to(C.ROOT), "and", SR.SITES_CSV_OUT.relative_to(C.ROOT))


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Clause review</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#f7f7f5;--card:#fff;--ink:#1d1d1b;--muted:#6b6b66;--line:#e3e2dd;--ok:#1f7a4d;--okbg:#e6f4ec;
--bad:#a33b2b;--badbg:#f8e9e6;--fix:#8a5a00;--fixbg:#fcf1dc;--acc:#2f4f9e}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--ink)}
header{position:sticky;top:0;z-index:2;background:var(--card);border-bottom:1px solid var(--line);padding:10px 16px}
h1{font-size:16px;margin:0 0 8px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
select,input,textarea,button{font:inherit}
.bar select,.bar input{padding:4px 6px;border:1px solid var(--line);border-radius:6px;background:#fff}
.prog{margin-left:auto;display:flex;align-items:center;gap:8px;color:var(--muted)}
.meter{width:160px;height:8px;background:var(--line);border-radius:4px;overflow:hidden}
.meter i{display:block;height:100%;background:var(--ok)}
main{padding:12px 16px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line)}
th,td{border-bottom:1px solid var(--line);padding:8px;vertical-align:top;text-align:left}
th{font-size:12px;color:var(--muted);font-weight:600;background:#fafaf8;position:sticky;top:96px}
td.q{max-width:520px}td.q blockquote{margin:0;font-family:Georgia,serif;font-size:14px}
.meta{font-size:12px;color:var(--muted)}
.tag{display:inline-block;font-size:11px;padding:1px 6px;border-radius:10px;background:#eef0f6;color:var(--acc);margin:1px 2px 1px 0}
.st{font-size:11px;font-weight:600;padding:2px 6px;border-radius:10px}
.st.pending{background:#eee;color:#555}.st.confirmed{background:var(--okbg);color:var(--ok)}
.st.rejected{background:var(--badbg);color:var(--bad)}.st.fixed{background:var(--fixbg);color:var(--fix)}
.st.ai_checked{background:#eef0f6;color:var(--acc)}
.qhead{margin:18px 0 4px;font-size:15px}.keyq{border-left:3px solid var(--ok);padding-left:8px;font-family:Georgia,serif}.oldcopy{background:#fcf1dc;color:#8a5a00;padding:2px 6px;border-radius:6px;display:inline-block}
td.lab select{display:block;width:100%;margin-bottom:4px;padding:3px;border:1px solid var(--line);border-radius:5px;background:#fff}
td.lab select.changed{border-color:var(--fix);background:var(--fixbg)}
td.act button{display:block;width:72px;margin-bottom:4px;padding:4px;border-radius:6px;border:1px solid var(--line);background:#fff;cursor:pointer}
td.act button.c{border-color:var(--ok);color:var(--ok)}td.act button.f{border-color:var(--fix);color:var(--fix)}
td.act button.r{border-color:var(--bad);color:var(--bad)}td.act button:hover{filter:brightness(.95)}
td.act textarea{width:100%;min-width:120px;height:40px;border:1px solid var(--line);border-radius:5px;font-size:12px}
tr.done{opacity:.72}
.err{color:var(--bad);font-size:12px}
a{color:var(--acc)}
.tabs{display:flex;gap:4px;margin-bottom:6px}.tabs button{border:1px solid var(--line);background:#fff;border-radius:6px;padding:3px 12px;cursor:pointer}
.tabs button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:10px 0;display:grid;grid-template-columns:1.1fr 2fr 1.3fr;gap:14px}
.card h3{margin:0 0 4px;font-size:15px}.card ul{margin:4px 0;padding-left:18px}.card li{margin:3px 0}
.g{font-weight:700}.zero{color:var(--ok);font-weight:600}.stale{color:var(--bad);font-size:12px}
.card select,.card textarea{width:100%;margin:4px 0;border:1px solid var(--line);border-radius:5px;padding:3px}
.card button{margin:2px 4px 2px 0;padding:4px 8px;border-radius:6px;border:1px solid var(--line);background:#fff;cursor:pointer}
</style></head><body>
<header>
<nav class="tabs"><button id="tabC" class="on">Clauses</button><button id="tabS">Sites</button><button id="tabX">Changes</button></nav>
<h1>Clause review <span class="meta">— only confirmed rows feed the final table · autosaves to review/clauses_review.csv</span></h1>
<div class="bar">
<select id="fSite"><option value="">All sites</option></select>
<select id="fTopic"><option value="">All topics</option></select>
<select id="fConf"><option value="">Any confidence</option><option>high</option><option>medium</option><option>low</option></select>
<select id="fStatus"><option value="">Any status</option><option>pending</option><option>ai_checked</option><option>confirmed</option><option value="fixed">fixed</option><option>rejected</option></select>
<select id="fScope"><option value="">Any scope</option></select>
<input id="fText" placeholder="Search quote…" size="22">
<span class="meta" id="shown"></span>
<div class="prog"><span id="ptext"></span><div class="meter"><i id="pbar" style="width:0"></i></div></div>
</div></header>
<section id="sitesView" hidden>
<div class="bar" style="padding:10px 16px"><select id="sQueue"><option value="">Whole queue</option><option value="a">a · A, D, E sites</option><option value="b">b · B sites mentioning AI</option><option value="c">c · sample of other B</option><option value="d">d · AI-checked, optional</option></select>
<select id="sStatus"><option value="">Any site status</option><option>pending</option><option>ai_checked</option><option>confirmed</option></select>
<select id="sGroup"><option value="">Any proposed group</option></select>
<label class="meta"><input type="checkbox" id="sZero"> only sites with 0 AI keyword hits</label>
<span class="meta" id="sProg"></span></div>
<div id="sList" style="padding:0 16px 16px"></div></section>
<section id="changesView" hidden>
<div class="bar" style="padding:10px 16px"><select id="xStatus"><option value="">Any change status</option><option>pending</option><option>ai_checked</option><option>confirmed</option><option>rejected</option></select>
<select id="xVerdict"><option value="">Any proposed verdict</option><option>real</option><option>artefact</option><option>unclear</option></select>
<span class="meta" id="xProg"></span></div>
<div id="xList" style="padding:0 16px 16px"></div></section>
<main id="clauseView"><table><thead><tr><th>Site / page</th><th>Topic</th><th>Quote</th><th>Labels (content_scope · actor · direction)</th><th>Status</th><th>Action</th></tr></thead>
<tbody id="tb"></tbody></table></main>
<script>
let ROWS=[],OPT={},PROG={};
const $=s=>document.querySelector(s);
const esc=s=>(s??"").toString().replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function fill(sel,vals){const el=$(sel);vals.forEach(v=>{const o=document.createElement("option");o.textContent=v;el.appendChild(o)})}
async function load(){
 const r=await fetch("/api/rows");const d=await r.json();ROWS=d.rows;OPT=d.options;PROG=d.progress;
 fill("#fSite",[...new Set(ROWS.map(r=>r.site))].sort((a,b)=>a.localeCompare(b)));
 fill("#fTopic",[...new Set(ROWS.map(r=>r.topic))].sort());
 fill("#fScope",OPT.content_scope);
 ["#fSite","#fTopic","#fConf","#fStatus","#fScope"].forEach(s=>$(s).onchange=render);$("#fText").oninput=render;
 render();
}
function stLabel(r){return r.status==="confirmed"&&r.fixed==="yes"?"fixed":r.status}
function match(r){
 const s=$("#fSite").value,t=$("#fTopic").value,c=$("#fConf").value,st=$("#fStatus").value,sc=$("#fScope").value,q=$("#fText").value.toLowerCase();
 return(!s||r.site===s)&&(!t||r.topic===t)&&(!c||r.confidence===c)&&(!sc||r.content_scope===sc)
  &&(!st||stLabel(r)===st||(st==="confirmed"&&r.status==="confirmed"))&&(!q||r.quote.toLowerCase().includes(q));
}
function sel(name,r){return `<select data-k="${name}" class="${r[name]!==r['proposed_'+name]?'changed':''}">`+
 OPT[name].map(v=>`<option${v===r[name]?" selected":""}>${v}</option>`).join("")+`</select>`}
function rowHtml(r,i){
 const st=stLabel(r);
 return `<tr data-i="${i}" class="${r.status!=="pending"?"done":""}">
 <td><b>${esc(r.site)}</b><div class="meta">${esc(r.doc_type)} · ${esc(r.method)}<br>fetched ${esc(r.fetched_at)}</div></td>
 <td><span class="tag">${esc(r.topic)}</span><div class="meta">conf ${esc(r.confidence)}${r.improve_wording==="yes"?'<br><span class="tag">improve wording</span>':""}</div></td>
 <td class="q"><blockquote>“${esc(r.quote)}”</blockquote><div class="meta"><a href="${esc(r.source_link)}" target="_blank" rel="noopener">source ↗</a> · ${esc(r.url)}</div></td>
 <td class="lab">${sel("content_scope",r)}${sel("actor",r)}${sel("direction",r)}
  <div class="meta">proposed: ${esc(r.proposed_content_scope)} · ${esc(r.proposed_actor)} · ${esc(r.proposed_direction)}</div></td>
 <td><span class="st ${st}">${st}</span><div class="meta">${esc(r.reviewed_at)}</div></td>
 <td class="act"><button class="c" data-a="confirm">Confirm</button><button class="f" data-a="fix">Fix</button>
  <button class="r" data-a="reject">Reject</button>${r.status!=="pending"?'<button data-a="reset">Undo</button>':""}
  <textarea placeholder="note" data-k="reviewer_note">${esc(r.reviewer_note)}</textarea><div class="err"></div></td></tr>`}
function render(){
 const vis=ROWS.map((r,i)=>[r,i]).filter(([r])=>match(r));
 $("#tb").innerHTML=vis.slice(0,400).map(([r,i])=>rowHtml(r,i)).join("");
 $("#shown").textContent=`${vis.length} rows`+(vis.length>400?" (first 400 shown; filter to see more)":"");
 const p=PROG,pct=p.n?Math.round(100*p.done/p.n):0;
 $("#ptext").textContent=`${p.done} of ${p.n} reviewed (${pct}%) · ${p.confirmed} confirmed · ${p.rejected} rejected`;
 $("#pbar").style.width=pct+"%";
}
document.addEventListener("change",e=>{if(e.target.matches("td.lab select")){const tr=e.target.closest("tr"),r=ROWS[tr.dataset.i];
 e.target.classList.toggle("changed",e.target.value!==r["proposed_"+e.target.dataset.k])}});
document.addEventListener("click",async e=>{
 const b=e.target.closest("button[data-a]");if(!b)return;
 const tr=b.closest("tr"),i=+tr.dataset.i,r=ROWS[i],fields={};
 tr.querySelectorAll("[data-k]").forEach(el=>fields[el.dataset.k]=el.value);
 b.disabled=true;
 try{
  const res=await fetch("/api/save",{method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({ckey:r.ckey,action:b.dataset.a,fields})});
  const d=await res.json();if(!res.ok)throw new Error(d.error||res.status);
  Object.assign(r,{status:d.status,fixed:d.fixed,content_scope:d.content_scope,actor:d.actor,direction:d.direction,
   reviewer_note:d.reviewer_note,reviewed_at:new Date().toISOString().slice(0,19)+"Z"});
  PROG=d.progress;
  render();
 }catch(err){tr.querySelector(".err").textContent="Not saved: "+err.message;b.disabled=false}
});
load();
// ---- Sites tab ----
let SITES=[],GROUPS=[],GNAMES={};
function view(v){["C","S","X"].forEach(k=>$("#tab"+k).classList.toggle("on",k===v));$("#clauseView").hidden=v!=="C";$("#sitesView").hidden=v!=="S";$("#changesView").hidden=v!=="X";$(".bar").hidden=v!=="C"}
$("#tabC").onclick=()=>view("C");
$("#tabS").onclick=async()=>{view("S");
 if(!SITES.length){$("#sList").textContent="Loading sites (scanning saved texts)…";const d=await (await fetch("/api/sites")).json();SITES=d.sites;GROUPS=d.groups;GNAMES=d.group_names;
  fill("#sGroup",[...new Set(SITES.map(s=>s.proposed_group))].sort());["#sQueue","#sStatus","#sGroup","#sZero"].forEach(s=>$(s).onchange=renderSites)}
 renderSites()};
function siteCard(s,i){
 const pages=s.pages.map(p=>`<li>${esc(p.doc)}: <a href="/saved/${p.page_id}" target="_blank">saved text</a> (${esc(p.method)}, ${(p.chars||0).toLocaleString()} chars, ${esc(p.fetched_at)}) · <a href="${esc(p.url)}" target="_blank" rel="noopener">live ↗</a></li>`).join("")||"<li>no readable terms/seller page</li>";
 const tq=s.top_quotes.map(q=>`<li><span class="tag">${esc(q.topic)}${q.strength?" · "+esc(q.strength):""}</span> “${esc(q.quote)}”</li>`).join("")||"<li class=meta>no seller-content clause</li>";
 const aq=s.ai_quotes.map(q=>`<li>“${esc(q)}”</li>`).join("");
 const st=s.status==="confirmed"?`<span class="st confirmed">confirmed by a person: ${esc(s.group)}</span>`:s.status==="ai_checked"?`<span class="st ai_checked">AI-checked: ${esc(s.group)}</span>`:`<span class="st pending">pending</span>`;
 const k=s.key,kq=k?`<div class="keyq">“${esc(k.quote)}”</div><div class="meta">${esc(k.topic)}${k.licence_strength?" · "+esc(k.licence_strength):""} · ${esc(k.doc_type)} · clause ${esc(k.reviewer_status)} · <a href="${esc(k.url)}" target="_blank" rel="noopener">live ↗</a></div>`:'<div class="meta">no key quote (not found)</div>';
 const pick=`<select data-k="ckey">${s.candidates.map(c=>`<option value="${esc(c.ckey)}"${k&&c.ckey===k.ckey?" selected":""}>${esc(c.topic)}${c.strength?" · "+esc(c.strength):""} · ${esc(c.doc)}: ${esc(c.quote.slice(0,110))}</option>`).join("")}</select>`;
 return `<div class="card" data-i="${i}"><div><h3>${esc(s.site)}</h3><div class="g">${esc(s.proposed_label)}</div><div class="meta">${esc(s.why)}</div>
  <div class="meta" style="margin-top:6px">licence_strength <b>${esc(s.licence_strength)}</b> · perpetual <b>${esc(s.perpetual)}</b> · ends_on_deletion <b>${esc(s.ends_on_deletion)}</b></div>
  ${s.deletion_quote?`<div class="meta">deletion: “${esc(s.deletion_quote)}”</div>`:""}<ul class="meta">${pages}</ul></div>
  <div><b>Key quote</b> <span class="meta">(confirming the site confirms this quote; use Fix to pick another)</span>${kq}${s.copy&&s.copy.copy_source?`<div class="meta${s.copy.older_copy?" oldcopy":""}">Copy read: ${esc(s.copy.copy_date)} · ${esc(s.copy.copy_source)}${s.copy.older_copy?` · <a href="${esc(s.copy.copy_url)}" target="_blank" rel="noopener">copy ↗</a>`:""}</div>`:""}<b>Top quotes</b><ul>${tq}</ul><b>AI keyword scan</b> <span class="${s.ai_hits?"":"zero"}">${esc(s.ai_note)}</span> <span class="meta">· strict AI hits ${s.ai_hits_strict}</span><ul class="meta">${aq}</ul>
  ${s.dated_evidence?`<div class="meta" style="border-left:3px solid var(--fix);padding-left:6px"><b>dated_evidence</b> (context only, not used for the group): ${esc(s.dated_evidence)}</div>`:""}
  <div style="margin-top:6px"><b>Opt-out outside the terms</b> <span class="meta">(your note, e.g. a help-centre setting; published as its own column, never part of the group)</span>
  <textarea data-k="optText" placeholder="e.g. Settings → Privacy → 'Allow AI training' toggle">${esc(s.opt_out_outside_terms)}</textarea>
  <input data-k="optUrl" placeholder="https://… source URL" value="${esc(s.opt_out_url)}" style="width:100%;border:1px solid var(--line);border-radius:5px;padding:3px">
  <button data-ox="1">Save opt-out note</button><span class="meta" data-k="optMsg"></span></div></div>
  <div><div class="meta">queue ${esc(s.queue_name)}</div>${st}${s.stale?'<div class="stale">proposal changed since reviewed</div>':""}<div class="meta">${esc(s.reviewed_at)}</div>
  <select data-k="group">${GROUPS.map(g=>`<option value="${g}"${g===(s.group||s.proposed_group)?" selected":""}>${g} — ${esc(GNAMES[g])}</option>`).join("")}</select>
  <textarea data-k="note" placeholder="note">${esc(s.reviewer_note)}</textarea>
  <button data-sa="confirm">Confirm group + key quote</button><button data-sa="change">Change group</button><button data-sa="unreadable">Mark unreadable</button>${s.status!=="pending"?'<button data-sa="reset">Undo</button>':""}
  ${s.candidates.length?`<div style="margin-top:6px"><b>Fix quote</b> <span class="meta">(confirms the group above with this clause as key quote)</span>${pick}<button data-sa="fix_quote">Fix: use this quote</button></div>`:""}
  <div class="err"></div></div></div>`}
const QN={a:"a · All A, D, E1 and E2 sites",b:"b · B sites whose terms mention AI",c:"c · Random sample of 10 other B sites (seeded)",d:"d · The rest: AI-checked, optional"};
function renderSites(){
 const qv=$("#sQueue").value,st=$("#sStatus").value,g=$("#sGroup").value,z=$("#sZero").checked;
 const vis=SITES.map((s,i)=>[s,i]).filter(([s])=>(!qv||s.queue===qv)&&(!st||s.status===st)&&(!g||s.proposed_group===g)&&(!z||s.ai_hits===0));
 let html="",last="";
 for(const [s,i] of vis){if(s.queue!==last){last=s.queue;const n=SITES.filter(x=>x.queue===last),c=n.filter(x=>x.status==="confirmed").length;
  html+=`<h2 class="qhead">${esc(QN[last])} <span class="meta">${c} of ${n.length} confirmed by a person</span></h2>`}html+=siteCard(s,i)}
 $("#sList").innerHTML=html;
 const q=SITES.filter(s=>s.queue!=="d"),done=q.filter(s=>s.status==="confirmed").length,ai=SITES.filter(s=>s.status==="ai_checked").length;
 $("#sProg").textContent=`Queue a–c: ${done} of ${q.length} confirmed by a person (${q.length?Math.round(100*done/q.length):0}%) · ${SITES.filter(s=>s.status==="confirmed").length} of ${SITES.length} sites person-confirmed · ${ai} AI-checked only`;
}
document.addEventListener("click",async e=>{
 const o=e.target.closest("button[data-ox]");if(o){const c=o.closest(".card"),s=SITES[+c.dataset.i];
  try{const r=await fetch("/api/site_extra_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({site:s.site,text:c.querySelector("[data-k=optText]").value,url:c.querySelector("[data-k=optUrl]").value})});
   const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);Object.assign(s,d);c.querySelector("[data-k=optMsg]").textContent=" saved";
  }catch(err){c.querySelector("[data-k=optMsg]").textContent=" Not saved: "+err.message}return}
 const x=e.target.closest("button[data-xa]");if(x){const c=x.closest(".card"),ch=CHANGES[+c.dataset.i];x.disabled=true;
  try{const r=await fetch("/api/change_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:ch.id,action:x.dataset.xa,note:c.querySelector("[data-k=xnote]").value,literal:c.querySelector("[data-k=xlit]").value})});
   const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);Object.assign(ch,{status:d.status,reviewer_note:d.reviewer_note,literal_change:d.literal_change,review:d.review,published:d.published});renderChanges();
  }catch(err){c.querySelector(".err").textContent="Not saved: "+err.message;x.disabled=false}return}
 const b=e.target.closest("button[data-sa]");if(!b)return;
 const c=b.closest(".card"),s=SITES[+c.dataset.i];
 const ck=c.querySelector("[data-k=ckey]");
 const body={site:s.site,action:b.dataset.sa,group:c.querySelector("[data-k=group]").value,note:c.querySelector("[data-k=note]").value,ckey:b.dataset.sa==="fix_quote"&&ck?ck.value:""};
 b.disabled=true;
 try{const r=await fetch("/api/site_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const d=await r.json();if(!r.ok)throw new Error(d.error||r.status);
  Object.assign(s,{status:d.status,group:d.group,reviewer_note:d.reviewer_note,review:d.review,key:d.key,stale:false,reviewed_at:new Date().toISOString().slice(0,19)+"Z"});renderSites();
 }catch(err){c.querySelector(".err").textContent="Not saved: "+err.message;b.disabled=false}
});
// ---- Changes tab ----
let CHANGES=[];
$("#tabX").onclick=async()=>{view("X");
 if(!CHANGES.length){$("#xList").textContent="Loading changes…";CHANGES=(await (await fetch("/api/changes")).json()).changes;
  ["#xStatus","#xVerdict"].forEach(s=>$(s).onchange=renderChanges)}
 renderChanges()};
function changeCard(c,i){
 const st=`<span class="st ${esc(c.status)}">${c.status==="ai_checked"?"AI-checked: "+(c.ai_verdict==="real"?"real":"reject"):c.status==="pending"?"pending":esc(c.status)+" by a person"}</span>${c.published?' <span class="tag">published</span>':' <span class="meta">not published</span>'}`;
 return `<div class="card" data-i="${i}"><div><h3>${esc(c.site)} <span class="meta">[${esc(c.doc_type)}]</span></h3>
  <div class="g">${esc(c.literal_change||(c.fact+": "+c.kind))}</div><div class="meta">rules: ${esc(c.fact)} ${esc(c.kind)}</div>
  <div class="meta">between <b>${esc(c.from_date)}</b> and <b>${esc(c.to_date)}</b>${c.narrowed?" · "+esc(c.narrowed):""}</div>
  <ul class="meta"><li>before: <a href="/saved/${c.from_page}" target="_blank">saved text</a> · <a href="${esc(c.from_url)}" target="_blank" rel="noopener">source ↗</a></li>
  <li>after: <a href="/saved/${c.to_page}" target="_blank">saved text</a> · <a href="${esc(c.to_url)}" target="_blank" rel="noopener">source ↗</a></li>
  <li>diff file: ${esc(c.diff_file)}</li></ul></div>
  <div><b>Before</b> <span class="meta">${esc(c.heading_before||"")}</span><div>${c.quote_before?"“"+esc(c.quote_before)+"”":'<span class="meta">(no matching paragraph)</span>'}</div>
  <b>After</b> <span class="meta">${esc(c.heading_after||"")}</span><div>${c.quote_after?"“"+esc(c.quote_after)+"”":'<span class="meta">(no matching paragraph)</span>'}</div></div>
  <div>${st}<div class="meta">proposed verdict: <b>${esc(c.proposed_verdict)}</b> · ${esc(c.verdict_reason)}</div><div class="meta">${esc(c.reviewed_at||"")}</div>
  <div class="meta" style="margin-top:6px"><b>Literal change</b> (published in History; edit if wrong)</div><textarea data-k="xlit" style="height:70px">${esc(c.literal_change||"")}</textarea>
  <textarea data-k="xnote" placeholder="note">${esc(c.reviewer_note||"")}</textarea>
  <button data-xa="confirm">Confirm change</button><button data-xa="reject">Reject</button>${c.status!=="pending"?'<button data-xa="reset">Undo</button>':""}
  <div class="err"></div></div></div>`}
function renderChanges(){
 const st=$("#xStatus").value,v=$("#xVerdict").value;
 $("#xList").innerHTML=CHANGES.map((c,i)=>[c,i]).filter(([c])=>(!st||c.status===st)&&(!v||c.proposed_verdict===v)).map(([c,i])=>changeCard(c,i)).join("")||"<p class=meta>No detected changes. Run python -m tracker verify-diffs.</p>";
 const done=CHANGES.filter(c=>c.status==="confirmed"||c.status==="rejected").length,ai=CHANGES.filter(c=>c.status==="ai_checked").length;
 $("#xProg").textContent=`${done} of ${CHANGES.length} changes decided by a person · ${ai} AI-checked only · published: person-confirmed and AI-checked real (marked)`;
}
</script></body></html>"""
