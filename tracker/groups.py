"""Proposed site group (keyword proposal only; a human decides) + per-document fetch state.

Group A-E is decided ONLY by seller_content clauses from terms/seller pages.
E is split: E1 = terms (or a known separate seller agreement) not readable / incomplete;
            E2 = readable, no licence or AI clause found after the recall check.
seller_ai_rules (rules about AI-generated listings) never decides a group.
"""
from __future__ import annotations

import re
from collections import Counter

from . import config as C

URL_COLS = {"terms": "terms_url", "seller": "seller_agreement_url", "privacy": "privacy_url"}

GROUP_NAMES = {"A": "trains and says so", "B": "broad licence, no AI-training clause",
               "C": "opt-out available", "D": "explicit ban / promise not to train",
               "E1": "terms not readable or incomplete",
               "E2": "readable, no seller-content licence or AI-training clause found after recall check"}

AI_TOPICS = ("ai_training", "no_training_promise", "ai_use_by_platform", "seller_ai_rules")


def group_label(g: str, strength: str) -> str:
    """Display name; B with a limited/unclear licence keeps B but carries a visible tag (not in B headline)."""
    name = f"{g} ({GROUP_NAMES[g]})"
    if g == "B" and strength != "broad":
        name += f" [licence: {strength}]"
    return name


def latest(con, url):
    from .extract import best_page
    return best_page(con, url) or con.execute(
        "SELECT * FROM pages WHERE url=? AND source='live' ORDER BY id DESC LIMIT 1", (url,)).fetchone()


def doc_state(con, s: dict, doc: str) -> tuple[str, object, str]:
    """(state, page, why). state: ok | fail | incomplete | robots | not_found | no_separate | skipped"""
    if s["url_status"].startswith("skipped"):
        return "skipped", None, s["url_status"]
    url = s.get(URL_COLS[doc])
    if not url:
        if f"{doc}:no separate agreement found" in s["url_status"]:
            return "no_separate", None, "no separate agreement found"
        m = re.search(rf"{doc}:not found( \(([^)]*\)?)\))?", s["url_status"])
        return "not_found", None, "URL not found" + (f": {m.group(2)}" if m and m.group(2) else
                                                     " (home/hop2/sitemap)")
    p = latest(con, url)
    incomplete = doc in {d.strip() for d in (s.get("incomplete_docs") or "").split(",")} and not (
        p and p["method"] in ("manual", "wayback_current"))
    if incomplete:
        return "incomplete", p, (f"terms incomplete when fetched ({p['text_len'] if p else 0:,} chars): "
                                 "sections load on click; render did not load them")
    if p and p["ok"] and (p["text_len"] or 0) >= C.MIN_LEGAL_TEXT:
        return "ok", p, ""
    if p and (p["error"] or "").startswith("robots-disallowed"):
        return "robots", p, "not fetched (robots.txt)"
    why = (p["error"] if p else "not fetched") or (
        f"thin text ({p['text_len']} chars; JS-only?)" if (p["text_len"] or 0) < C.MIN_LEGAL_TEXT else "failed")
    return "fail", p, why


def _seller_rows(con, site: str):
    return con.execute("""SELECT topic, direction, confidence, review_visible, label_source, reviewer_status FROM clauses
                          WHERE site=? AND content_scope='seller_content' AND doc_type IN ('terms','seller')
                          AND topic != 'seller_ai_rules'""", (site,)).fetchall()


