"""Safety-first outreach delivery engine (dry-run by default, suppression & rate limits)."""

from __future__ import annotations

import hashlib
import os
import smtplib
import time
from dataclasses import asdict, dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

from coldpilot.storage import ColdPilotDB


@dataclass
class SendResult:
    status: str  # dry_run | smtp_sent | blocked_suppressed | blocked_duplicate | blocked_rate_limit | error
    recipient: str
    idempotency_key: str
    detail: str
    eml_path: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def make_idempotency_key(campaign: str, recipient: str, step: int) -> str:
    raw = f"{campaign.strip().lower()}|{recipient.strip().lower()}|{step}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def build_email_message(
    sender_name: str,
    sender_email: str,
    recipient_email: str,
    subject: str,
    body: str,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = f"{sender_name} <{sender_email}>" if sender_name else sender_email
    msg["To"] = recipient_email
    msg["Subject"] = subject
    msg["List-Unsubscribe"] = f"<mailto:{sender_email}?subject=unsubscribe>"
    msg.set_content(body)
    return msg


def export_eml(
    out_dir: str | Path,
    sender_name: str,
    sender_email: str,
    recipient_email: str,
    subject: str,
    body: str,
    filename_prefix: str = "coldpilot",
) -> Path:
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    safe = hashlib.sha256(f"{recipient_email}|{subject}".encode("utf-8")).hexdigest()[:10]
    path = target_dir / f"{filename_prefix}_{safe}.eml"
    msg = build_email_message(sender_name, sender_email, recipient_email, subject, body)
    path.write_bytes(bytes(msg))
    return path


def send_safe(
    db: ColdPilotDB,
    campaign: str,
    recipient_email: str,
    step: int,
    subject: str,
    body: str,
    sender_name: str = "ColdPilot User",
    sender_email: str = "sender@example.com",
    dry_run: bool = True,
    confirm_send: bool = False,
    max_per_hour: Optional[int] = None,
    max_per_day: Optional[int] = None,
    export_dir: Optional[str | Path] = None,
) -> SendResult:
    """Enforce suppression, duplicate idempotency, rate limits, and dry-run default."""
    recipient = recipient_email.strip().lower()
    idem_key = make_idempotency_key(campaign, recipient, step)

    # 1. Suppression check (unconditional)
    if db.is_suppressed(recipient):
        db.log_send(idem_key, campaign, recipient, step, subject, "blocked_suppressed", "recipient on suppression list")
        return SendResult("blocked_suppressed", recipient, idem_key, "Recipient is on the suppression list.")

    # 2. Idempotency check (never send same campaign step twice)
    if db.has_send_key(idem_key):
        return SendResult("blocked_duplicate", recipient, idem_key, "Already sent (idempotency guard).")

    # 3. Rate limits
    limit_hr = max_per_hour if max_per_hour is not None else int(os.getenv("COLDPILOT_MAX_SENDS_PER_HOUR", "20"))
    limit_day = max_per_day if max_per_day is not None else int(os.getenv("COLDPILOT_MAX_SENDS_PER_DAY", "80"))
    now = time.time()
    if not dry_run:
        if db.count_sent_since(now - 3600) >= limit_hr:
            db.log_send(idem_key, campaign, recipient, step, subject, "blocked_rate_limit", f"exceeded {limit_hr}/hour")
            return SendResult("blocked_rate_limit", recipient, idem_key, f"Hourly rate limit reached ({limit_hr}/hr).")
        if db.count_sent_since(now - 86400) >= limit_day:
            db.log_send(idem_key, campaign, recipient, step, subject, "blocked_rate_limit", f"exceeded {limit_day}/day")
            return SendResult("blocked_rate_limit", recipient, idem_key, f"Daily rate limit reached ({limit_day}/day).")

    eml_path: Optional[str] = None
    if export_dir is not None:
        eml_path = str(export_eml(export_dir, sender_name, sender_email, recipient, subject, body))

    # 4. Dry-run preview mode (DEFAULT)
    if dry_run or not confirm_send:
        detail = "Dry-run preview logged (pass dry_run=False and confirm_send=True to send via SMTP)."
        db.log_send(idem_key, campaign, recipient, step, subject, "dry_run", detail)
        return SendResult("dry_run", recipient, idem_key, detail, eml_path=eml_path)

    # 5. Explicit SMTP transmission over STARTTLS
    host = os.getenv("SMTP_HOST", "")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USERNAME", "")
    pw = os.getenv("SMTP_PASSWORD", "")
    use_tls = os.getenv("SMTP_USE_TLS", "true").lower() != "false"
    if not host:
        return SendResult("error", recipient, idem_key, "SMTP_HOST is not configured.")

    msg = build_email_message(sender_name, sender_email, recipient, subject, body)
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if use_tls:
                smtp.starttls()
            if user and pw:
                smtp.login(user, pw)
            smtp.send_message(msg)
        db.log_send(idem_key, campaign, recipient, step, subject, "smtp_sent", f"sent via {host}:{port}")
        return SendResult("smtp_sent", recipient, idem_key, f"Delivered to SMTP relay {host}:{port}.", eml_path=eml_path)
    except Exception as exc:
        db.log_send(idem_key, campaign, recipient, step, subject, "error", str(exc))
        return SendResult("error", recipient, idem_key, f"SMTP error: {exc}", eml_path=eml_path)
