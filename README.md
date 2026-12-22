<p align="center">
  <img src="assets/banner.svg" alt="ColdPilot Banner" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/bnharikrishna90-2006/coldpilot/actions/workflows/ci.yml"><img src="https://github.com/bnharikrishna90-2006/coldpilot/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3776ab?logo=python&logoColor=white" alt="Python 3.9+" />
  <img src="https://img.shields.io/badge/dependencies-zero%20required-22c55e" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License" />
  <img src="https://img.shields.io/badge/LLM-Offline%20%7C%20Ollama%20%7C%20OpenAI%20%7C%20Gemini-6366f1" alt="LLM Providers" />
</p>

<p align="center">
  <strong>Write cold emails that actually get replies — without spam triggers, API lock-in, or privacy leaks.</strong><br/>
  Zero mandatory dependencies &bull; Runs locally in 10 seconds &bull; Dark/Light Web Studio + CLI + REST API
</p>

---

## Why ColdPilot?

Most cold-email tools are expensive black-box SaaS apps that require API keys, push your contact lists to third-party servers, and encourage spam blasts that burn your domain reputation.

**ColdPilot** flips that model:

| Capability | Typical Cold Email Script | ColdPilot |
|---|---|---|
| Setup time | `npm install` + `.env` API keys | `pip install -e . && coldpilot serve` |
| Works completely offline | No | **Yes** (deterministic engine + SQLite) |
| Local / Bring-Your-Own LLM | Hardcoded OpenAI | **Offline, Ollama, OpenAI-compatible, Gemini** |
| Pre-send spam & quality gate | None | **100-pt 5-dimension auditor + A/B ranker** |
| Opt-out & duplicate safety | Manual spreadsheet | **SQLite suppression + idempotency + rate limits** |
| Domain authentication check | Ignored | **SPF / DMARC / DKIM checker** |
| Reply triage | Manual | **8-intent classifier + auto-suppression** |
| Safe default | Accidentally blasts SMTP | **Dry-run preview ON by default** |

---

## 100-Point Audit Benchmark

Measured directly from ColdPilot's auditor engine (`python3 scripts/generate_assets.py`):

<p align="center">
  <img src="assets/audit_benchmark.png" alt="ColdPilot 100-point audit comparison" width="94%" />
</p>

- **Generic spammy draft (`43.0/100`, Grade `F`):** Caught deceptive `RE:`, `ALL-CAPS`, unresolved `{{PRODUCT}}`, link density, trigger phrases, and missing opt-out.
- **ColdPilot optimized outreach (`97.6/100`, Grade `A+`):** Crisp, personalized, mobile-scannable, single low-friction question CTA, polite opt-out line.

---

## Quickstart (10 Seconds, Zero Keys)

```bash
git clone https://github.com/bnharikrishna90-2006/coldpilot.git
cd coldpilot
python3 -m pip install -e .

# 1. Run the offline end-to-end demo
coldpilot demo

# 2. Launch the interactive Web Studio UI (dark & light mode)
coldpilot serve --port 8765
```

Open `http://127.0.0.1:8765` and click **Load Demo Campaign** in the sidebar to explore every tab immediately.

Or run with Docker:

```bash
docker compose up --build
```

---

## Architecture

```mermaid
flowchart LR
    CSV["User CSV Contacts\n(No Scraping)"] --> VAL["Lead Hygiene\nRFC Check + Dedup\nRole/Disposable Warn"]
    VAL --> GEN["3-Step Sequence Generator\nOffline | Ollama | OpenAI | Gemini"]
    GEN --> AUD["100-Pt Auditor\nSpam / Personalization\nReadability / CTA / Compliance"]
    AUD --> DB[("Local SQLite\n(WAL Mode)")]
    DB --> SAFE["Safety Gate\nSuppression + Idempotency\nHourly/Daily Rate Limits\nDry-Run Default"]
    SAFE --> OUT["EML / CSV / JSON Export\nor Explicit STARTTLS SMTP"]
    REP["Incoming Reply"] --> CLS["8-Intent Classifier\nAuto-Suppress Opt-Outs/Bounces"]
    CLS --> DB
```

---

## CLI Cheat Sheet

```bash
# Generate a 3-step personalized sequence with ranked A/B subjects
coldpilot generate \
  --playbook internship_outreach \
  --tone technical \
  --name "Maya Patel" \
  --company "Synopsys" \
  --role "Software Engineering" \
  --topic "EDA reliability" \
  --hook "your verification pipeline engineering blog post" \
  --sender "B N Harikrishna" \
  --link "https://github.com/bnharikrishna90-2006"

# Audit any email draft (exits 1 if critical issue or score < 75)
coldpilot audit --subject "Quick note on Acme" --body-file draft.txt

# Validate, deduplicate, and import a CSV contact list
coldpilot import-leads examples/sample_leads.csv

# Classify an incoming reply & check auto-suppression signal
coldpilot classify-reply --text "Please unsubscribe me from follow-ups."

# Check SPF / DMARC / DKIM records (pass --offline for syntax/checklist only)
coldpilot dns-check --domain example.com --selector google

# Export saved drafts to CSV, JSON, or RFC-compliant .eml files (with List-Unsubscribe header)
coldpilot export --format eml --out-dir exports
```

