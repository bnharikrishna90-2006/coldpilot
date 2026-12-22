"""Domain deliverability checker for SPF, DMARC, and DKIM TXT records."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?)+$")


@dataclass
class DNSCheckResult:
    domain: str
    status: str  # "ok" | "needs_attention" | "offline_or_unavailable" | "invalid_domain"
    spf_record: Optional[str] = None
    dmarc_record: Optional[str] = None
    dkim_checked_selector: Optional[str] = None
    dkim_present: Optional[bool] = None
    checks: Dict[str, str] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _dig_txt(name: str, timeout: float = 4.0) -> Optional[List[str]]:
    dig = shutil.which("dig")
    if not dig:
        return None
    try:
        proc = subprocess.run(
            [dig, "+short", "+time=2", "+tries=1", "TXT", name],
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        if proc.returncode != 0:
            return None
        lines = [line.strip().strip('"').replace('" "', "") for line in proc.stdout.splitlines() if line.strip()]
        return lines
    except Exception:
        return None


def check_domain_deliverability(domain: str, dkim_selector: str = "default", live_lookup: bool = True) -> DNSCheckResult:
    """Validate domain syntax and optionally inspect SPF/DMARC/DKIM TXT records."""
    clean = domain.strip().lower().rstrip(".")
    if not DOMAIN_RE.match(clean):
        return DNSCheckResult(
            domain=clean,
            status="invalid_domain",
            recommendations=["Enter a valid domain name such as 'example.com'."],
        )

    if not live_lookup:
        return DNSCheckResult(
            domain=clean,
            status="offline_or_unavailable",
            checks={"spf": "not_checked_offline", "dmarc": "not_checked_offline", "dkim": "not_checked_offline"},
            recommendations=[
                "Run with live DNS lookup enabled on an internet-connected host to inspect SPF, DMARC, and DKIM.",
                f"Expected SPF TXT on {clean}: v=spf1 include:<provider> ~all",
                f"Expected DMARC TXT on _dmarc.{clean}: v=DMARC1; p=quarantine; rua=mailto:dmarc@{clean}",
            ],
        )

    root_txt = _dig_txt(clean)
    dmarc_txt = _dig_txt(f"_dmarc.{clean}")
    dkim_txt = _dig_txt(f"{dkim_selector}._domainkey.{clean}")

    if root_txt is None and dmarc_txt is None:
        return DNSCheckResult(
            domain=clean,
            status="offline_or_unavailable",
            checks={"spf": "lookup_unavailable", "dmarc": "lookup_unavailable", "dkim": "lookup_unavailable"},
            recommendations=[
                "DNS lookup tool ('dig') unavailable or network restricted. Verify manually before sending campaigns.",
                f"Recommended SPF: v=spf1 include:<your-mail-provider> ~all on {clean}",
                f"Recommended DMARC: v=DMARC1; p=quarantine; rua=mailto:dmarc@{clean} on _dmarc.{clean}",
            ],
        )

    spf = next((r for r in (root_txt or []) if r.lower().startswith("v=spf1")), None)
    dmarc = next((r for r in (dmarc_txt or []) if r.lower().startswith("v=dmarc1")), None)
    dkim_ok = any("v=dkim1" in r.lower() or "p=" in r.lower() for r in (dkim_txt or []))

    recs: List[str] = []
    if not spf:
        recs.append(f"Add an SPF TXT record on {clean} (e.g. 'v=spf1 include:_spf.google.com ~all').")
    elif "+all" in spf:
        recs.append("Avoid '+all' in SPF — it permits any host to spoof your domain. Use '~all' or '-all'.")
    if not dmarc:
        recs.append(f"Add a DMARC TXT record on _dmarc.{clean} starting with 'v=DMARC1; p=none;' then tighten to quarantine/reject.")
    if not dkim_ok:
        recs.append(f"No DKIM record found at {dkim_selector}._domainkey.{clean} (pass your provider's selector, e.g. 'google' or 's1').")

    status = "ok" if (spf and dmarc and dkim_ok and "+all" not in (spf or "")) else "needs_attention"
    return DNSCheckResult(
        domain=clean,
        status=status,
        spf_record=spf,
        dmarc_record=dmarc,
        dkim_checked_selector=dkim_selector,
        dkim_present=dkim_ok,
        checks={
            "spf": "present" if spf else "missing",
            "dmarc": "present" if dmarc else "missing",
            "dkim": "present" if dkim_ok else "missing_or_different_selector",
        },
        recommendations=recs,
    )
