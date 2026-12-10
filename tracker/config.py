"""Settings. Secrets are read ONLY from the project's .env file (never from the system /
terminal environment) and are never printed, logged or stored.
"""
from __future__ import annotations

from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
ENV_VARS = ("SCRAPEOPS_API_KEY", "ANTHROPIC_API_KEY", "USER_AGENT_CONTACT")

# dotenv_values reads the file only; os.environ is never consulted, so the file always wins
# and nothing leaks in from the terminal.
_ENV = {k: (v or "").strip() for k, v in dotenv_values(ENV_PATH).items()} if ENV_PATH.exists() else {}

SCRAPEOPS_API_KEY = _ENV.get("SCRAPEOPS_API_KEY", "")
ANTHROPIC_API_KEY = _ENV.get("ANTHROPIC_API_KEY", "")
USER_AGENT_CONTACT = _ENV.get("USER_AGENT_CONTACT", "")
LLM_ENABLED = bool(ANTHROPIC_API_KEY)

DATA = ROOT / "data"
RAW = DATA / "raw"
DB_PATH = DATA / "tracker.db"
PILOT_CSV = DATA / "pilot_sites.csv"
SITES_CSV = DATA / "sites.csv"
LINKS_CSV = DATA / "link_candidates.csv"
FAILURES_CSV = DATA / "failures.csv"
RENDER_LOG = DATA / "render_log.csv"
REVIEW_DIR = ROOT / "review"
OUT_DIR = ROOT / "out"

SCRAPEOPS_ENDPOINT = "https://proxy.scrapeops.io/v1/"
UA_TOKEN = "FinePrintIndexBot"
USER_AGENT = f"{UA_TOKEN}/1.0 (research; +{USER_AGENT_CONTACT})"

GLOBAL_CONCURRENCY = 200        # ScrapeOps plan limit
PER_HOST_INTERVAL = 2.0         # seconds between requests to one target host
PLAIN_TIMEOUT = 30.0
PROXY_TIMEOUT = 120.0
PROXY_RETRIES = 2
MIN_LEGAL_TEXT = 1500           # cleaned-text chars; below this a legal page is "thin (JS-only?)"

# JS rendering (paid): only for sites the user approved, each pool with its own hard cap.
# main: VGen + Mercari (20). extra: Printful + Wix (4, shared; the 4th = Printful privacy only,
# approved 2026-12-08). Ask the user before adding more. No click scripting (js_scenario).
# Vinted: main pool, at most 2 requests (terms + privacy), approved 2026-12-08 round 5.
RENDER_POOLS = {"VGen": "main", "Mercari": "main", "Vinted": "main", "Printful": "extra", "Wix": "extra"}
RENDER_SITE_CAPS = {"Vinted": 2}
RENDER_CAPS = {"main": 20, "extra": 4}
RENDER_SITES = set(RENDER_POOLS)
RENDER_CAP = sum(RENDER_CAPS.values())   # total budget (24)

DOC_TYPES = ("terms", "seller", "privacy")


class EnvError(SystemExit):
    pass


def require_fetch_env() -> None:
    """Stop before any network fetch if a required variable is missing. Never prints values."""
    if not ENV_PATH.exists():
        raise EnvError(f"STOP: {ENV_PATH.name} not found in project root. Create it (see .env.example).")
    missing = [k for k in ("SCRAPEOPS_API_KEY", "USER_AGENT_CONTACT") if not _ENV.get(k)]
    if missing:
        raise EnvError("STOP: required variable(s) empty or missing in .env: " + ", ".join(missing)
                       + ". Fill them in .env (USER_AGENT_CONTACT is required: no fetching without it).")


def env_status() -> list[tuple[str, str, int]]:
    return [(k, "set" if _ENV.get(k) else "missing", len(_ENV.get(k, ""))) for k in ENV_VARS]


def scrub(text: str) -> str:
    """Remove secrets from any string before it is logged or stored."""
    for secret in (SCRAPEOPS_API_KEY, ANTHROPIC_API_KEY):
        if secret and text:
            text = text.replace(secret, "***")
    return text
