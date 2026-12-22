"""100-point Cold Email Deliverability, Spam & Quality Auditor.

Scores any cold email across five 20-point dimensions:
  1. Spam Safety          (0-20) — trigger phrases, caps, deceptive Re:/Fwd:, punctuation
  2. Personalization      (0-20) — unresolved tokens, name/company/hook, you-vs-I ratio
  3. Brevity & Readability(0-20) — ideal 50-125 words, Flesch Reading Ease, scannability
  4. Subject & CTA        (0-20) — length 25-55 chars, single clear question, link hygiene
  5. Compliance Hygiene   (0-20) — opt-out/unsubscribe line, honest identity, signature
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence


# Weighted spam-risk phrases (higher penalty = stronger deliverability filter risk)
SPAM_TRIGGERS: Dict[str, float] = {
    "act now": 3.0,
    "apply now": 1.5,
    "buy now": 3.0,
    "cash bonus": 4.0,
    "click here": 3.0,
    "congratulations": 2.5,
    "double your": 3.5,
    "free money": 4.5,
    "guaranteed": 3.0,
    "incredible deal": 3.0,
    "limited time": 2.5,
    "make money fast": 4.5,
    "no obligation": 2.0,
    "once in a lifetime": 3.0,
    "risk-free": 2.5,
    "secret formula": 3.0,
    "special promotion": 2.5,
    "urgent": 2.5,
    "winner": 2.5,
    "100% free": 4.0,
    "dear friend": 3.0,
    "dear sir or madam": 2.5,
    "i hope this email finds you well": 1.5,
    "synergy": 1.0,
}

OPTOUT_PATTERNS = (
    r"\bno worries if not\b",
    r"\bunsubscribe\b",
    r"\bopt[- ]?out\b",
    r"\bstop\b.{0,20}\b(emails?|messages?|reaching out)\b",
    r"\bnot interested\b",
    r"\breply\s+[\"']?stop[\"']?\b",
    r"\bwon'?t follow up\b",
    r"\blet me know if you(?:'d| would) prefer\b",
    r"\bhappy to close the loop\b",
    r"\bno need to reply\b",
    r"\bfeel free to ignore\b",
)

UNRESOLVED_TOKEN_RE = re.compile(r"(\{\{[^}]+\}\}|\[[A-Z][A-Z0-9_ ]{2,}\]|<[A-Z_]{2,}>)")
URL_RE = re.compile(r"https?://[^\s)>]+", re.IGNORECASE)
WORD_RE = re.compile(r"[A-Za-z0-9']+")
SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")


def _count_syllables(word: str) -> int:
    """Fast heuristic syllable counter for Flesch Reading Ease."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    vowels = re.findall(r"[aeiouy]{1,2}", w)
    return max(1, len(vowels))


def flesch_reading_ease(text: str) -> float:
    """Standard Flesch Reading Ease formula (higher = easier to skim; 60-85 ideal)."""
    words = WORD_RE.findall(text)
    if not words:
        return 0.0
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
    n_sent = max(1, len(sentences))
    n_words = len(words)
    n_syllables = sum(_count_syllables(w) for w in words)
    score = 206.835 - 1.015 * (n_words / n_sent) - 84.6 * (n_syllables / n_words)
    return float(max(0.0, min(100.0, score)))


@dataclass
class AuditIssue:
    dimension: str
    severity: str  # "critical" | "warning" | "tip"
    message: str
    fix: str


@dataclass
class AuditReport:
    total_score: float
    grade: str
    dimensions: Dict[str, float]
    metrics: Dict[str, Any]
    issues: List[AuditIssue] = field(default_factory=list)
    passed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_score": round(self.total_score, 1),
            "grade": self.grade,
            "passed": self.passed,
            "dimensions": {k: round(v, 1) for k, v in self.dimensions.items()},
            "metrics": self.metrics,
            "issues": [asdict(i) for i in self.issues],
        }


def _letter_grade(score: float) -> str:
    if score >= 93:
        return "A+"
    if score >= 86:
        return "A"
    if score >= 78:
        return "B+"
    if score >= 70:
        return "B"
    if score >= 60:
        return "C"
    if score >= 50:
        return "D"
    return "F"


