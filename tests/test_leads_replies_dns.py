"""Tests for lead CSV validation, reply classification, and DNS offline audit."""

from __future__ import annotations

from coldpilot.dns_audit import check_domain_deliverability
from coldpilot.leads import parse_leads_csv, validate_email_syntax
from coldpilot.replies import classify_reply


def test_email_syntax_validation() -> None:
    assert validate_email_syntax("maya.patel@example-corp.io")
    assert not validate_email_syntax("not-an-email")
    assert not validate_email_syntax("bad..dots@example.com")
    assert not validate_email_syntax("@example.com")


def test_csv_importer_dedups_and_warns() -> None:
    csv_text = (
        "\ufeffemail,first_name,last_name,company,role,topic,hook\n"
        "maya@example.com,Maya,Patel,Acme,Eng,AI,your post\n"
        "maya@example.com,Maya,Patel,Acme,Eng,AI,dup\n"
        "info@acme.com,,,Acme,,gen,\n"
        "broken-email,,,Bad,,,\n"
    )
    rep = parse_leads_csv(csv_text)
    assert rep.total_rows == 4
    assert len(rep.valid_leads) == 2
    assert rep.rejected_duplicate == 1
    assert rep.rejected_invalid_email == 1
    assert rep.warning_count == 1


def test_reply_classifier_intents_and_auto_suppress() -> None:
    r_unsub = classify_reply("Please unsubscribe me from this list.")
    assert r_unsub.intent == "unsubscribe" and r_unsub.auto_suppress

    r_bounce = classify_reply("550 5.1.1 Address not found - delivery failed.")
    assert r_bounce.intent == "bounce" and r_bounce.auto_suppress

    r_int = classify_reply("Sounds good! Happy to connect next week — send over your link.")
    assert r_int.intent == "interested" and not r_int.auto_suppress

    r_ref = classify_reply("I'm the wrong person, reach out to sarah@acme.com instead.")
    assert r_ref.intent == "referral" and not r_ref.auto_suppress

    r_ooo = classify_reply("Auto-reply: I am out of the office until Monday.")
    assert r_ooo.intent == "out_of_office" and not r_ooo.stop_sequence


def test_dns_check_offline_and_invalid() -> None:
    bad = check_domain_deliverability("not a domain!", live_lookup=False)
    assert bad.status == "invalid_domain"

    off = check_domain_deliverability("example.com", live_lookup=False)
    assert off.status == "offline_or_unavailable"
    assert off.checks["spf"] == "not_checked_offline"
