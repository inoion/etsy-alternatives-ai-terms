"""Keyword flags over the cleaned text of each legal page -> `clauses` (status pending).

Each candidate gets:
- quote: starts at a sentence start; max 40 words, then " …". The part before "…" is an exact
  substring of the saved text.
- topic: ai_training | no_training_promise | ai_use_by_platform | opt_out | licence | anti_scraping
  (a statement that content/data is NOT used to train = no_training_promise, never ai_training)
- content_scope / actor / direction: proposed by keyword rules, confirmed by a human
- review_visible: opt_out rows are hidden from review unless they also mention AI/ML/training/
  models or a content licence
- confidence: high | medium | low (how sure the keyword rules are about the topic, not the label)
Anti-scraping clauses (rules on what *users* may do) never count as AI-training clauses.
"""
from __future__ import annotations

import csv
import hashlib
import re

from . import config as C
from .csvio import read_csv
from .db import connect

MAX_WORDS = 40
I = re.I

AI_TERMS = re.compile(r"artificial intelligence|machine[- ]learning|\bAI\b|\bLLMs?\b|large language model"
                      r"|[Gg]enerative|[Ff]oundation models?|[Nn]eural network")
TRAIN = re.compile(r"\b(train(s|ed|ing)?|fine[- ]tun(e|es|ed|ing)|retrain(s|ed|ing)?)\b", I)
MODEL = re.compile(r"\b(models?|algorithms?)\b", I)
SCRAPE = re.compile(r"\b(scrap(e|es|ed|ing|er|ers)|crawl(s|ed|ing|er|ers)?|spiders?|robots?|data[- ]mining"
                    r"|harvest(ing)?)\b", I)
USER_BAN = re.compile(r"\byou (agree )?(will |shall |must |may )?not\b|\byou agree not to\b"
                      r"|\bprohibit(ed|s)?\b|\bnot permitted\b|\bwithout (our )?(express )?(prior )?"
                      r"(written )?(permission|consent)\b", I)
PLATFORM_PROMISE = re.compile(r"\bwe (will|do|shall) not\b|\bwe won[’']t\b|\bwe don[’']t\b|\bnever\b", I)
WE = re.compile(r"\b(we|us|our)\b", I)
OPT_OUT = re.compile(r"\bopt(ing|ed)?[- ]?out\b", I)
LICENCE = re.compile(r"\blicen[cs]e", I)
PERPETUAL = re.compile(r"\b(perpetual(ly)?|irrevocabl[ey])\b", I)
BROAD = re.compile(r"\b(sub-?licen[sc]\w*|world-?wide|royalty[- ]free|transferable)\b", I)
CONTENT = re.compile(r"\b(your content|user content|content you|your (listings|photos|images|works?|designs?)"
                     r"|materials you|you (post|upload|submit))\b", I)

SENT_END = re.compile(r"(?<=[.!?])[\"”’)]*\s+(?=[\"“(\[]?[A-Z0-9])")
ABBREV = {"e.g.", "i.e.", "etc.", "inc.", "ltd.", "no.", "co.", "vs.", "u.s.", "st.", "mr.", "ms.", "dr."}


def sentence_starts(par: str) -> list[int]:
    starts = [0]
    for m in SENT_END.finditer(par):
        before = par[:m.start()].split()
        if before and before[-1].lower().rstrip("\"”’)") in ABBREV:
            continue
        # a lone section letter/number ("C.", "(H)", "11.") is not a sentence on its own
        if len(par[starts[-1]:m.start()].split()) == 1 and re.fullmatch(r"\(?[A-Za-z0-9]{1,3}[.)]", before[-1]):
            continue
        starts.append(m.end())
    return starts


def make_quote(par: str, pos: int) -> str:
    starts = sentence_starts(par)
    start = max(s for s in starts if s <= pos)
    nxt = [s for s in starts if s > start]
    sent = par[start:(nxt[0] if nxt else len(par))].rstrip()
    words = list(re.finditer(r"\S+", sent))
    if len(words) <= MAX_WORDS:
        return sent
    return sent[:words[MAX_WORDS - 1].end()] + " …"


