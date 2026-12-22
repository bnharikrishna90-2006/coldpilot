"""SQLite persistence layer (WAL mode) for leads, suppression, drafts, send logs, and replies."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    email TEXT PRIMARY KEY,
    first_name TEXT DEFAULT '',
    last_name TEXT DEFAULT '',
    company TEXT DEFAULT '',
    role TEXT DEFAULT '',
    topic TEXT DEFAULT '',
    hook TEXT DEFAULT '',
    status TEXT DEFAULT 'valid',
    warnings_json TEXT DEFAULT '[]',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS suppression (
    email TEXT PRIMARY KEY,
    reason TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign TEXT NOT NULL,
    recipient_email TEXT NOT NULL,
    step INTEGER NOT NULL,
    day_offset INTEGER NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    audit_score REAL NOT NULL,
    audit_grade TEXT NOT NULL,
    provider_used TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS send_log (
    idempotency_key TEXT PRIMARY KEY,
    campaign TEXT NOT NULL,
    recipient_email TEXT NOT NULL,
    step INTEGER NOT NULL,
    subject TEXT NOT NULL,
    mode TEXT NOT NULL,       -- dry_run | smtp_sent | blocked_suppressed | blocked_rate_limit
    detail TEXT DEFAULT '',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_email TEXT NOT NULL,
    body TEXT NOT NULL,
    intent TEXT NOT NULL,
    confidence REAL NOT NULL,
    auto_suppressed INTEGER NOT NULL,
    created_at REAL NOT NULL
);
"""


class ColdPilotDB:
    """Thread-safe lightweight SQLite repository for ColdPilot state."""

    def __init__(self, db_path: str | Path = "coldpilot.db") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def upsert_lead(
        self,
        email: str,
        first_name: str = "",
        last_name: str = "",
        company: str = "",
        role: str = "",
        topic: str = "",
        hook: str = "",
        status: str = "valid",
        warnings: Optional[List[str]] = None,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO leads (email, first_name, last_name, company, role, topic, hook, status, warnings_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                first_name=excluded.first_name,
                last_name=excluded.last_name,
                company=excluded.company,
                role=excluded.role,
                topic=excluded.topic,
                hook=excluded.hook,
                status=excluded.status,
                warnings_json=excluded.warnings_json
            """,
            (
                email.strip().lower(),
                first_name,
                last_name,
                company,
                role,
                topic,
                hook,
                status,
                json.dumps(warnings or []),
                time.time(),
            ),
        )
        self._conn.commit()

    def list_leads(self) -> List[Dict[str, Any]]:
        sup = {r["email"] for r in self._conn.execute("SELECT email FROM suppression").fetchall()}
        rows = self._conn.execute("SELECT * FROM leads ORDER BY created_at DESC").fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["warnings"] = json.loads(item.pop("warnings_json", "[]"))
            item["suppressed"] = item["email"] in sup
            out.append(item)
        return out

    def suppress(self, email: str, reason: str = "manual") -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO suppression (email, reason, created_at) VALUES (?, ?, ?)",
            (email.strip().lower(), reason, time.time()),
        )
        self._conn.commit()

    def is_suppressed(self, email: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM suppression WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
        return row is not None

    def list_suppression(self) -> List[Dict[str, Any]]:
        return [dict(r) for r in self._conn.execute("SELECT * FROM suppression ORDER BY created_at DESC").fetchall()]

    def save_draft(
        self,
        campaign: str,
        recipient_email: str,
        step: int,
        day_offset: int,
        subject: str,
        body: str,
        audit_score: float,
        audit_grade: str,
        provider_used: str,
    ) -> int:
        cur = self._conn.execute(
            """
            INSERT INTO drafts (campaign, recipient_email, step, day_offset, subject, body, audit_score, audit_grade, provider_used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                campaign,
                recipient_email.strip().lower(),
                step,
                day_offset,
                subject,
                body,
                audit_score,
                audit_grade,
                provider_used,
                time.time(),
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def list_drafts(self, limit: int = 50) -> List[Dict[str, Any]]:
        return [
            dict(r)
            for r in self._conn.execute(
                "SELECT * FROM drafts ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        ]

    def has_send_key(self, key: str) -> bool:
        return self._conn.execute("SELECT 1 FROM send_log WHERE idempotency_key = ? AND mode = 'smtp_sent'", (key,)).fetchone() is not None

    def count_sent_since(self, since_ts: float) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS c FROM send_log WHERE mode = 'smtp_sent' AND created_at >= ?", (since_ts,)
        ).fetchone()
        return int(row["c"]) if row else 0

    def log_send(
        self,
        idempotency_key: str,
        campaign: str,
        recipient_email: str,
        step: int,
        subject: str,
        mode: str,
        detail: str = "",
    ) -> None:
        self._conn.execute(
            """
            INSERT OR REPLACE INTO send_log (idempotency_key, campaign, recipient_email, step, subject, mode, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (idempotency_key, campaign, recipient_email.strip().lower(), step, subject, mode, detail, time.time()),
        )
        self._conn.commit()

    def record_reply(
        self,
        sender_email: str,
        body: str,
        intent: str,
        confidence: float,
        auto_suppressed: bool,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO replies (sender_email, body, intent, confidence, auto_suppressed, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (sender_email.strip().lower(), body, intent, confidence, int(auto_suppressed), time.time()),
        )
        if auto_suppressed:
            self.suppress(sender_email, reason=f"auto_reply_{intent}")
        self._conn.commit()

    def analytics_summary(self) -> Dict[str, Any]:
        n_leads = self._conn.execute("SELECT COUNT(*) AS c FROM leads").fetchone()["c"]
        n_sup = self._conn.execute("SELECT COUNT(*) AS c FROM suppression").fetchone()["c"]
        n_drafts = self._conn.execute("SELECT COUNT(*) AS c FROM drafts").fetchone()["c"]
        avg_score = self._conn.execute("SELECT AVG(audit_score) AS a FROM drafts").fetchone()["a"]
        send_counts = {
            r["mode"]: r["c"]
            for r in self._conn.execute("SELECT mode, COUNT(*) AS c FROM send_log GROUP BY mode").fetchall()
        }
        intent_counts = {
            r["intent"]: r["c"]
            for r in self._conn.execute("SELECT intent, COUNT(*) AS c FROM replies GROUP BY intent").fetchall()
        }
        return {
            "leads_total": int(n_leads),
            "suppressed_total": int(n_sup),
            "drafts_total": int(n_drafts),
            "avg_audit_score": round(float(avg_score), 1) if avg_score is not None else 0.0,
            "send_log_counts": send_counts,
            "reply_intents": intent_counts,
        }
