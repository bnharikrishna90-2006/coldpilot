const Titles = {
  composer: "Composer & A/B Lab",
  auditor: "Spam & Quality Auditor",
  leads: "Leads & Suppression",
  replies: "Reply Classifier",
  dns: "DNS Deliverability",
  analytics: "Dashboard & Drafts",
};

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Navigation
document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.tab;
    document.getElementById(`tab-${tab}`).classList.add("active");
    document.getElementById("page-title").textContent = Titles[tab] || "ColdPilot";
    if (tab === "leads") refreshLeads();
    if (tab === "analytics") refreshAnalytics();
  });
});

document.getElementById("btn-theme").addEventListener("click", () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
});

async function runGenerate(saveDrafts) {
  try {
    const payload = {
      playbook_id: document.getElementById("gen-playbook").value,
      tone: document.getElementById("gen-tone").value,
      provider: document.getElementById("gen-provider").value,
      recipient_name: document.getElementById("gen-name").value,
      recipient_email: document.getElementById("gen-email").value,
      company: document.getElementById("gen-company").value,
      role: document.getElementById("gen-role").value,
      topic: document.getElementById("gen-topic").value,
      personalization_hook: document.getElementById("gen-hook").value,
      proof_point: document.getElementById("gen-proof").value,
      sender_name: document.getElementById("gen-sender").value,
      sender_link: document.getElementById("gen-link").value,
      save_drafts: saveDrafts,
    };
    const data = await api("/api/generate", { method: "POST", body: JSON.stringify(payload) });
    document.getElementById("ab-subjects").innerHTML = data.subject_variants
      .map((sv, i) => `<div class="pill-row"><span>${i + 1}. ${escapeHtml(sv.subject)}</span><span class="badge ${sv.score >= 85 ? "good" : "warn"}">${sv.score}/100 (${sv.grade})</span></div>`)
      .join("");
    document.getElementById("sequence-out").innerHTML = data.steps
      .map((st) => `
        <div class="step-card">
          <div class="step-head">
            <span>Step ${st.step} &bull; Day +${st.day_offset} (${escapeHtml(st.label)})</span>
            <span class="badge ${st.audit.total_score >= 85 ? "good" : "warn"}">${st.audit.total_score}/100 ${st.audit.grade}</span>
          </div>
          <div class="small muted">Subject: ${escapeHtml(st.subject)}</div>
          <div class="step-body">${escapeHtml(st.body)}</div>
          <div class="actions"><button class="btn secondary" onclick="copyText(${JSON.stringify(st.subject + "\n\n" + st.body)})">Copy Email</button></div>
        </div>`)
      .join("");
    toast(saveDrafts ? `Generated & saved 3 drafts (${data.provider_used})` : `Generated 3-step sequence (${data.provider_used})`);
  } catch (e) {
    toast(e.message);
  }
}

window.copyText = async (txt) => {
  try {
    await navigator.clipboard.writeText(txt);
    toast("Copied to clipboard!");
  } catch {
    toast("Copy failed — select manually.");
  }
};

document.getElementById("btn-generate").addEventListener("click", () => runGenerate(false));
document.getElementById("btn-generate-save").addEventListener("click", () => runGenerate(true));

async function runAudit() {
  try {
    const data = await api("/api/audit", {
      method: "POST",
      body: JSON.stringify({
        subject: document.getElementById("aud-subject").value,
        body: document.getElementById("aud-body").value,
      }),
    });
    document.getElementById("aud-score").textContent = data.total_score.toFixed(1);
    document.getElementById("aud-grade").textContent = data.grade;
    const labels = {
      spam_safety: "Spam Safety",
      personalization: "Personalization",
      brevity_readability: "Brevity & Readability",
      subject_cta: "Subject & CTA",
      compliance: "Compliance Hygiene",
    };
    document.getElementById("aud-bars").innerHTML = Object.entries(data.dimensions)
      .map(([k, v]) => `<div class="bar-row"><div class="bar-meta"><span>${labels[k] || k}</span><span>${v.toFixed(1)}/20</span></div><div class="bar-track"><div class="bar-fill" style="width:${(v / 20) * 100}%"></div></div></div>`)
      .join("");
    document.getElementById("aud-issues").innerHTML = data.issues.length
      ? data.issues.map((i) => `<div class="issue ${i.severity}"><strong>[${i.severity.toUpperCase()}]</strong> ${escapeHtml(i.message)}<div class="muted small">Fix: ${escapeHtml(i.fix)}</div></div>`).join("")
      : `<div class="pill-row"><span>Zero issues found — ready to send!</span><span class="badge good">PASS</span></div>`;
  } catch (e) {
    toast(e.message);
  }
}

document.getElementById("btn-audit").addEventListener("click", runAudit);
document.getElementById("btn-audit-good").addEventListener("click", () => {
  document.getElementById("aud-subject").value = "Quick note on Synopsys's verification pipeline";
  document.getElementById("aud-body").value =
    "Hi Maya,\n\nLooked closely at how Synopsys approaches automated verification — sharp trade-offs.\n\n" +
    "I build reliable Python/C++ systems and recently shipped an open-source multi-UAV security framework with 20 passing CI tests.\n\n" +
    "Open to a quick 10-minute chat next week?\n\nBest,\nB N Harikrishna\nhttps://github.com/bnharikrishna90-2006\n\n" +
    "No worries if this isn't relevant — reply \"stop\" and I won't follow up.";
  runAudit();
});