# rules for sellers about AI-generated listings/content (never decides a group)
SELLER_AI = re.compile(r"\b(AI|artificial intelligence)[- ](generated|created|assisted|made)\b"
                       r"|\bgenerated (by|with|using) (an? )?(AI|artificial intelligence|generative)"
                       r"|\b(created|made|produced) (with|using|by) (an? )?(AI|artificial intelligence|generative)"
                       r"|\bwith the (assistance|help|use) of (AI|artificial intelligence|generative)"
                       r"|\bgenerative AI (tools?|content|art|works?|images?|designs?)\b", I)
SELLER_AI_CTX = re.compile(r"\b(listings?|items?|products?|uploads?|upload|submit\w*|post\w*|sell\w*|labels?|label\w*"
                           r"|tag\w*|disclos\w*|mark\w*|identif\w*|prohibit\w*|allowed|permitted|artworks?|works?"
                           r"|designs?|images?|content)\b", I)
# "development / improvement of AI and machine learning models" = building models from the data: treated as
# training (direction permits_training, confidence medium) even without the word "train"
MODEL_DEV = re.compile(r"\b(develop\w*|improv\w*|build\w*|enhanc\w*)\b[^.;]{0,60}\b(artificial intelligence|AI|"
                       r"machine[- ]learning|generative|large language|LLMs?)\b[^.;]{0,60}\bmodels?\b", I)
IMPROVE = re.compile(r"\bimprov(e|es|ed|ing|ement|ements)\b", I)


def classify(par: str) -> tuple[str, str, int] | None:
    """Return (topic, confidence, match_pos) or None if not a candidate."""
    ai, train, scrape = AI_TERMS.search(par), TRAIN.search(par), SCRAPE.search(par)
    user_ban, promise, content = USER_BAN.search(par), PLATFORM_PROMISE.search(par), CONTENT.search(par)

    # 1. AI training by the platform / partners (or a promise not to)
    if train and (ai or MODEL.search(par)):
        rule_on_users = bool(user_ban) and not promise and not content
        if rule_on_users:   # e.g. "you may not use the Services to train AI models"
            return "anti_scraping", "medium", train.start()
        conf = "high" if ai and (content or promise or WE.search(par)) else ("medium" if ai else "low")
        return "ai_training", conf, train.start()
    # 1b. rules about AI-generated listings / uploads
    sai = SELLER_AI.search(par)
    # platform AI output/features ("AI-generated summaries we offer", "output is a suggestion") are not
    # rules about sellers' AI-generated listings unless the paragraph also imposes a rule
    platform_output = re.search(r"\b(output|offering|we (may )?(offer|provide|use))\b", par, I) and not re.search(
        r"\byou (must|may not|will not|shall not|agree)\b|\bsellers? (must|may not)\b|\bmust\b|\bprohibit", par, I)
    if sai and SELLER_AI_CTX.search(par) and not platform_output:
        return "seller_ai_rules", "high" if user_ban or re.search(r"\b(must|required?|disclos|label)", par, I) \
            else "medium", sai.start()
    # 2. anti-scraping / anti-crawling rules on users
    if scrape:
        return "anti_scraping", "high" if user_ban else "medium", scrape.start()
    # 3. opt-outs
    oo = OPT_OUT.search(par)
    if oo:
        conf = "high" if (ai or train or content) else \
            ("medium" if re.search(r"\b(data|information|content)\b", par, I) else "low")
        return "opt_out", conf, oo.start()
    # 4. platform says it uses AI (not training)
    if ai:
        return "ai_use_by_platform", "high" if WE.search(par) else "medium", ai.start()
    # 5. content licence
    lic, perp, broad = LICENCE.search(par), PERPETUAL.search(par), BROAD.search(par)
    if lic and (perp or broad):
        conf = "high" if perp and content else ("medium" if perp or content else "low")
        return "licence", conf, min(m.start() for m in (lic, perp, broad) if m)
    if perp:
        return "licence", "low", perp.start()
    return None


# ---- proposed labels (keyword rules; a human confirms) ----------------------------------
NEG_TRAIN = re.compile(r"\b(not|never|won[’']t|don[’']t|doesn[’']t|cannot|no)\b[^.;]{0,160}?\b(train|fine[- ]tun)", I)
SELLER_CONTENT = re.compile(r"\b(your content|user content|seller content|member content|shop content|content you"
                            r"|your (listings?|photos?|images?|works?|designs?|artwork|products?|creations?)"
                            r"|materials? you|you (post|upload|submit|share)|uploaded (content|image files?|images?|files?|designs?|works?)|user[- ]generated)\b", I)
