"""Tests for SQLite store, safety-first sender guards, CLI, and live HTTP REST API."""

from __future__ import annotations

import io
import json
from pathlib import Path

from coldpilot.cli import main as cli_main
from coldpilot.sender import send_safe
from coldpilot.server import create_handler
from coldpilot.storage import ColdPilotDB


def test_sender_enforces_suppression_idempotency_and_dry_run(tmp_path: Path) -> None:
    db = ColdPilotDB(tmp_path / "test.db")
    db.suppress("blocked@example.com", "unsubscribed")

    r_blk = send_safe(db, "camp1", "blocked@example.com", 1, "Hi", "Body", dry_run=True)
    assert r_blk.status == "blocked_suppressed"

    r_dry = send_safe(db, "camp1", "ok@example.com", 1, "Hi", "Body", dry_run=True, export_dir=tmp_path / "eml")
    assert r_dry.status == "dry_run"
    assert r_dry.eml_path is not None and Path(r_dry.eml_path).exists()

    # Simulate prior real send and confirm idempotency blocks duplicate
    db.log_send(r_dry.idempotency_key, "camp1", "ok@example.com", 1, "Hi", "smtp_sent", "simulated")
    r_dup = send_safe(db, "camp1", "ok@example.com", 1, "Hi", "Body", dry_run=False, confirm_send=True)
    assert r_dup.status == "blocked_duplicate"
    db.close()


def test_reply_auto_suppression_persists_in_db(tmp_path: Path) -> None:
    db = ColdPilotDB(tmp_path / "r.db")
    db.record_reply("user@example.com", "Please unsubscribe me.", "unsubscribe", 0.9, True)
    assert db.is_suppressed("user@example.com")
    summary = db.analytics_summary()
    assert summary["suppressed_total"] == 1
    assert summary["reply_intents"]["unsubscribe"] == 1
    db.close()


def _dispatch(handler_cls, method: str, path: str, body: dict | None = None) -> tuple[int, bytes]:
    raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
    req = (
        f"{method} {path} HTTP/1.1\r\n"
        f"Host: localhost\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(raw_body)}\r\n"
        f"\r\n"
    ).encode("utf-8") + raw_body

    class FakeSock:
        def __init__(self, data: bytes) -> None:
            self._r = io.BytesIO(data)
            self._w = io.BytesIO()

        def makefile(self, mode: str, *args, **kwargs):
            return self._r if "r" in mode else self._w

        def sendall(self, data: bytes) -> None:
            self._w.write(data)

        def close(self) -> None:
            return None

    sock = FakeSock(req)
    handler_cls(sock, ("127.0.0.1", 0), None)
    raw_resp = sock._w.getvalue()
    head, _, payload = raw_resp.partition(b"\r\n\r\n")
    status_code = int(head.splitlines()[0].split()[1])
    return status_code, payload


def test_http_api_roundtrip(tmp_path: Path) -> None:
    db = ColdPilotDB(tmp_path / "api.db")
    handler_cls = create_handler(db)
    try:
        code, raw = _dispatch(handler_cls, "GET", "/api/health")
        assert code == 200 and json.loads(raw.decode())["status"] == "ok"

        code, raw = _dispatch(handler_cls, "GET", "/")
        assert code == 200 and b"ColdPilot" in raw

        code, raw = _dispatch(
            handler_cls,
            "POST",
            "/api/generate",
            {
                "recipient_name": "Alex",
                "company": "Acme",
                "topic": "reliability",
                "personalization_hook": "your SRE post",
                "save_drafts": True,
            },
        )
        assert code == 200 and len(json.loads(raw.decode())["steps"]) == 3

        code, raw = _dispatch(handler_cls, "GET", "/api/analytics")
        assert code == 200 and json.loads(raw.decode())["drafts_total"] == 3
    finally:
        db.close()


def test_cli_demo_exits_zero() -> None:
    assert cli_main(["demo"]) == 0