def keyword_group(con, site: str, final: bool = False) -> tuple[str, str]:
    """A/B/C/D or E (not yet split), from seller_content clauses in terms/seller only.
    final=True: only reviewer-confirmed rows count (for the published table)."""
    rows = [r for r in _seller_rows(con, site) if not final or r["reviewer_status"] == "confirmed"]
    if any(r["direction"] == "permits_training" for r in rows):
        return "A", "seller-content clause permits AI training"
    if any(r["topic"] == "opt_out" and r["review_visible"] for r in rows):
        return "C", "seller-content opt-out clause mentioning AI/licence"
    if any(r["topic"] == "no_training_promise" for r in rows):
        return "D", "seller-content clause says content is not used to train"
    lic = [r for r in rows if r["topic"] == "licence" and r["confidence"] in ("high", "medium")]
    if lic:
        how = "recall check" if all(r["label_source"] == "recall" for r in lic) else "keyword rules"
        return "B", f"broad seller-content licence, no AI-training clause ({how})"
    return "E", "no seller-content AI/licence clause found in terms/seller pages"


def proposed_group(con, s: dict, final: bool = False) -> tuple[str, str]:
    g, why = keyword_group(con, s["site"], final)
    if g in ("A", "D"):
        return g, why            # explicit AI wording counts even from partial text
    terms_state, _, terms_why = doc_state(con, s, "terms")
    seller_state, _, seller_why = doc_state(con, s, "seller")
    if terms_state != "ok":
        return "E1", f"terms {terms_state}: {terms_why}"
    if seller_state in ("not_found", "fail", "incomplete"):
        return "E1", f"seller agreement {seller_state.replace('_', ' ')}: {seller_why}"
    if g == "E":
        return "E2", "readable; no seller-content licence or AI-training clause found after recall check"
    return g, why


def ai_mentioned_in_terms(con, site: str) -> str:
    c = Counter()
    for r in con.execute("""SELECT topic, paragraph FROM clauses WHERE site=? AND doc_type IN ('terms','seller')""",
                         (site,)):
        if r["topic"] in AI_TOPICS:
            c[r["topic"]] += 1
        elif r["topic"] == "anti_scraping" and re.search(r"artificial intelligence|machine[- ]learning|\bAI\b"
                                                         r"|\bmodels?\b", r["paragraph"] or "", re.I):
            c["anti_scraping(AI)"] += 1
    if not c:
        return "no"
    return "yes (" + ", ".join(f"{k} {v}" for k, v in c.most_common()) + ")"


def privacy_ai(con, site: str) -> str:
    c = Counter(r["direction"] for r in con.execute(
        """SELECT direction FROM clauses WHERE site=? AND doc_type='privacy'
           AND topic IN ('ai_training','no_training_promise','ai_use_by_platform')""", (site,)))
    if not c:
        return "0"
    return f"{sum(c.values())} (" + ", ".join(f"{k} {v}" for k, v in c.most_common()) + ")"


# ---- site-level licence facts (keyword proposals; a human confirms in the site review tab) --------------
_DEL = re.compile(r"\b(delet\w*|remov\w*|terminat\w*|clos(e|es|ed|ing) (your|the) account|cancel\w*)\b", re.I)
_ENDS = re.compile(r"\b(licen[cs]es?|rights?)\b[^.]{0,160}\b(terminat\w*|end(s|ed)?|ceases?|expires?|revoked)\b"
                   r"|\b(terminat\w*|end(s|ed)?|ceases?|expires?)\b[^.]{0,80}\b(licen[cs]es?|rights?)\b", re.I)
_SURVIVES = re.compile(r"\bsurviv\w*|\bcontinue[sd]? (to apply|in effect|after)|\bperpetual|\birrevocabl\w*"
                       r"|\bmay (retain|keep|continue to (use|display))|\bbackup copies|\barchiv\w*", re.I)
_DEL_STRICT = re.compile(r"\b(delet\w*|remov\w*)\b", re.I)
_LIC = re.compile(r"\blicen[cs]e", re.I)
_PERP = re.compile(r"(?<!non-)(?<!non)\b(perpetual\w*|irrevocabl\w*)", re.I)
_GRANT = re.compile(r"\blicen[cs]e|\bgrant|\bright\b", re.I)
_NARROW_SCOPE = re.compile(r"\b(comments?|reviews?|ratings?|feedback|suggestions?|Submissions|UGC)\b")
_CONTENT = re.compile(r"\b(content|materials?|works?|artworks?|listings?|designs?|submissions?|uploads?)\b", re.I)
# licences the platform grants to the user (to use the service) are not about seller content
_TO_USER = re.compile(r"\bgranted to you|\blicen[cs]es? to you\b|\byour licen[cs]e to (use|access|the)"
                      r"|\blicen[cs]es? granted by (us|[A-Z]\w+)\b|\byou may not|\byou shall not", re.I)


