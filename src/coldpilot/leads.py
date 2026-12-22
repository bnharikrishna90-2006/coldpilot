"""Lead CSV validation, deduplication, and hygiene checks (no scraping)."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
ROLE_PREFIXES: Set[str] = {"noreply", "no-reply", "donotreply", "admin", "info", "support", "sales", "billing"}
DISPOSABLE_DOMAINS: Set[str] = {"mailinator.com", "guerrillamail.com", "tempmail.com", "10minutemail.com", "yopmail.com"}


@dataclass
class LeadRecord:
    email: str
    first_name: str
    last_name: str
    company: str
    role: str
    topic: str
    hook: str
    status: str = "valid"  # valid | warning
    warnings: List[str] = field(default_factory=list)


@dataclass
class LeadImportReport:
    total_rows: int
    valid_leads: List[LeadRecord]
    rejected_invalid_email: int = 0
    rejected_duplicate: int = 0
    warning_count: int = 0
    rejected_samples: List[str] = field(default_factory=list)


def validate_email_syntax(email: str) -> bool:
    e = email.strip()
    if not e or len(e) > 254 or ".." in e:
        return False
    return bool(EMAIL_RE.match(e))


def parse_leads_csv(csv_text: str) -> LeadImportReport:
    """Parse user-supplied CSV content (UTF-8 / BOM safe) with strict hygiene checks."""
    cleaned = csv_text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(cleaned))
    seen: Set[str] = set()
    valid: List[LeadRecord] = []
    rejected_invalid = 0
    rejected_dup = 0
    warning_count = 0
    samples: List[str] = []
    total = 0

    for row in reader:
        total += 1
        norm: Dict[str, str] = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        email = norm.get("email", "").lower()
        if not validate_email_syntax(email):
            rejected_invalid += 1
            if len(samples) < 5:
                samples.append(f"invalid email: '{email}'")
            continue
        if email in seen:
            rejected_dup += 1
            continue
        seen.add(email)

        local, domain = email.split("@", 1)
        warnings: List[str] = []
        if local in ROLE_PREFIXES:
            warnings.append("role-based inbox (lower reply rate / bounce risk)")
        if domain in DISPOSABLE_DOMAINS:
            warnings.append("disposable email domain")

        full_name = norm.get("name", "")
        first_name = norm.get("first_name", "") or (full_name.split()[0] if full_name else "")
        last_name = norm.get("last_name", "") or (" ".join(full_name.split()[1:]) if len(full_name.split()) > 1 else "")
        company = norm.get("company", "")
        role = norm.get("role", norm.get("title", ""))
        topic = norm.get("topic", norm.get("department", ""))
        hook = norm.get("hook", norm.get("notes", ""))

        if not first_name:
            warnings.append("missing first_name")
        if not company:
            warnings.append("missing company")
        if not hook:
            warnings.append("missing personalization hook")

        if warnings:
            warning_count += 1
        valid.append(
            LeadRecord(
                email=email,
                first_name=first_name,
                last_name=last_name,
                company=company,
                role=role,
                topic=topic,
                hook=hook,
                status="warning" if warnings else "valid",
                warnings=warnings,
            )
        )

    return LeadImportReport(
        total_rows=total,
        valid_leads=valid,
        rejected_invalid_email=rejected_invalid,
        rejected_duplicate=rejected_dup,
        warning_count=warning_count,
        rejected_samples=samples,
    )