async function refreshLeads() {
  const [{ leads }, { suppression }] = await Promise.all([api("/api/leads"), api("/api/suppression")]);
  document.getElementById("sup-list").innerHTML = suppression.length
    ? suppression.map((s) => `<div class="pill-row"><span>${escapeHtml(s.email)}</span><span class="badge bad">${escapeHtml(s.reason)}</span></div>`).join("")
    : `<div class="muted small">Suppression list is empty.</div>`;
  document.getElementById("leads-table").innerHTML = leads.length
    ? `<table><thead><tr><th>Email</th><th>Name</th><th>Company</th><th>Hook</th><th>Status</th></tr></thead><tbody>${leads.map((l) => `<tr><td>${escapeHtml(l.email)}</td><td>${escapeHtml(l.first_name)}</td><td>${escapeHtml(l.company)}</td><td>${escapeHtml(l.hook)}</td><td><span class="badge ${l.suppressed ? "bad" : l.status === "valid" ? "good" : "warn"}">${l.suppressed ? "suppressed" : escapeHtml(l.status)}</span></td></tr>`).join("")}</tbody></table>`
    : `<div class="muted small">No leads imported yet.</div>`;
}

document.getElementById("btn-import-leads").addEventListener("click", async () => {
  try {
    const out = await api("/api/leads/import", {
      method: "POST",
      body: JSON.stringify({ csv: document.getElementById("leads-csv").value }),
    });
    document.getElementById("leads-import-out").textContent = JSON.stringify(out, null, 2);
    toast(`Imported ${out.imported} leads`);
    refreshLeads();
  } catch (e) {
    toast(e.message);
  }
});

document.getElementById("btn-suppress").addEventListener("click", async () => {
  try {
    await api("/api/suppression", {
      method: "POST",
      body: JSON.stringify({ email: document.getElementById("sup-email").value, reason: "manual_ui" }),
    });
    document.getElementById("sup-email").value = "";
    toast("Added to suppression list");
    refreshLeads();
  } catch (e) {
    toast(e.message);
  }
});

document.getElementById("btn-classify").addEventListener("click", async () => {
  try {
    const res = await api("/api/classify-reply", {
      method: "POST",
      body: JSON.stringify({
        sender_email: document.getElementById("rep-email").value,
        text: document.getElementById("rep-text").value,
        record: true,
      }),
    });
    document.getElementById("rep-out").textContent = JSON.stringify(res, null, 2);
    toast(`Intent: ${res.intent}${res.auto_suppress ? " (auto-suppressed)" : ""}`);
  } catch (e) {
    toast(e.message);
  }
});

async function runDns(live) {
  try {
    const d = encodeURIComponent(document.getElementById("dns-domain").value);
    const s = encodeURIComponent(document.getElementById("dns-selector").value || "default");
    const res = await api(`/api/dns-check?domain=${d}&selector=${s}&live=${live}`);
    document.getElementById("dns-out").textContent = JSON.stringify(res, null, 2);
  } catch (e) {
    toast(e.message);
  }
}
document.getElementById("btn-dns").addEventListener("click", () => runDns(true));
document.getElementById("btn-dns-offline").addEventListener("click", () => runDns(false));

async function refreshAnalytics() {
  const [stats, { drafts }] = await Promise.all([api("/api/analytics"), api("/api/drafts")]);
  document.getElementById("kpi-grid").innerHTML = [
    ["Total Leads", stats.leads_total],
    ["Suppressed", stats.suppressed_total],
    ["Saved Drafts", stats.drafts_total],
    ["Avg Audit Score", stats.avg_audit_score ? `${stats.avg_audit_score}/100` : "–"],
  ]
    .map(([l, v]) => `<div class="kpi"><div class="kpi-val">${v}</div><div class="kpi-lbl">${l}</div></div>`)
    .join("");
  document.getElementById("drafts-table").innerHTML = drafts.length
    ? `<table><thead><tr><th>Campaign</th><th>Recipient</th><th>Step</th><th>Subject</th><th>Score</th><th>Provider</th></tr></thead><tbody>${drafts.map((d) => `<tr><td>${escapeHtml(d.campaign)}</td><td>${escapeHtml(d.recipient_email)}</td><td>Day +${d.day_offset}</td><td>${escapeHtml(d.subject)}</td><td><span class="badge good">${d.audit_score} ${d.audit_grade}</span></td><td>${escapeHtml(d.provider_used)}</td></tr>`).join("")}</tbody></table>`
    : `<div class="muted small">No saved drafts yet. Load the Demo Campaign or click "Generate & Save Drafts".</div>`;
}

document.getElementById("btn-load-demo").addEventListener("click", async () => {
  try {
    await api("/api/demo/load", { method: "POST" });
    toast("Demo campaign loaded into local SQLite!");
    refreshLeads();
    refreshAnalytics();
  } catch (e) {
    toast(e.message);
  }
});

runAudit();
