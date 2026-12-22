"""Personalized 3-step cold email sequence generator with A/B subject ranking."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

from coldpilot.auditor import audit_email, rank_subject_variants
from coldpilot.llm import generate_with_provider
from coldpilot.templates import PLAYBOOKS


TONE_OPENERS = {
    "concise": "Noticed {company}'s work on {hook} — really sharp execution.",
    "warm": "I really enjoyed reading about {company}'s {hook}; it stood out right away.",
    "technical": "Looked closely at how {company} approaches {hook} — the architecture trade-offs are super interesting.",
    "executive": "Following {company}'s recent push on {hook}.",
}

TONE_CTAS = {
    "concise": "Open to a quick 10-minute chat next week?",
    "warm": "Would you be open to a brief 10-minute chat sometime next week?",
    "technical": "Worth a quick 10-minute technical chat to compare notes?",
    "executive": "Is this worth a brief 10-minute call next Tuesday?",
}


@dataclass
class GeneratedStep:
    step: int
    day_offset: int
    label: str
    subject: str
    body: str
    audit: Dict[str, Any]


@dataclass
class SequenceBundle:
    playbook_id: str
    tone: str
    provider_used: str
    model: str
    fallback_reason: Optional[str]
    best_subject: str
    subject_variants: List[Dict[str, Any]]
    steps: List[GeneratedStep]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "playbook_id": self.playbook_id,
            "tone": self.tone,
            "provider_used": self.provider_used,
            "model": self.model,
            "fallback_reason": self.fallback_reason,
            "best_subject": self.best_subject,
            "subject_variants": self.subject_variants,
            "steps": [asdict(s) for s in self.steps],
        }


def generate_sequence(
    recipient_name: str,
    company: str,
    role: str = "Software Engineering",
    topic: str = "reliability",
    personalization_hook: str = "",
    value_proposition: str = "",
    proof_point: str = "",
    sender_name: str = "Alex Morgan",
    sender_link: str = "https://github.com/example",
    playbook_id: str = "internship_outreach",
    tone: str = "concise",
    provider: str = "offline",
) -> SequenceBundle:
    """Generate a personalized 3-step email sequence with ranked A/B subjects and audits."""
    pb = PLAYBOOKS.get(playbook_id, PLAYBOOKS["internship_outreach"])
    tone_key = tone if tone in TONE_OPENERS else "concise"
    first_name = (recipient_name.strip().split() or ["there"])[0]
    hook = personalization_hook.strip() or f"{topic} engineering"
    value_line = (
        value_proposition.strip()
        or f"I work on practical {topic} systems focused on clean verification, low latency, and measurable impact."
    )
    proof_line = (
        proof_point.strip()
        or f"Recently shipped an open-source project in this exact space with automated tests and reproducible docs."
    )

    fmt_ctx = {
        "first_name": first_name,
        "recipient_name": recipient_name.strip() or first_name,
        "company": company.strip() or "your team",
        "role": role.strip() or "Engineering",
        "topic": topic.strip() or "engineering",
        "hook": hook,
        "sender_name": sender_name.strip() or "Sender",
        "sender_link": sender_link.strip(),
        "opening_line": TONE_OPENERS[tone_key].format(company=company.strip() or "your team", hook=hook),
        "value_line": value_line,
        "proof_line": proof_line,
        "cta_line": TONE_CTAS[tone_key],
    }

    subject_candidates = [s.format(**fmt_ctx) for s in pb.subject_variants]
    initial_body = pb.steps[0].body_template.format(**fmt_ctx)

    # Optional live LLM polish for step 1 when explicitly enabled
    provider_used = "offline_deterministic"
    model_used = "template-engine-v1"
    fallback_reason: Optional[str] = None
    if provider != "offline":
        prompt = (
            f"Rewrite this cold email in a {tone_key} tone under 115 words. "
            f"Keep the personalization hook ({hook}), company ({company}), sender ({sender_name}), "
            f"one low-friction question CTA, and the polite opt-out line. Return ONLY the email body.\n\n"
            f"{initial_body}"
        )
        llm_res = generate_with_provider(prompt, provider=provider)
        if llm_res is not None and llm_res.text:
            initial_body = llm_res.text
            provider_used = llm_res.provider_used
            model_used = llm_res.model
        elif llm_res is not None and llm_res.fallback_reason:
            provider_used = "offline_fallback"
            fallback_reason = llm_res.fallback_reason

    ranked_subjects = rank_subject_variants(
        subject_candidates,
        initial_body,
        recipient_name=recipient_name,
        company=company,
        personalization_hook=hook,
        sender_name=sender_name,
    )
    best_subject = ranked_subjects[0]["subject"]

    steps: List[GeneratedStep] = []
    for st in pb.steps:
        body = initial_body if st.step == 1 else st.body_template.format(**fmt_ctx)
        subj = best_subject if st.step == 1 else f"Re: {best_subject}"
        # Do not penalize legitimate follow-ups inside the sequence preview for "Re:"
        audit_subj = best_subject if st.step > 1 else subj
        rep = audit_email(
            audit_subj,
            body,
            recipient_name=recipient_name,
            company=company,
            personalization_hook=hook,
            sender_name=sender_name,
        )
        steps.append(
            GeneratedStep(
                step=st.step,
                day_offset=st.day_offset,
                label=st.label,
                subject=subj,
                body=body,
                audit=rep.to_dict(),
            )
        )

    return SequenceBundle(
        playbook_id=pb.playbook_id,
        tone=tone_key,
        provider_used=provider_used,
        model=model_used,
        fallback_reason=fallback_reason,
        best_subject=best_subject,
        subject_variants=ranked_subjects,
        steps=steps,
    )
