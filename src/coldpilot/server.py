"""Zero-dependency HTTP REST API & static Web Studio server (stdlib ThreadingHTTPServer)."""

from __future__ import annotations

import json
import mimetypes
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib.parse import parse_qs, urlparse

from coldpilot import __version__
from coldpilot.auditor import audit_email, rank_subject_variants
from coldpilot.dns_audit import check_domain_deliverability
from coldpilot.generator import generate_sequence
from coldpilot.leads import parse_leads_csv
from coldpilot.replies import classify_reply
from coldpilot.sender import send_safe
from coldpilot.storage import ColdPilotDB
from coldpilot.templates import list_playbooks


STATIC_DIR = Path(__file__).resolve().parent / "web" / "static"


def load_demo_data(db: ColdPilotDB) -> Dict[str, Any]:
    """Populate SQLite with realistic clearly-labeled demo contacts & sequences."""
    sample_leads = [
        ("maya.patel@example-corp.io", "Maya", "Patel", "ExampleCorp", "ML Platform", "model quantization", "your inference latency post"),
        ("alex.kim@research-lab.org", "Alex", "Kim", "OpenResearch Lab", "Research Scientist", "multi-agent routing", "your recent workshop paper"),
        ("priya.nair@devtools.dev", "Priya", "Nair", "DevTools Inc", "Engineering Manager", "CI reliability", "the open-source flake detector"),
        ("info@example-corp.io", "", "", "ExampleCorp", "", "general", ""),
    ]
    for email, fn, ln, co, role, topic, hook in sample_leads:
        warnings = []
        status = "valid"
        if email.startswith("info@"):
            warnings = ["role-based inbox (lower reply rate / bounce risk)", "missing first_name", "missing personalization hook"]
            status = "warning"
        db.upsert_lead(email, fn, ln, co, role, topic, hook, status=status, warnings=warnings)

    seq = generate_sequence(
        recipient_name="Maya Patel",
        company="ExampleCorp",
        role="ML Engineering",
        topic="model quantization",
        personalization_hook="your inference latency post",
        sender_name="B N Harikrishna",
        sender_link="https://github.com/bnharikrishna90-2006",
        playbook_id="internship_outreach",
        tone="technical",
        provider="offline",
    )
    for st in seq.steps:
        db.save_draft(
            campaign="demo_summer_2027",
            recipient_email="maya.patel@example-corp.io",
            step=st.step,
            day_offset=st.day_offset,
            subject=st.subject,
            body=st.body,
            audit_score=st.audit["total_score"],
            audit_grade=st.audit["grade"],
            provider_used=seq.provider_used,
        )

    demo_reply = "Thanks! This looks interesting — happy to connect next week. Can you send over your GitHub?"
    cls = classify_reply(demo_reply)
    db.record_reply("maya.patel@example-corp.io", demo_reply, cls.intent, cls.confidence, cls.auto_suppress)
    return db.analytics_summary()