---

## Built-In Playbooks (5 × 3-Step Sequences)

| Playbook ID | Best For | Cadence |
|---|---|---|
| `internship_outreach` | Hiring managers, engineers, and mentors for internships | Day 0 → Day +4 → Day +10 |
| `research_collab` | Professors, PhDs, and research labs | Day 0 → Day +5 → Day +12 |
| `b2b_value` | Compliant, value-first founder / product outreach | Day 0 → Day +4 → Day +9 |
| `oss_partnership` | Open-source maintainer PR & collaboration proposals | Day 0 → Day +5 → Day +11 |
| `recruiter_intro` | Direct, skimmable technical recruiter intros | Day 0 → Day +4 → Day +10 |

All playbooks support **4 tones** (`concise`, `technical`, `warm`, `executive`) and return **3 A/B subject variants** ranked automatically by the auditor.

---

## Optional LLM Providers

ColdPilot works 100% offline out of the box (`--provider offline`). To enable live LLM rewriting, export any provider env var and pass `--provider ollama|openai|gemini`:

```bash
# Local privacy-first Ollama
export OLLAMA_MODEL=llama3.2
coldpilot generate --provider ollama ...

# Any OpenAI-compatible API (OpenAI, Groq, DeepSeek, Together, LM Studio, vLLM)
export OPENAI_API_KEY="sk-..."
export OPENAI_BASE_URL="https://api.openai.com/v1"
export OPENAI_MODEL="gpt-4o-mini"

# Google Gemini API
export GEMINI_API_KEY="..."
export GEMINI_MODEL="gemini-2.0-flash"
```

Every response explicitly reports `provider_used` so you always know whether output came from a live model or the offline engine.

---

## REST API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service status & version |
| `GET` | `/api/playbooks` | List all 5 outreach playbooks |
| `POST` | `/api/generate` | Generate 3-step sequence + A/B subject ranking (optional save) |
| `POST` | `/api/audit` | Run 100-point spam & quality audit |
| `POST` | `/api/rank-subjects` | Score and rank multiple subject lines |
| `GET` / `POST` | `/api/leads` · `/api/leads/import` | List leads or import & validate CSV |
| `GET` / `POST` | `/api/suppression` | View or add opt-out addresses |
| `POST` | `/api/classify-reply` | Classify reply intent & auto-suppress opt-outs/bounces |
| `GET` | `/api/dns-check?domain=...&selector=...` | Inspect SPF, DMARC, and DKIM TXT records |
| `POST` | `/api/send-preview` | Dry-run safe preview (checks suppression + idempotency) |
| `GET` | `/api/analytics` · `/api/drafts` | Campaign KPIs & saved drafts |
| `POST` | `/api/demo/load` | Populate local SQLite with sample demo data |

---

## Responsible Use & Guardrails

- **No scraping:** You supply your own contact CSV.
- **No spam evasion or spoofing:** Deceptive `Re:`/`Fwd:` subjects and missing opt-out footers are actively penalized.
- **Dry-run by default:** No email ever leaves your machine without explicit SMTP credentials and `confirm_send=True`.
- **Permanent suppression:** Unsubscribes and bounces are stored in SQLite and block future sends automatically.

---

## Project Structure

```text
coldpilot/
├── assets/
│   ├── banner.svg                # Custom vector hero banner
│   └── audit_benchmark.png       # Measured 100-pt auditor chart
├── examples/sample_leads.csv     # Sample CSV showing hygiene checks & dedup
├── scripts/generate_assets.py    # Reproducible chart generator
├── src/coldpilot/
│   ├── auditor.py                # 100-pt 5-dimension auditor + Flesch readability
│   ├── cli.py                    # Full CLI (`coldpilot`)
│   ├── dns_audit.py              # SPF / DMARC / DKIM checker
│   ├── generator.py              # 3-step sequence + A/B subject ranker
│   ├── leads.py                  # BOM-safe CSV validator & deduper
│   ├── llm.py                    # Offline / Ollama / OpenAI / Gemini adapters
│   ├── replies.py                # 8-intent reply classifier + auto-suppress
│   ├── sender.py                 # Dry-run-safe idempotent sender & EML exporter
│   ├── server.py                 # Zero-dependency REST API & static file server
│   ├── storage.py                # SQLite WAL persistence
│   ├── templates.py              # 5 high-signal outreach playbooks
│   └── web/static/               # Dark/Light Web Studio UI (HTML/CSS/JS)
└── tests/                        # 11 unit & in-process HTTP API tests
```

## Roadmap

- [ ] Multilingual readability scoring & GDPR/CASL footer presets
- [ ] Optional IMAP reply-sync watcher (local-only, read-only)
- [ ] Anthropic & llama.cpp provider adapters
- [ ] Custom user-editable playbook YAML loader
- [ ] One-click CSV campaign mail-merge export for Thunderbird / Gmail drafts

## Contributing

Contributions, playbooks, and audit rules are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md).

If ColdPilot helped you land an interview, collaborator, or reply, **consider giving it a star ⭐** — it helps more developers discover local-first outreach tools.

## License

Released under the [MIT License](LICENSE).
