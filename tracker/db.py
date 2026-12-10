"""SQLite schema and small helpers."""
from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone

from .config import DB_PATH, FAILURES_CSV

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY,
    site TEXT NOT NULL,
    doc_type TEXT NOT NULL,          -- home/terms/seller/privacy/hub/robots
    url TEXT NOT NULL,
    final_url TEXT,
    source TEXT NOT NULL DEFAULT 'live',   -- live / wayback
    snapshot_ts TEXT,
    fetched_at TEXT NOT NULL,
    http_status INTEGER,
    content_type TEXT,
    content_hash TEXT,
    method TEXT,                     -- plain / proxy / render
    raw_path TEXT,
    text_path TEXT,
    text_len INTEGER,
    ok INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE INDEX IF NOT EXISTS pages_url ON pages(url, source, snapshot_ts);

CREATE TABLE IF NOT EXISTS robots (
    site TEXT PRIMARY KEY,
    url TEXT,
    fetched_at TEXT,
    http_status INTEGER,
    method TEXT,
    raw_path TEXT,
    ai_rules TEXT,                   -- JSON {bot: summary}
    ai_summary TEXT
);

CREATE TABLE IF NOT EXISTS clauses (
    id INTEGER PRIMARY KEY,
    site TEXT NOT NULL,
    page_id INTEGER NOT NULL REFERENCES pages(id),
    doc_type TEXT,
    quote TEXT NOT NULL,
    paragraph TEXT,
    section_heading TEXT,
    keywords TEXT,
    ai_related INTEGER,
    label TEXT,
    label_reason TEXT,
    label_source TEXT,               -- keyword / llm / human
    reviewer_status TEXT NOT NULL DEFAULT 'pending',
    notes TEXT,
    UNIQUE(page_id, paragraph)
);

CREATE TABLE IF NOT EXISTS changes (
    id INTEGER PRIMARY KEY,
    site TEXT, doc_type TEXT, url TEXT,
    old_page_id INTEGER, new_page_id INTEGER,
    old_hash TEXT, new_hash TEXT,
    detected_at TEXT, diff_path TEXT
);
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


FAIL_COLS = ["at", "site", "doc_type", "url", "stage", "http_status", "method", "reason"]


def log_failure(site, doc_type, url, stage, http_status, method, reason) -> None:
    from .csvio import append_row
    append_row(FAILURES_CSV, FAIL_COLS, [now(), site, doc_type, url, stage, http_status or "", method or "", reason])
