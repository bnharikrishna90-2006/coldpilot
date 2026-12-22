"""Tests for the 100-point auditor, A/B subject ranker, and 3-step sequence generator."""

from __future__ import annotations

from coldpilot.auditor import audit_email, rank_subject_variants
from coldpilot.generator import generate_sequence
from coldpilot.templates import PLAYBOOKS


def test_auditor_flags_spammy_email() -> None:
    rep = audit_email(
        "RE: URGENT!! FREE MONEY!! GUARANTEED",
        "Dear friend, ACT NOW!! Click here http://a.example http://b.example http://c.example "
        "I hope this email finds you well. Buy now {{COMPANY}}!!",
        recipient_name="Maya",
        company="Acme",
        personalization_hook="latency",
    )
    assert rep.total_score < 45.0
    assert not rep.passed
    assert any(i.severity == "critical" for i in rep.issues)


def test_auditor_scores_generated_playbooks_high() -> None:
    for pb_id in PLAYBOOKS:
        bundle = generate_sequence(
            recipient_name="Maya Patel",
            company="Synopsys",
            role="Software Engineering",
            topic="EDA reliability",
            personalization_hook="your verification pipeline post",
            sender_name="B N Harikrishna",
            sender_link="https://github.com/bnharikrishna90-2006",
            playbook_id=pb_id,
            tone="technical",
            provider="offline",
        )
        assert len(bundle.steps) == 3
        assert len(bundle.subject_variants) == 3
        assert bundle.provider_used == "offline_deterministic"
        step1_score = bundle.steps[0].audit["total_score"]
        assert step1_score >= 88.0, f"{pb_id} scored too low: {step1_score}"
        assert bundle.steps[0].audit["passed"]


def test_subject_ranker_prefers_clean_subject_over_spammy() -> None:
    body = "Hi Maya,\n\nSaw Synopsys's reliability post. Open to a quick chat?\n\nBest,\nAlex\nReply stop to opt out."
    ranked = rank_subject_variants(
        [
            "RE: URGENT!! FREE GUARANTEED DEAL!!",
            "Quick note on Synopsys reliability",
        ],
        body,
    )
    assert ranked[0]["subject"] == "Quick note on Synopsys reliability"
    assert ranked[0]["score"] > ranked[1]["score"]