def audit_email(
    subject: str,
    body: str,
    recipient_name: Optional[str] = None,
    company: Optional[str] = None,
    personalization_hook: Optional[str] = None,
    sender_name: Optional[str] = None,
    require_postal_note: bool = False,
) -> AuditReport:
    """Audit a cold email and return a 0-100 score with actionable fixes."""
    subj = subject.strip()
    txt = body.strip()
    combined = f"{subj}\n{txt}"
    lower = combined.lower()
    words = WORD_RE.findall(txt)
    word_count = len(words)
    issues: List[AuditIssue] = []

    # 1. Spam Safety (0-20)
    spam_score = 20.0
    matched_triggers: List[str] = []
    for phrase, penalty in SPAM_TRIGGERS.items():
        if phrase in lower:
            matched_triggers.append(phrase)
            spam_score -= penalty
    if re.match(r"^\s*(re|fwd|fw)\s*:", subj, re.IGNORECASE):
        spam_score -= 6.0
        issues.append(
            AuditIssue(
                "spam_safety",
                "critical",
                "Subject uses deceptive Re:/Fwd: prefix on a cold email.",
                "Remove fake reply/forward prefixes — they trigger spam complaints and destroy trust.",
            )
        )
    excl_count = combined.count("!")
    if excl_count >= 3:
        spam_score -= min(5.0, excl_count * 1.1)
        issues.append(
            AuditIssue(
                "spam_safety",
                "warning",
                f"Excessive exclamation marks ({excl_count}).",
                "Use at most 0-1 exclamation marks for calm, credible outreach.",
            )
        )
    all_caps_words = [w for w in re.findall(r"\b[A-Z]{4,}\b", combined) if w not in {"HTML", "HTTP", "SMTP", "REST", "CUDA", "RAG", "LLM", "API", "AWS", "MLOPS", "SAAS", "SQL", "CPU", "GPU", "SDK", "CLI", "PDF", "FAQ"}]
    if len(all_caps_words) >= 2:
        spam_score -= min(4.0, len(all_caps_words) * 1.2)
        issues.append(
            AuditIssue(
                "spam_safety",
                "warning",
                f"Multiple ALL-CAPS words detected: {', '.join(all_caps_words[:5])}.",
                "Switch to natural sentence case to avoid promotional spam heuristics.",
            )
        )
    if combined.count("$") >= 2:
        spam_score -= 2.5
        issues.append(
            AuditIssue(
                "spam_safety",
                "warning",
                "Repeated currency symbols ('$') resemble promotional spam.",
                "Describe concrete impact qualitatively or keep numeric figures minimal.",
            )
        )
    if matched_triggers:
        issues.append(
            AuditIssue(
                "spam_safety",
                "warning" if len(matched_triggers) <= 2 else "critical",
                f"Spam-filter trigger phrases found: {', '.join(matched_triggers[:6])}.",
                "Replace hype/cliche phrases with specific, plain-language observations.",
            )
        )
    spam_score = max(0.0, spam_score)

    # 2. Personalization Depth (0-20)
    pers_score = 10.0
    unresolved = UNRESOLVED_TOKEN_RE.findall(combined)
    if unresolved:
        pers_score -= 10.0
        issues.append(
            AuditIssue(
                "personalization",
                "critical",
                f"Unresolved template tokens detected: {', '.join(unresolved[:4])}.",
                "Fill in or remove every placeholder before sending.",
            )
        )
    body_lower = txt.lower()
    if recipient_name and recipient_name.lower().split()[0] in body_lower:
        pers_score += 3.0
    elif recipient_name:
        issues.append(
            AuditIssue(
                "personalization",
                "tip",
                f"Recipient first name '{recipient_name.split()[0]}' not used in body.",
                "Greet the recipient by first name.",
            )
        )
    if company and company.lower() in lower:
        pers_score += 3.5
    elif company:
        issues.append(
            AuditIssue(
                "personalization",
                "warning",
                f"Company name '{company}' does not appear in the message.",
                "Reference the company or team explicitly so it never reads like a blast.",
            )
        )
    if personalization_hook:
        hook_tokens = [t.lower() for t in WORD_RE.findall(personalization_hook) if len(t) >= 4]
        if any(tok in body_lower for tok in hook_tokens):
            pers_score += 3.5
        else:
            issues.append(
                AuditIssue(
                    "personalization",
                    "tip",
                    "Provided personalization hook is not clearly reflected in the email body.",
                    "Mention their specific project, paper, post, or product in the opening line.",
                )
            )
    else:
        # Reward concrete "you/your" focus when no explicit metadata was supplied
        you_c = len(re.findall(r"\b(you|your|yours|team's)\b", body_lower))
        if you_c >= 2:
            pers_score += 4.0

    i_count = len(re.findall(r"\b(i|my|me|i'm|i've)\b", body_lower))
    you_count = len(re.findall(r"\b(you|your|yours)\b", body_lower))
    i_to_you_ratio = round(i_count / max(1, you_count), 2)
    if word_count >= 40 and i_count > 6 and i_to_you_ratio > 2.5:
        pers_score -= 2.5
        issues.append(
            AuditIssue(
                "personalization",
                "tip",
                f"Self-focused pronoun balance (I/you ratio = {i_to_you_ratio}).",
                "Shift the opening lines toward the reader's work and problem before talking about yourself.",
            )
        )
    pers_score = max(0.0, min(20.0, pers_score))

    # 3. Brevity & Readability (0-20)
    brev_score = 20.0
    if word_count == 0:
        brev_score = 0.0
        issues.append(AuditIssue("brevity_readability", "critical", "Email body is empty.", "Write a concise 50-125 word message."))
    elif word_count < 30:
        brev_score -= 5.0
        issues.append(
            AuditIssue(
                "brevity_readability",
                "tip",
                f"Very short email ({word_count} words).",
                "Ensure you included a specific hook, concise value point, and clear ask.",
            )
        )
    elif word_count > 190:
        brev_score -= 9.0
        issues.append(
            AuditIssue(
                "brevity_readability",
                "warning",
                f"Email is too long ({word_count} words; ideal range is 50-125).",
                "Cut background fluff and trim to 3-5 short sentences.",
            )
        )
    elif word_count > 135:
        brev_score -= 4.0
        issues.append(
            AuditIssue(
                "brevity_readability",
                "tip",
                f"Slightly long ({word_count} words; target 50-125).",
                "Tighten by ~20% so it reads effortlessly on mobile.",
            )
        )
    fre = flesch_reading_ease(txt)
    if word_count >= 30 and fre < 40.0:
        brev_score -= 4.0
        issues.append(
            AuditIssue(
                "brevity_readability",
                "tip",
                f"Dense readability (Flesch Reading Ease = {fre:.1f}).",
                "Shorten sentences and replace jargon with direct phrasing.",
            )
        )
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", txt) if p.strip()]
    if any(len(WORD_RE.findall(p)) > 75 for p in paragraphs):
        brev_score -= 3.0
        issues.append(
            AuditIssue(
                "brevity_readability",
                "tip",
                "Contains a dense paragraph (>75 words).",
                "Break long blocks into 1-2 sentence paragraphs for mobile skimmability.",
            )
        )
    brev_score = max(0.0, brev_score)

    # 4. Subject Line & CTA Strength (0-20)
    subj_cta_score = 20.0
    subj_len = len(subj)
    subj_words = len(WORD_RE.findall(subj))
    if subj_len == 0:
        subj_cta_score -= 10.0
        issues.append(AuditIssue("subject_cta", "critical", "Subject line is missing.", "Add a crisp 3-7 word subject (25-55 chars)."))
    elif subj_len > 65 or subj_words > 9:
        subj_cta_score -= 4.5
        issues.append(
            AuditIssue(
                "subject_cta",
                "warning",
                f"Subject line may truncate on mobile ({subj_len} chars, {subj_words} words).",
                "Keep subjects between 25-55 characters (3-7 words).",
            )
        )
    elif subj_len < 12:
        subj_cta_score -= 3.0
        issues.append(
            AuditIssue(
                "subject_cta",
                "tip",
                f"Subject line is vague/very short ({subj_len} chars).",
                "Add concrete context (role, project, or team name).",
            )
        )

    question_count = txt.count("?")
    if question_count == 0:
        subj_cta_score -= 5.0
        issues.append(
            AuditIssue(
                "subject_cta",
                "warning",
                "No clear call-to-action question found.",
                "End with one low-friction question (e.g., 'Open to a quick 10-min chat next week?').",
            )
        )
    elif question_count >= 4:
        subj_cta_score -= 3.0
        issues.append(
            AuditIssue(
                "subject_cta",
                "tip",
                f"Too many questions ({question_count}).",
                "Stick to one clear ask so the reader knows exactly how to reply.",
            )
        )

    urls = URL_RE.findall(txt)
    if len(urls) > 2:
        subj_cta_score -= min(5.0, (len(urls) - 2) * 2.0)
        issues.append(
            AuditIssue(
                "subject_cta",
                "warning",
                f"Too many links ({len(urls)}); high link density lowers inbox placement.",
                "Keep cold first-touch emails to 0-2 clean links (e.g., GitHub/portfolio).",
            )
        )
    subj_cta_score = max(0.0, subj_cta_score)

    # 5. Compliance Hygiene (0-20)
    comp_score = 14.0
    has_optout = any(re.search(pat, body_lower) for pat in OPTOUT_PATTERNS)
    if has_optout:
        comp_score += 4.0
    else:
        comp_score -= 4.0
        issues.append(
            AuditIssue(
                "compliance",
                "warning",
                "No polite opt-out / unsubscribe line detected.",
                "Add a low-pressure line such as 'No worries if not relevant — reply \"stop\" and I won't follow up.'",
            )
        )

    has_signoff = bool(re.search(r"\b(best|thanks|thank you|regards|cheers|warmly|sincerely)\b", body_lower))
    if has_signoff or (sender_name and sender_name.lower().split()[0] in body_lower):
        comp_score += 2.0
    else:
        issues.append(
            AuditIssue(
                "compliance",
                "tip",
                "Missing explicit sender sign-off/identity.",
                "Close with your real name and concise role/link.",
            )
        )

    if require_postal_note and not re.search(r"\b\d{5,6}\b|p\.?o\.?\s*box", body_lower):
        comp_score -= 3.0
        issues.append(
            AuditIssue(
                "compliance",
                "tip",
                "No mailing address detected (required for commercial CAN-SPAM outreach).",
                "Append your business postal address footer for commercial campaigns.",
            )
        )
    comp_score = max(0.0, min(20.0, comp_score))

    dims = {
        "spam_safety": spam_score,
        "personalization": pers_score,
        "brevity_readability": brev_score,
        "subject_cta": subj_cta_score,
        "compliance": comp_score,
    }
    total = sum(dims.values())
    has_critical = any(i.severity == "critical" for i in issues)

    return AuditReport(
        total_score=total,
        grade=_letter_grade(total),
        dimensions=dims,
        metrics={
            "word_count": word_count,
            "subject_chars": subj_len,
            "subject_words": subj_words,
            "flesch_reading_ease": round(fre, 1),
            "question_count": question_count,
            "link_count": len(urls),
            "i_to_you_ratio": i_to_you_ratio,
            "has_optout": has_optout,
            "unresolved_tokens": len(unresolved),
            "spam_trigger_count": len(matched_triggers),
        },
        issues=issues,
        passed=(total >= 75.0 and not has_critical),
    )


def rank_subject_variants(subjects: Sequence[str], body: str, **audit_kwargs: Any) -> List[Dict[str, Any]]:
    """Score and rank A/B subject variants using the full auditor."""
    ranked: List[Dict[str, Any]] = []
    for subj in subjects:
        rep = audit_email(subj, body, **audit_kwargs)
        ranked.append(
            {
                "subject": subj.strip(),
                "score": round(rep.total_score, 1),
                "subject_cta_score": round(rep.dimensions["subject_cta"], 1),
                "spam_safety_score": round(rep.dimensions["spam_safety"], 1),
                "chars": len(subj.strip()),
                "grade": rep.grade,
            }
        )
    ranked.sort(key=lambda item: (item["score"], item["subject_cta_score"], -abs(item["chars"] - 38)), reverse=True)
    return ranked
