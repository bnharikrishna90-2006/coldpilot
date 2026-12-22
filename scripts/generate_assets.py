#!/usr/bin/env python3
"""Generate real README visual charts directly from ColdPilot's auditor engine."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from coldpilot.auditor import audit_email
from coldpilot.generator import generate_sequence


def main() -> int:
    out_dir = Path("assets")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Real audit scores: generic spammy email vs ColdPilot-generated outreach
    spammy = audit_email(
        "RE: URGENT!! FREE DEAL!! 100% GUARANTEED REPLY",
        "Dear friend, I hope this email finds you well. ACT NOW!! Click here "
        "http://a.example http://b.example http://c.example for an incredible deal on {{PRODUCT}}!! "
        "I am amazing and I want to tell you about my synergy and limited time bonus offer!",
        recipient_name="Maya Patel",
        company="Synopsys",
        personalization_hook="verification pipeline",
    )
    bundle = generate_sequence(
        recipient_name="Maya Patel",
        company="Synopsys",
        role="Software Engineering",
        topic="EDA reliability",
        personalization_hook="your verification pipeline engineering blog post",
        proof_point="Built CISHA-SAGIN with 20 passing CI tests and reproducible benchmarks.",
        sender_name="B N Harikrishna",
        sender_link="https://github.com/bnharikrishna90-2006",
        playbook_id="internship_outreach",
        tone="technical",
    )
    good = bundle.steps[0].audit

    dims = ["spam_safety", "personalization", "brevity_readability", "subject_cta", "compliance"]
    labels = ["Spam\nSafety", "Personalization\nDepth", "Brevity &\nReadability", "Subject &\nCTA", "Compliance\nHygiene"]
    spam_vals = [spammy.dimensions[d] for d in dims]
    good_vals = [good["dimensions"][d] for d in dims]

    plt.rcParams.update({"figure.facecolor": "#0b1020", "axes.facecolor": "#121a30", "text.color": "#e8eefc"})
    x = np.arange(len(labels))
    w = 0.36

    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    b1 = ax.bar(x - w / 2, spam_vals, width=w, color="#ef4444", label=f"Generic Spammy Draft ({spammy.total_score:.1f}/100, {spammy.grade})")
    b2 = ax.bar(x + w / 2, good_vals, width=w, color="#22c55e", label=f"ColdPilot Optimized ({good['total_score']:.1f}/100, {good['grade']})")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, color="#cbd5e1", fontsize=10)
    ax.set_ylim(0, 27)
    ax.set_ylabel("Score (out of 20)", color="#cbd5e1")
    ax.tick_params(colors="#94a3b8")
    ax.grid(axis="y", color="#253356", alpha=0.6)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        ax.spines[spine].set_color("#334155")

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.5, f"{h:.1f}", ha="center", va="bottom", color="#f8fafc", fontsize=9, fontweight="bold")

    ax.set_title("ColdPilot 100-Point Audit: Generic Draft vs. Optimized Sequence (Measured Engine Output)", fontsize=11.5, fontweight="bold", pad=14)
    ax.legend(facecolor="#18223d", edgecolor="#334155", labelcolor="#e8eefc", loc="upper center", ncol=2, bbox_to_anchor=(0.5, 0.99))
    fig.tight_layout()
    chart_path = out_dir / "audit_benchmark.png"
    fig.savefig(chart_path, dpi=160)
    plt.close(fig)

    print(f"Generated {chart_path}")
    print(f"  Spammy: {spammy.total_score:.1f}/100 ({spammy.grade})")
    print(f"  Good:   {good['total_score']:.1f}/100 ({good['grade']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