def create_handler(db: ColdPilotDB):
    class ColdPilotHandler(BaseHTTPRequestHandler):
        server_version = f"ColdPilot/{__version__}"

        def log_message(self, format: str, *args: Any) -> None:
            return  # Keep stdout crisp unless debugging

        def _send_json(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            if length > 2_000_000:
                raise ValueError("Request body exceeds 2 MB limit.")
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object.")
            return data

        def _serve_static(self, rel_path: str) -> None:
            safe_rel = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
            if ".." in safe_rel or safe_rel.startswith("/"):
                self._send_json(400, {"error": "Invalid path"})
                return
            full = (STATIC_DIR / safe_rel).resolve()
            if not str(full).startswith(str(STATIC_DIR.resolve())) or not full.is_file():
                self._send_json(404, {"error": "Not found"})
                return
            mime, _ = mimetypes.guess_type(str(full))
            content = full.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                if path == "/api/health":
                    self._send_json(200, {"status": "ok", "version": __version__})
                elif path == "/api/playbooks":
                    self._send_json(200, {"playbooks": list_playbooks()})
                elif path == "/api/analytics":
                    self._send_json(200, db.analytics_summary())
                elif path == "/api/leads":
                    self._send_json(200, {"leads": db.list_leads()})
                elif path == "/api/suppression":
                    self._send_json(200, {"suppression": db.list_suppression()})
                elif path == "/api/drafts":
                    self._send_json(200, {"drafts": db.list_drafts()})
                elif path == "/api/dns-check":
                    domain = (qs.get("domain") or [""])[0]
                    selector = (qs.get("selector") or ["default"])[0]
                    live = (qs.get("live") or ["true"])[0].lower() != "false"
                    self._send_json(200, check_domain_deliverability(domain, dkim_selector=selector, live_lookup=live).to_dict())
                else:
                    self._serve_static(path)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            try:
                body = self._read_json()
                if path == "/api/audit":
                    rep = audit_email(
                        subject=str(body.get("subject", "")),
                        body=str(body.get("body", "")),
                        recipient_name=body.get("recipient_name"),
                        company=body.get("company"),
                        personalization_hook=body.get("personalization_hook"),
                        sender_name=body.get("sender_name"),
                        require_postal_note=bool(body.get("require_postal_note", False)),
                    )
                    self._send_json(200, rep.to_dict())
                elif path == "/api/rank-subjects":
                    subjects = [str(s) for s in body.get("subjects", []) if str(s).strip()]
                    ranked = rank_subject_variants(
                        subjects,
                        str(body.get("body", "")),
                        recipient_name=body.get("recipient_name"),
                        company=body.get("company"),
                        personalization_hook=body.get("personalization_hook"),
                    )
                    self._send_json(200, {"ranked": ranked})
                elif path == "/api/generate":
                    bundle = generate_sequence(
                        recipient_name=str(body.get("recipient_name", "Alex")),
                        company=str(body.get("company", "Acme Corp")),
                        role=str(body.get("role", "Software Engineering")),
                        topic=str(body.get("topic", "reliability")),
                        personalization_hook=str(body.get("personalization_hook", "")),
                        value_proposition=str(body.get("value_proposition", "")),
                        proof_point=str(body.get("proof_point", "")),
                        sender_name=str(body.get("sender_name", "B N Harikrishna")),
                        sender_link=str(body.get("sender_link", "https://github.com/bnharikrishna90-2006")),
                        playbook_id=str(body.get("playbook_id", "internship_outreach")),
                        tone=str(body.get("tone", "concise")),
                        provider=str(body.get("provider", "offline")),
                    )
                    if body.get("save_drafts", False):
                        recipient_email = str(body.get("recipient_email", "preview@example.com"))
                        campaign = str(body.get("campaign", "studio_campaign"))
                        for st in bundle.steps:
                            db.save_draft(
                                campaign=campaign,
                                recipient_email=recipient_email,
                                step=st.step,
                                day_offset=st.day_offset,
                                subject=st.subject,
                                body=st.body,
                                audit_score=st.audit["total_score"],
                                audit_grade=st.audit["grade"],
                                provider_used=bundle.provider_used,
                            )
                    self._send_json(200, bundle.to_dict())
                elif path == "/api/leads/import":
                    csv_text = str(body.get("csv", ""))
                    rep = parse_leads_csv(csv_text)
                    for ld in rep.valid_leads:
                        db.upsert_lead(
                            ld.email,
                            ld.first_name,
                            ld.last_name,
                            ld.company,
                            ld.role,
                            ld.topic,
                            ld.hook,
                            status=ld.status,
                            warnings=ld.warnings,
                        )
                    self._send_json(
                        200,
                        {
                            "total_rows": rep.total_rows,
                            "imported": len(rep.valid_leads),
                            "rejected_invalid_email": rep.rejected_invalid_email,
                            "rejected_duplicate": rep.rejected_duplicate,
                            "warning_count": rep.warning_count,
                            "rejected_samples": rep.rejected_samples,
                        },
                    )
                elif path == "/api/suppression":
                    email = str(body.get("email", "")).strip()
                    reason = str(body.get("reason", "manual"))
                    if not email or "@" not in email:
                        self._send_json(400, {"error": "Valid email required."})
                        return
                    db.suppress(email, reason=reason)
                    self._send_json(200, {"suppressed": email.lower(), "reason": reason})
                elif path == "/api/classify-reply":
                    text = str(body.get("text", ""))
                    sender_email = str(body.get("sender_email", "")).strip()
                    cls = classify_reply(text)
                    if sender_email and body.get("record", True):
                        db.record_reply(sender_email, text, cls.intent, cls.confidence, cls.auto_suppress)
                    self._send_json(200, cls.to_dict())
                elif path == "/api/send-preview":
                    res = send_safe(
                        db=db,
                        campaign=str(body.get("campaign", "studio_preview")),
                        recipient_email=str(body.get("recipient_email", "")),
                        step=int(body.get("step", 1)),
                        subject=str(body.get("subject", "")),
                        body=str(body.get("body", "")),
                        sender_name=str(body.get("sender_name", "ColdPilot User")),
                        sender_email=str(body.get("sender_email", "sender@example.com")),
                        dry_run=True,
                        confirm_send=False,
                    )
                    self._send_json(200, res.to_dict())
                elif path == "/api/demo/load":
                    summary = load_demo_data(db)
                    self._send_json(200, {"status": "loaded", "analytics": summary})
                else:
                    self._send_json(404, {"error": f"Unknown API endpoint: {path}"})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": str(exc), "trace": traceback.format_exc(limit=2)})

    return ColdPilotHandler


def make_server(host: str = "127.0.0.1", port: int = 8765, db_path: str = "coldpilot.db") -> Tuple[ThreadingHTTPServer, ColdPilotDB]:
    db = ColdPilotDB(db_path)
    srv = ThreadingHTTPServer((host, port), create_handler(db))
    return srv, db


def serve(host: str = "127.0.0.1", port: int = 8765, db_path: str = "coldpilot.db") -> None:
    srv, db = make_server(host=host, port=port, db_path=db_path)
    print(f"ColdPilot Studio v{__version__} running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down ColdPilot...")
    finally:
        srv.server_close()
        db.close()