def _sentence(par: str, m) -> str:
    from .extract import make_quote
    return make_quote(par, m.start())


def _q(sent: str) -> str:
    w = sent.split()
    return sent if len(w) <= 40 else " ".join(w[:40]) + " …"


def site_licence(con, s: dict) -> dict:
    """licence_strength (broad|limited|unclear|not found), perpetual (yes|no|unclear),
    ends_on_deletion (yes|no|unclear) + one evidence quote each."""
    from .extract import current_docs, page_lines
    rows = con.execute("""SELECT licence_strength, paragraph, quote FROM clauses WHERE site=? AND topic='licence'
                          AND content_scope='seller_content' AND doc_type IN ('terms','seller')
                          AND reviewer_status != 'rejected'""", (s["site"],)).fetchall()
    out = {"licence_strength": "not found", "licence_quote": "", "perpetual": "unclear", "perpetual_quote": "",
           "ends_on_deletion": "unclear", "deletion_quote": ""}
    if rows:
        for level in ("broad", "limited", "unclear"):
            hit = [r for r in rows if r["licence_strength"] == level]
            if hit:
                out["licence_strength"], out["licence_quote"] = level, hit[0]["quote"]
                break
        # perpetual = a licence-granting SENTENCE with perpetual/irrevocable, not one that covers only comments,
        # reviews, feedback, "Submissions" or UGC (2026-12-10: Redbubble/TeePublic comments, Zazzle Submissions,
        # Itch.io UGC had made the whole site "perpetual").
        from .verified import sentences
        for r in rows:
            hit = next((sn for sn in sentences(r["paragraph"] or "") if _PERP.search(sn) and _GRANT.search(sn)
                        and not _NARROW_SCOPE.search(sn)), None)
            if hit:
                out["perpetual"], out["perpetual_quote"] = "yes", _q(hit)
                break
    from .extract import sentence_starts
    for doc, url, page in current_docs(con, s):
        if doc not in ("terms", "seller"):
            continue
        for _, line in page_lines(page):
            if not (_LIC.search(line) and _DEL.search(line)):
                continue
            st = sentence_starts(line) + [len(line)]
            for i in range(len(st) - 1):
                sent = line[st[i]:st[i + 1]].strip()
                if not (_LIC.search(sent) and _DEL.search(sent) and _CONTENT.search(sent)) or _TO_USER.search(sent):
                    continue
                neg = re.search(r"\b(does|do|will|shall) not (terminate|end|cease|expire)|\bnot terminate", sent, re.I)
                # explicit "licence ends when removed" = yes, even with listed exceptions (the quote shows them);
                # "does not terminate" / survival wording alone = no. First decisive sentence wins.
                if out["ends_on_deletion"] != "unclear":
                    break
                if not neg and not _DEL_STRICT.search(sent):
                    continue   # account termination / survival lists are not about deleting content
                if neg:
                    out["ends_on_deletion"], out["deletion_quote"] = "no", _q(sent)
                elif _ENDS.search(sent):
                    out["ends_on_deletion"], out["deletion_quote"] = "yes", _q(sent)
                elif _SURVIVES.search(sent) and _DEL_STRICT.search(sent):
                    out["ends_on_deletion"], out["deletion_quote"] = "no", _q(sent)
    if out["ends_on_deletion"] == "yes" and out["perpetual"] == "unclear":
        out["perpetual"] = "no"
    return out