PERSONAL = re.compile(r"\b(personal (data|information)|information (we collect|about you)|data about you"
                      r"|behaviou?ral|usage data|device|cookies?|browsing|analytics|anonymi[sz]ed data)\b", I)
SUPPORT = re.compile(r"\b(support|customer service|chat(bot)?s?|conversations?|feedback|communications?"
                     r"|messages you send us|surveys?|calls?)\b", I)
TOOL = re.compile(r"\b(microsoft clarit?y|clarify|google analytics|hotjar|intercom|zendesk|plug-?ins?"
                  r"|integrations?|third[- ]party (tools?|apps?|services?))\b", I)
AI_FIRMS = re.compile(r"\b(openai|anthropic|google gemini|chatgpt|third[- ]party (ai|artificial)|ai (service )?"
                      r"(providers?|companies|vendors|developers)|other ai|outside ai)\b", I)
PARTNERS = re.compile(r"\b(partners?|vendors?|service providers?|affiliates?|subsidiar(y|ies)"
                      r"|third parties authori[sz]ed|authori[sz]ed (by|third))\b", I)
LIC_TERMS = re.compile(r"\blicen[cs]e\b[^.]{0,120}\b(content|works?|materials?)\b|\b(content|works?)\b[^.]{0,120}\blicen[cs]e", I)
AI_ANY = re.compile(r"artificial intelligence|machine[- ]learning|\bAI\b|\btrain(s|ed|ing)?\b|\bmodels?\b", I)


def labels(par: str, doc_type: str, topic: str) -> dict:
    ai, train = AI_TERMS.search(par) or MODEL.search(par), TRAIN.search(par)
    if SELLER_CONTENT.search(par):
        scope = "seller_content"
    elif PERSONAL.search(par) or (doc_type == "privacy" and re.search(r"\b(data|information)\b", par, I)):
        scope = "personal_data"
    elif SUPPORT.search(par):
        scope = "support_or_other"
    else:
        scope = "unclear"
    improve = "no"
    if topic == "seller_ai_rules":
        return {"content_scope": scope, "actor": "sellers_users", "direction": "rule_on_sellers",
                "improve_wording": improve}
    if TOOL.search(par):
        actor = "third_party_tool"
    elif AI_FIRMS.search(par):
        actor = "outside_ai_firms"
    elif PARTNERS.search(par):
        actor = "partners_vendors"
    elif WE.search(par) or re.search(r"\b(etsy|ebay|carrd|gumroad|shopify|wix)\b", par, I):
        actor = "platform"
    else:
        actor = "unclear"
    if train and ai and NEG_TRAIN.search(par) and topic != "anti_scraping":
        direction = "prohibits_training"
    elif train and ai and topic != "anti_scraping":
        direction = "permits_training"
    elif topic == "anti_scraping" and train:
        direction = "prohibits_training"   # rule on users (not the platform); topic says so
    elif ai:
        direction = "ai_feature_only"
    else:
        direction = "unclear"
    # "AI is used to improve the service" without any training wording: a feature, never group A
    if ai and IMPROVE.search(par) and not train and topic != "anti_scraping":
        direction, improve = "ai_feature_only", "yes"
    # ... but developing / improving AI or ML *models* from the content is training in substance
    if MODEL_DEV.search(par) and not NEG_TRAIN.search(par) and topic not in ("anti_scraping", "seller_ai_rules") \
            and not re.search(r"\byou (will|shall|may|must) not\b", par, I):
        direction, improve = "permits_training", "no"
    return {"content_scope": scope, "actor": actor, "direction": direction, "improve_wording": improve}


def review_visible(par: str, topic: str) -> int:
    if topic != "opt_out":
        return 1
    return int(bool(AI_ANY.search(par) or LIC_TERMS.search(par)))


def keywords(par: str) -> str:
    named = (("ai", AI_TERMS), ("train", TRAIN), ("scrape", SCRAPE), ("opt-out", OPT_OUT),
             ("licence", LICENCE), ("perpetual/irrevocable", PERPETUAL), ("broad", BROAD))
    return ",".join(n for n, rx in named if rx.search(par))


DOCS = (("terms", "terms_url"), ("seller", "seller_agreement_url"), ("privacy", "privacy_url"))


