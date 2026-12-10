"""python -m tracker <check-env|seed|collect|slice|extract|recall|report|pilot|review|ingest-manual|wayback-current> [--sites a,b] [--force]"""
from __future__ import annotations

import argparse
import asyncio
import sys

from . import config as C


def check_env() -> None:
    print(f".env file: {'found' if C.ENV_PATH.exists() else 'MISSING'} ({C.ENV_PATH.name})")
    for name, status, length in C.env_status():
        print(f"  {name:<20} {status:<8} length={length}")
    if not C.LLM_ENABLED:
        print("  LLM label suggestions: off (keyword flags only)")


def main() -> None:
    ap = argparse.ArgumentParser(prog="tracker")
    ap.add_argument("cmd", choices=["check-env", "seed", "collect", "reclean", "slice", "extract", "recall", "report",
                                    "pilot", "review", "ingest-manual", "wayback-current", "wayback",
                                    "wayback-report", "publish", "recheck", "verify-diffs"])
    ap.add_argument("--no-narrow", action="store_true", help="verify-diffs: offline only, no extra Wayback fetches")
    ap.add_argument("--preview", action="store_true", help="publish: include unreviewed rows (DRAFT)")
    ap.add_argument("--port", type=int, default=8765, help="review: local port")
    ap.add_argument("--no-browser", action="store_true", help="review: do not open a browser tab")
    ap.add_argument("args", nargs="*", help="ingest-manual: <site> <type> <url> <file.txt>")
    ap.add_argument("--sites", help="comma-separated site names (default: all)")
    ap.add_argument("--batch", help="run only sites with this batch number (pilot_sites.csv)")
    ap.add_argument("--all-checked", action="store_true", help="recheck: terms + seller of every checked site, Etsy first")
    ap.add_argument("--force", action="store_true", help="re-fetch even if cached")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "check-env":
        return check_env()
    if a.cmd == "ingest-manual":
        if len(a.args) != 4:
            ap.error("usage: ingest-manual <site> <type> <url> <file.txt>")
        from . import manual
        return manual.ingest(*a.args)
    if a.cmd == "publish":
        from . import publish
        return publish.run(a.preview)
    if a.cmd == "wayback-report":
        from . import history_report
        return history_report.run()
    if a.cmd in ("wayback", "recheck"):
        C.require_fetch_env()
        only = {s.strip().lower() for s in a.sites.split(",")} if a.sites else None
        if a.cmd == "wayback":
            from . import history
            return history.run(only)
        from . import recheck
        if a.all_checked:
            return recheck.run_checked()
        return recheck.run(only)
    if a.cmd == "verify-diffs":
        from . import verified
        return verified.run(narrow=not a.no_narrow)
    if a.cmd == "reclean":
        from . import reclean
        return reclean.run()
    if a.cmd == "slice":
        from . import slices
        slices.run()
        return
    if a.cmd == "recall":
        from . import recall
        return recall.run()
    if a.cmd == "review":
        from . import review
        return review.run(a.port, not a.no_browser)
    if a.cmd == "wayback-current":
        C.require_fetch_env()
        from . import wayback
        wayback.run()
        return
    only = {s.strip().lower() for s in a.sites.split(",")} if a.sites else None
    if a.batch is not None:
        from .csvio import read_csv
        only = {r["site"].lower() for r in read_csv(C.PILOT_CSV) if r.get("batch") == a.batch}
    if a.cmd in ("seed", "collect", "pilot"):
        C.require_fetch_env()       # stops here, naming the missing variable(s)

    from . import collect, diff, extract, report, seed
    if a.cmd in ("seed", "pilot"):
        asyncio.run(seed.run(only))
    if a.cmd in ("collect", "pilot"):
        asyncio.run(collect.run(only, a.force))
    if a.cmd in ("extract", "pilot"):
        from . import slices
        slices.run()
        extract.run()
    if a.cmd in ("report", "pilot"):
        report.run(diff.run() if a.batch in (None, "0") else [], only,
                   "Pilot" if a.batch in (None, "0") else f"Batch {a.batch}")


if __name__ == "__main__":
    main()
