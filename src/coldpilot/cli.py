"""Command-line interface for ColdPilot."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from coldpilot import __version__
from coldpilot.auditor import audit_email
from coldpilot.dns_audit import check_domain_deliverability
from coldpilot.generator import generate_sequence
from coldpilot.leads import parse_leads_csv
from coldpilot.replies import classify_reply
from coldpilot.sender import export_eml, send_safe
from coldpilot.server import load_demo_data, serve
from coldpilot.storage import ColdPilotDB


def _cmd_serve(args: argparse.Namespace) -> int:
    serve(host=args.host, port=args.port, db_path=args.db)
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else (args.body or "")
    rep = audit_email(
        subject=args.subject,
        body=body,
        recipient_name=args.name,
        company=args.company,
        personalization_hook=args.hook,
        sender_name=args.sender,
    )
    if args.json:
        print(json.dumps(rep.to_dict(), indent=2))
        return 0 if rep.passed else 1

    print(f"\nColdPilot Audit Score: {rep.total_score:.1f}/100 ({rep.grade}) — {'PASS' if rep.passed else 'NEEDS WORK'}")
    print("-" * 60)
    for k, v in rep.dimensions.items():
        bar = "█" * int(round(v)) + "░" * (20 - int(round(v)))
        print(f"  {k:<22} {v:>4.1f}/20  {bar}")
    print("-" * 60)
    if rep.issues:
        print("Actionable fixes:")
        for issue in rep.issues:
            print(f"  [{issue.severity.upper()}] {issue.message}")
            print(f"           Fix: {issue.fix}")
    else:
        print("Zero issues detected — ready to send!")
    return 0 if rep.passed else 1


def _cmd_generate(args: argparse.Namespace) -> int:
    bundle = generate_sequence(
        recipient_name=args.name,
        company=args.company,
        role=args.role,
        topic=args.topic,
        personalization_hook=args.hook,
        value_proposition=args.value,
        proof_point=args.proof,
        sender_name=args.sender,
        sender_link=args.link,
        playbook_id=args.playbook,
        tone=args.tone,
        provider=args.provider,
    )
    if args.json:
        print(json.dumps(bundle.to_dict(), indent=2))
        return 0

    print(f"\nColdPilot Sequence ({bundle.playbook_id} | tone={bundle.tone} | provider={bundle.provider_used})")
    print("A/B Subject Rankings:")
    for idx, sv in enumerate(bundle.subject_variants, start=1):
        print(f"  {idx}. [{sv['score']:.1f}/100 {sv['grade']}] {sv['subject']}")
    for st in bundle.steps:
        print(f"\n=== Step {st.step} (Day +{st.day_offset}: {st.label}) — {st.audit['total_score']}/100 ({st.audit['grade']}) ===")
        print(f"Subject: {st.subject}\n")
        print(st.body)
    return 0


def _cmd_import_leads(args: argparse.Namespace) -> int:
    text = Path(args.csv_path).read_text(encoding="utf-8")
    rep = parse_leads_csv(text)
    db = ColdPilotDB(args.db)
    for ld in rep.valid_leads:
        db.upsert_lead(ld.email, ld.first_name, ld.last_name, ld.company, ld.role, ld.topic, ld.hook, ld.status, ld.warnings)
    db.close()
    print(json.dumps({
        "total_rows": rep.total_rows,
        "imported": len(rep.valid_leads),
        "rejected_invalid_email": rep.rejected_invalid_email,
        "rejected_duplicate": rep.rejected_duplicate,
        "warnings": rep.warning_count,
        "rejected_samples": rep.rejected_samples,
    }, indent=2))
    return 0


def _cmd_classify_reply(args: argparse.Namespace) -> int:
    cls = classify_reply(args.text)
    print(json.dumps(cls.to_dict(), indent=2))
    return 0


def _cmd_dns_check(args: argparse.Namespace) -> int:
    res = check_domain_deliverability(args.domain, dkim_selector=args.selector, live_lookup=not args.offline)
    print(json.dumps(res.to_dict(), indent=2))
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    db = ColdPilotDB(args.db)
    drafts = db.list_drafts(limit=500)
    db.close()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.format == "json":
        p = out_dir / "coldpilot_drafts.json"
        p.write_text(json.dumps(drafts, indent=2), encoding="utf-8")
        print(f"Exported {len(drafts)} drafts to {p}")
    elif args.format == "csv":
        p = out_dir / "coldpilot_drafts.csv"
        with p.open("w", newline="", encoding="utf-8") as fh:
            if drafts:
                writer = csv.DictWriter(fh, fieldnames=list(drafts[0].keys()))
                writer.writeheader()
                writer.writerows(drafts)
        print(f"Exported {len(drafts)} drafts to {p}")
    else:
        for d in drafts:
            export_eml(out_dir, args.sender_name, args.sender_email, d["recipient_email"], d["subject"], d["body"], f"step{d['step']}")
        print(f"Exported {len(drafts)} .eml files to {out_dir}")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    print(f"=== ColdPilot v{__version__} End-to-End Demo (Offline, Zero Keys) ===\n")
    db = ColdPilotDB(":memory:")
    summary = load_demo_data(db)

    bad = audit_email(
        "RE: URGENT!! FREE MONEY!! GUARANTEED 100% REPLY RATE",
        "Dear friend, ACT NOW!! Click here http://a.example http://b.example http://c.example "
        "I hope this email finds you well. My name is Bob and I want to tell you about my amazing {{PRODUCT}}!!",
    )
    good_bundle = generate_sequence(
        recipient_name="Maya Patel",
        company="Synopsys",
        role="Software Engineering",
        topic="EDA reliability",
        personalization_hook="your verification pipeline blog post",
        sender_name="B N Harikrishna",
        sender_link="https://github.com/bnharikrishna90-2006",
        playbook_id="internship_outreach",
        tone="technical",
    )
    good_score = good_bundle.steps[0].audit["total_score"]
    good_grade = good_bundle.steps[0].audit["grade"]

    print(f"[1] Spammy email audit:     {bad.total_score:.1f}/100 ({bad.grade}) — {len(bad.issues)} issues caught")
    print(f"[2] ColdPilot email audit:  {good_score:.1f}/100 ({good_grade}) — best subject: '{good_bundle.best_subject}'")

    unsub = classify_reply("Please unsubscribe me and remove me from your list.")
    db.record_reply("optout@example.com", "Please unsubscribe me.", unsub.intent, unsub.confidence, unsub.auto_suppress)
    blocked = send_safe(
        db, "demo_summer_2027", "optout@example.com", 1, good_bundle.best_subject, good_bundle.steps[0].body, dry_run=True
    )
    print(f"[3] Reply auto-suppression: intent={unsub.intent}, send_status={blocked.status}")

    preview = send_safe(
        db, "demo_summer_2027", "maya.patel@example-corp.io", 1, good_bundle.best_subject, good_bundle.steps[0].body, dry_run=True
    )
    print(f"[4] Safe dry-run preview:   status={preview.status}, idem_key={preview.idempotency_key}")
    print(f"[5] Demo DB analytics:      {summary}")
    db.close()
    print("\nLaunch the interactive studio anytime with: coldpilot serve --port 8765")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="coldpilot", description="Local-first AI Cold Email Studio & Deliverability Auditor.")
    p.add_argument("--version", action="version", version=f"coldpilot {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    ps = sub.add_parser("serve", help="Start the local Web Studio & REST API server.")
    ps.add_argument("--host", default="127.0.0.1")
    ps.add_argument("--port", type=int, default=8765)
    ps.add_argument("--db", default="coldpilot.db")
    ps.set_defaults(func=_cmd_serve)

    pa = sub.add_parser("audit", help="Score a cold email 0-100 across 5 quality/spam dimensions.")
    pa.add_argument("--subject", required=True)
    pa.add_argument("--body", default="")
    pa.add_argument("--body-file", default="")
    pa.add_argument("--name", default=None)
    pa.add_argument("--company", default=None)
    pa.add_argument("--hook", default=None)
    pa.add_argument("--sender", default=None)
    pa.add_argument("--json", action="store_true")
    pa.set_defaults(func=_cmd_audit)

    pg = sub.add_parser("generate", help="Generate a personalized 3-step sequence with ranked A/B subjects.")
    pg.add_argument("--playbook", default="internship_outreach")
    pg.add_argument("--tone", default="concise", choices=["concise", "warm", "technical", "executive"])
    pg.add_argument("--provider", default="offline", choices=["offline", "auto", "ollama", "openai", "gemini"])
    pg.add_argument("--name", required=True)
    pg.add_argument("--company", required=True)
    pg.add_argument("--role", default="Software Engineering")
    pg.add_argument("--topic", default="reliability")
    pg.add_argument("--hook", default="")
    pg.add_argument("--value", default="")
    pg.add_argument("--proof", default="")
    pg.add_argument("--sender", default="B N Harikrishna")
    pg.add_argument("--link", default="https://github.com/bnharikrishna90-2006")
    pg.add_argument("--json", action="store_true")
    pg.set_defaults(func=_cmd_generate)

    pi = sub.add_parser("import-leads", help="Validate, deduplicate, and import a user-supplied CSV.")
    pi.add_argument("csv_path")
    pi.add_argument("--db", default="coldpilot.db")
    pi.set_defaults(func=_cmd_import_leads)

    pr = sub.add_parser("classify-reply", help="Classify reply intent & opt-out suppression signal.")
    pr.add_argument("--text", required=True)
    pr.set_defaults(func=_cmd_classify_reply)

    pd = sub.add_parser("dns-check", help="Check SPF, DMARC, and DKIM TXT records for a sending domain.")
    pd.add_argument("--domain", required=True)
    pd.add_argument("--selector", default="default")
    pd.add_argument("--offline", action="store_true")
    pd.set_defaults(func=_cmd_dns_check)

    pe = sub.add_parser("export", help="Export saved drafts to JSON, CSV, or EML.")
    pe.add_argument("--format", choices=["json", "csv", "eml"], default="csv")
    pe.add_argument("--out-dir", default="exports")
    pe.add_argument("--db", default="coldpilot.db")
    pe.add_argument("--sender-name", default="ColdPilot User")
    pe.add_argument("--sender-email", default="sender@example.com")
    pe.set_defaults(func=_cmd_export)

    pm = sub.add_parser("demo", help="Run an end-to-end offline demonstration.")
    pm.set_defaults(func=_cmd_demo)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