def site_docs(s: dict) -> list[tuple[str, str]]:
    docs = [(d, s.get(col, "")) for d, col in DOCS]
    for extra in filter(None, (s.get("extra_urls") or "").split(" | ")):
        d, _, u = extra.partition("=")
        docs.append((d.strip(), u.strip()))
    return [(d, u) for d, u in docs if u]


def best_page(con, url: str):
    """Current version of a URL: manual text > slice of a combined legal page > complete Wayback copy >
    render > newest live."""
    p = con.execute(
        "SELECT * FROM pages WHERE url=? AND ok=1 AND (source IN ('live','manual') OR method='wayback_current') "
        "ORDER BY (method='manual') DESC, (method='slice') DESC, (method='wayback_current') DESC, "
        "(method='render') DESC, id DESC LIMIT 1",
        (url,)).fetchone()
    if p is not None and p["method"] == "wayback_current":
        # a later plain/proxy live fetch with the SAME cleaned text replaces the Wayback copy (2026-12-09, Mercari)
        wb = _read_text(p["text_path"])
        for lv in con.execute("SELECT * FROM pages WHERE url=? AND ok=1 AND source='live' AND method IN ('plain','proxy') "
                              "AND id>? ORDER BY id DESC", (url, p["id"])).fetchall():
            if wb and _read_text(lv["text_path"]) == wb:
                return lv
    return p


def _read_text(path) -> str:
    try:
        return open(path, encoding="utf-8").read() if path else ""
    except OSError:
        return ""


NEW_COLS = ("topic", "confidence", "content_scope", "actor", "direction", "review_visible", "improve_wording",
            "licence_strength",
            "ckey")

# recall check (A1): wide net over terms/seller pages of sites that would otherwise be group E
RECALL = re.compile(r"licen[cs]e|\bgrant|perpetual|irrevocabl|sublicens|royalty|world-?wide|your content"
                    r"|user content|submission", I)
GRANT = re.compile(r"\blicen[cs]e|\bgrant", I)
USE_RIGHTS = re.compile(r"\b(reproduc\w*|display\w*|distribut\w*|publish\w*|modif\w*|adapt\w*|cop(y|ies|ying)"
                        r"|derivative|perform\w*|transmit\w*|right to use|use, )", I)
TO_PLATFORM = re.compile(r"\byou (hereby |also |expressly )?(grant|give|licen[cs]e|authori[sz]e)\b"
                         r"|\bgrant(s|ing)? (to )?(us|we)\b|\b(posting|uploading|submitting|providing)\b[^.]{0,80}"
                         r"\b(grant|licen[cs]e)", I)
MAX_RECALL = 8
# a licence the platform grants TO the user (access / use of the service) is not a seller-content licence
LICENCE_TO_USER = re.compile(r"\byou are (hereby )?granted\b|\bwe (hereby )?grant (to )?you\b|\bgrants? (to )?you\b"
                             r"|\bgranted to you\b|\blicen[cs]es? to you\b", I)


def to_user_licence(par: str) -> bool:
    return bool(LICENCE_TO_USER.search(par) and not TO_PLATFORM.search(par))


def ckey(site: str, url: str, doc: str, par: str) -> str:
    """Stable clause key (survives re-extraction), used by the review CSV."""
    return hashlib.sha1(f"{site}|{url}|{doc}|{par}".encode("utf-8")).hexdigest()[:16]


def seller_licence(par: str) -> bool:
    """You grant the platform rights over your content (not: the platform grants you a licence)."""
    return bool(GRANT.search(par) and (SELLER_CONTENT.search(par) or GENERIC_CONTENT.search(par))
                and (BROAD.search(par) or PERPETUAL.search(par) or USE_RIGHTS.search(par))
                and TO_PLATFORM.search(par))


GENERIC_CONTENT = re.compile(r"\b(content|materials?|designs?|artworks?|works?|images?|photos?|submissions?"
                             r"|submitted|listings?|intellectual property rights)\b", I)


def page_lines(page):
    yield from text_lines((C.ROOT / page["text_path"]).read_text(encoding="utf-8"))


def text_lines(text: str):
    heading = ""
    for line in text.split("\n"):
        if line.startswith("## "):
            if len(line.split()) < 26:      # a real heading
                heading = line[3:][:200]
                continue
            line = line[3:]                 # a whole paragraph marked up as a heading (e.g. Cara)
        if len(line.split()) < 6:
            continue
        yield heading, line


