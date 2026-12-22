# Contributing to ColdPilot

Thank you for helping make open-source cold outreach cleaner, safer, and more effective!

## High-Impact Areas
- New playbooks in `src/coldpilot/templates.py` (e.g., open-source sponsorship, customer discovery, podcast guest outreach)
- Additional spam-safety and readability checks in `src/coldpilot/auditor.py`
- New provider adapters (Anthropic, Azure OpenAI, local llama.cpp) in `src/coldpilot/llm.py`
- Web UI improvements in `src/coldpilot/web/static/`
- Multilingual readability scoring and compliance rules (GDPR / CASL / CAN-SPAM)

## Rules
1. Keep runtime dependencies at **zero** unless truly unavoidable (put extras in `pyproject.toml`).
2. Keep Python 3.9+ compatibility (`from __future__ import annotations`).
3. Never add email scraping, CAPTCHA bypassing, spoofing, or spam-evasion tricks.
4. Run `pytest -v` and `coldpilot demo` before submitting a PR.
