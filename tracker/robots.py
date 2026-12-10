"""Record AI-crawler rules from each site's robots.txt."""
from __future__ import annotations

import json
import sqlite3
from urllib.parse import urlsplit

from . import config as C
from .db import now

AI_BOTS = ["GPTBot", "ChatGPT-User", "OAI-SearchBot", "CCBot", "Google-Extended", "ClaudeBot",
           "Claude-Web", "anthropic-ai", "Claude-SearchBot", "PerplexityBot", "Bytespider",
           "Applebot-Extended", "Meta-ExternalAgent", "FacebookBot", "Amazonbot", "cohere-ai",
           "Diffbot", "Omgilibot", "ImagesiftBot", "Timpibot", "AI2Bot", "YouBot"]


def parse_groups(text: str) -> list[tuple[list[str], list[tuple[str, str]]]]:
    groups, agents, rules, last_was_rule = [], [], [], False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if last_was_rule:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(v.lower())
            last_was_rule = False
        elif k in ("allow", "disallow"):
            rules.append((k, v))
            last_was_rule = True
    if agents:
        groups.append((agents, rules))
    return groups


def ai_rules(text: str) -> dict[str, str]:
    groups = parse_groups(text)
    out = {}
    for bot in AI_BOTS:
        rules = [r for agents, rs in groups if bot.lower() in agents for r in rs]
        if not any(bot.lower() in agents for agents, _ in groups):
            continue
        dis = [v for k, v in rules if k == "disallow" and v]
        if "/" in dis and not any(k == "allow" and v == "/" for k, v in rules):
            out[bot] = "blocked"
        elif dis:
            out[bot] = f"partial ({len(dis)} paths)"
        else:
            out[bot] = "allowed (listed, no disallow)"
    return out


async def record_robots(f, con: sqlite3.Connection, site: dict) -> None:
    base = site.get("home_final_url") or site["home_url"]
    u = urlsplit(base)
    url = f"{u.scheme}://{u.netloc}/robots.txt"
    row = await f.fetch_page(site["site"], "robots", url, stage="robots", check_robots=False)
    rules, summary = {}, ""
    if row["ok"] and "html" not in (row["content_type"] or ""):
        text = (C.ROOT / row["raw_path"]).read_text(encoding="utf-8", errors="replace")
        rules = ai_rules(text)
        blocked = [b for b, s in rules.items() if s == "blocked"]
        summary = (f"blocks {len(blocked)} AI bots: {', '.join(blocked)}" if blocked
                   else ("AI bots listed but not fully blocked" if rules else "no AI-bot rules"))
    else:
        summary = f"robots.txt not available ({row['error'] or row['content_type']})"
    con.execute("INSERT OR REPLACE INTO robots VALUES (?,?,?,?,?,?,?,?)",
                (site["site"], url, now(), row["http_status"], row["method"], row["raw_path"],
                 json.dumps(rules), summary))
    con.commit()