def current_docs(con, s: dict):
    """(doc, url, page) for a site's legal docs, the same page served for several docs only once."""
    seen = set()
    for doc, url in site_docs(s):
        page = best_page(con, url)
        if not page or not page["text_path"] or page["content_hash"] in seen:
            continue
        seen.add(page["content_hash"])
        yield doc, url, page


# licence strength (licence clauses only). broad = perpetual / irrevocable / sublicensable / transferable /
# worldwide AND no wording that limits the licence to operating/providing the service.
STRONG = re.compile(r"\b(perpetual(ly)?|irrevocabl[ey]|sub-?licen[sc]\w*|transferable|world-?wide)\b", I)
# explicit limits: "limited licence", "solely/only/sole purpose", "as (reasonably) necessary to"
EXCLUSIVE = re.compile(r"\blimited (licen[cs]e|right)|\bsolely\b|\bonly (for|to|as|in)\b|\bsole purpose"
                       r"|\bas (reasonably )?necessary (to|for)|\bterminates? when you (delete|remove)", I)
# purpose phrases that tie the licence to running the service ...
PURPOSE = re.compile(r"\bfor the (limited )?purposes? of (operating|providing|fulfilling|hosting|displaying|offering"
                     r"|making|printing|producing)|\bto enable us to (operate|provide)", I)
# ... unless the same paragraph widens it
WIDER = re.compile(r"\bpromot\w*|\bmarket(ing)?\b|\badvertis\w*|\bany (other )?(lawful |legal )?purpose"
                   r"|\bwithout limitation|\bresearch|\btrain\w*|machine learning", I)


def licence_strength_v1(par: str) -> str:
    """Round-6 rule (kept for the flip report only)."""
    if EXCLUSIVE.search(par) or (PURPOSE.search(par) and not WIDER.search(par)):
        return "limited"
    if STRONG.search(par):
        return "broad"
    return "unclear"


# Rule of 2026-12-09 (final): broad = worldwide AND at least one of perpetual / irrevocable / sublicensable /
# transferable, regardless of the stated purpose. limited = described as "limited", or tied to a narrow stated
# purpose with none of those four words. Otherwise unclear. Negated forms ("non-transferable") never count.
WORLD = re.compile(r"\bworld-?wide\b|\bthroughout the world\b", I)
FOUR = re.compile(r"\b(non-?|not )?(perpetual(ly)?|irrevocabl[ey]|sub-?licen[sc]\w*|transferable)\b", I)
LIMITED_DESC = re.compile(r"\blimited (licen[cs]e|right)", I)
NARROW = re.compile(r"\bsolely\b|\bonly (for|to|as|in)\b|\bsole purpose|\bas (reasonably )?necessary (to|for)", I)


def _grant_text(par: str) -> str:
    """The sentences that carry the licence (fall back to the whole paragraph)."""
    from .diff import sentences
    s = [x for x in sentences(par) if re.search(r"licen[cs]|\bgrant|\bright to", x, I)]
    return " ".join(s) or par


def licence_strength(par: str) -> str:
    """broad | limited | unclear (keyword proposal; a human confirms)."""
    t = _grant_text(par)
    four = [m for m in FOUR.finditer(t) if not m.group(1)]
    if WORLD.search(t) and four:
        return "broad"
    if LIMITED_DESC.search(t) or ((NARROW.search(t) or PURPOSE.search(t)) and not four):
        return "limited"
    return "unclear"


