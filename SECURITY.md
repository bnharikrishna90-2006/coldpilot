# Security & Responsible Outreach Policy

## Reporting Vulnerabilities
Please report security issues privately via GitHub Security Advisories or contact the maintainer listed in `pyproject.toml`.

## Responsible Outreach Guardrails
- ColdPilot ships in **dry-run mode by default** and never transmits email unless explicitly enabled with SMTP credentials and confirmation flags.
- Opt-outs and bounces are persisted to the SQLite suppression list and checked before every send.
- Never commit `.env`, SMTP passwords, API keys, or real contact lists.