def insert_clause(con, s, doc, url, page, heading, line, topic, conf, pos, source="keyword",
                  secondary: bool = False) -> int:
    # a second row for the same paragraph (e.g. a licence paragraph that also mentions AI) gets its own key
    key = ckey(s["site"], url, doc, line + ("|" + topic if secondary else ""))
    if con.execute("SELECT 1 FROM clauses WHERE ckey=? AND reviewer_status!='pending'", (key,)).fetchone():
        return 0        # already reviewed by a human: keep that row, do not add a pending duplicate
    lab = labels(line, doc, topic)
    if source == "recall":      # recall rows are, by definition, seller-content licences
        lab["content_scope"] = "seller_content"
    if topic == "licence" and to_user_licence(line):
        lab["content_scope"] = "licence_to_user"
    if topic == "ai_training" and lab["direction"] == "prohibits_training":
        topic = "no_training_promise"
    if topic == "ai_use_by_platform" and lab["direction"] == "permits_training":   # model-development wording
        topic, conf = "ai_training", "medium"
    cur = con.execute(
        """INSERT OR IGNORE INTO clauses (site, page_id, doc_type, quote, paragraph,
           section_heading, keywords, ai_related, topic, confidence, content_scope, actor,
           direction, review_visible, improve_wording, ckey, label_source, reviewer_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'pending')""",
        (s["site"], page["id"], doc, make_quote(line, pos), line, heading, keywords(line),
         int(topic == "ai_training"), topic, conf, lab["content_scope"], lab["actor"],
         lab["direction"], review_visible(line, topic), lab["improve_wording"], key,
         source))
    return cur.rowcount


def recall_pass(con, s: dict) -> int:
    """For a site still in group E: list up to 8 recall paragraphs per site; seller-content licences
    become licence clauses (confidence medium, label_source recall) -> proposed B."""
    from .groups import keyword_group
    if keyword_group(con, s["site"])[0] != "E":
        return 0
    found = []
    for doc, url, page in current_docs(con, s):
        if doc not in ("terms", "seller"):
            continue
        for heading, line in page_lines(page):
            m = RECALL.search(line)
            if m and line not in {f[6] for f in found}:
                found.append((not seller_licence(line), len(found), doc, url, page, heading, line, m))
    n = 0
    # seller-content licences first, then document order; at most 8 per site
    for not_sl, _, doc, url, page, heading, line, m in sorted(found, key=lambda x: x[:2])[:MAX_RECALL]:
        if True:
            sl = not not_sl
            con.execute("""INSERT INTO recall_hits (site, doc_type, url, page_id, quote, seller_licence, matched)
                           VALUES (?,?,?,?,?,?,?)""",
                        (s["site"], doc, url, page["id"], make_quote(line, (TO_PLATFORM.search(line) or m).start() if sl else m.start()), int(sl),
                         ",".join(sorted({x.group(0).lower() for x in RECALL.finditer(line)}))))
            if not sl:
                continue
            pos = (TO_PLATFORM.search(line) or GRANT.search(line)).start()
            if insert_clause(con, s, doc, url, page, heading, line, "licence", "medium", pos, "recall"):
                n += 1
            else:   # already a (low-confidence) keyword licence row: the recall check raises it
                n += con.execute("""UPDATE clauses SET confidence='medium', content_scope='seller_content',
                                    label_source='recall' WHERE page_id=? AND paragraph=? AND topic='licence'
                                    AND reviewer_status='pending'""", (page["id"], line)).rowcount
    return n


def is_content_licence(par: str) -> bool:
    lic = LICENCE.search(par)
    return bool(lic and (PERPETUAL.search(par) or BROAD.search(par)) and SELLER_CONTENT.search(par)
                and (TO_PLATFORM.search(par) or seller_licence(par)))


def paragraph_rows(text: str, doc: str) -> list[dict]:
    """The live extraction rules on one text, without the database (used for Wayback copies):
    classify + labels, the topic renames done by insert_clause, the second licence row of run(), and the
    recall rule (a paragraph granting the platform rights over seller content = seller-content licence).
    Difference from live: the recall rule is applied to every page, not only to sites still in group E."""
    out = []
    for heading, line in text_lines(text):
        r = classify(line)
        cand = []
        if r:
            cand.append((r[0], r[1], r[2], "keyword"))
            if r[0] != "licence" and is_content_licence(line):
                cand.append(("licence", "high" if PERPETUAL.search(line) else "medium",
                             LICENCE.search(line).start(), "keyword"))
        has_lic = any(c[0] == "licence" for c in cand)
        if seller_licence(line) and not has_lic:
            cand.append(("licence", "medium", (TO_PLATFORM.search(line) or GRANT.search(line)).start(), "recall"))
        for topic, conf, pos, src in cand:
            lab = labels(line, doc, topic)
            if src == "recall" or (topic == "licence" and seller_licence(line)):
                lab["content_scope"] = "seller_content"      # as the recall check raises it
                conf = "medium" if conf == "low" else conf
            if topic == "licence" and to_user_licence(line):
                lab["content_scope"] = "licence_to_user"
            if topic == "ai_training" and lab["direction"] == "prohibits_training":
                topic = "no_training_promise"
            if topic == "ai_use_by_platform" and lab["direction"] == "permits_training":
                topic, conf = "ai_training", "medium"
            out.append({"topic": topic, "confidence": conf, "heading": heading, "paragraph": line,
                        "quote": make_quote(line, pos), "content_scope": lab["content_scope"],
                        "direction": lab["direction"], "source": src,
                        "licence_strength": licence_strength(line) if topic == "licence" else ""})
    return out


def migrate_unique(con) -> None:
    """UNIQUE(page_id, paragraph) -> UNIQUE(page_id, paragraph, topic): a paragraph may carry two topics."""
    sql = con.execute("SELECT sql FROM sqlite_master WHERE name='clauses'").fetchone()[0]
    if "UNIQUE(page_id, paragraph, topic)" in sql:
        return
    cols = [r[1] for r in con.execute("PRAGMA table_info(clauses)")]
    new_sql = sql.replace("UNIQUE(page_id, paragraph)", "UNIQUE(page_id, paragraph, topic)").replace(
        "CREATE TABLE clauses", "CREATE TABLE clauses_new", 1)
    con.execute("DROP TABLE IF EXISTS clauses_new")
    con.execute(new_sql)
    con.execute(f"INSERT INTO clauses_new ({','.join(cols)}) SELECT {','.join(cols)} FROM clauses")
    n_old = con.execute("SELECT COUNT(*) FROM clauses").fetchone()[0]
    n_new = con.execute("SELECT COUNT(*) FROM clauses_new").fetchone()[0]
    if n_old != n_new:
        con.execute("DROP TABLE clauses_new")
        raise RuntimeError(f"clauses migration: copied {n_new} of {n_old} rows; nothing changed")
    con.execute("DROP TABLE clauses")
    con.execute("ALTER TABLE clauses_new RENAME TO clauses")
    con.commit()


def run() -> None:
    con = connect()
    cols = {r[1] for r in con.execute("PRAGMA table_info(clauses)")}
    for col in NEW_COLS:
        if col not in cols:
            con.execute(f"ALTER TABLE clauses ADD COLUMN {col} {'INTEGER' if col == 'review_visible' else 'TEXT'}")
    migrate_unique(con)
    con.execute("""CREATE TABLE IF NOT EXISTS recall_hits (id INTEGER PRIMARY KEY, site TEXT, doc_type TEXT,
                   url TEXT, page_id INTEGER, quote TEXT, seller_licence INTEGER, matched TEXT)""")
    # only unreviewed machine rows are rebuilt; reviewed rows (confirmed/fixed/rejected) are kept
    con.execute("DELETE FROM clauses WHERE reviewer_status='pending' AND label_source IN ('keyword','recall')")
    con.execute("DELETE FROM recall_hits")
    n = 0
    sites = read_csv(C.SITES_CSV)
    for s in sites:
        for doc, url, page in current_docs(con, s):
            for heading, line in page_lines(page):
                r = classify(line)
                if r:
                    n += insert_clause(con, s, doc, url, page, heading, line, *r)
                    # one paragraph, two facts: a seller-content licence that also mentions AI / opt-out / scraping
                    if r[0] != "licence" and is_content_licence(line):
                        n += insert_clause(con, s, doc, url, page, heading, line, "licence",
                                           "high" if PERPETUAL.search(line) else "medium",
                                           LICENCE.search(line).start(), secondary=True)
    con.commit()
    nr = sum(recall_pass(con, s) for s in sites if not s["url_status"].startswith("skipped"))
    for cid, par in con.execute("SELECT id, paragraph FROM clauses WHERE topic='licence' AND "
                                "(licence_strength IS NULL OR reviewer_status='pending')").fetchall():
        con.execute("UPDATE clauses SET licence_strength=? WHERE id=?", (licence_strength(par or ""), cid))
    con.commit()
    print(f"extract: {n} keyword clause candidates; recall check added/raised {nr} seller-content licence rows")
    for t, c, v in con.execute("SELECT topic, COUNT(*), SUM(review_visible) FROM clauses "
                               "GROUP BY topic ORDER BY 2 DESC"):
        print(f"  {t}: {c} ({v} shown for review)")
