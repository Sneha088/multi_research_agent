/* Multi-Agent Research System — app.js */

// ── Pipeline step definitions ──────────────────────────────────────
const STEPS = [
  { id: 1, name: "PlannerAgent",  icon: "🧠", desc: "Decompose query" },
  { id: 2, name: "SearchAgent",   icon: "🔍", desc: "Fetch papers"    },
  { id: 3, name: "ReaderAgent",   icon: "📖", desc: "Analyze papers"  },
  { id: 4, name: "ReportAgent",   icon: "📝", desc: "Generate report" },
  { id: 5, name: "CriticAgent",   icon: "⚖️", desc: "Peer review"    },
  { id: 6, name: "ImproverAgent", icon: "🔧", desc: "Refine report"   },
];

// ── State ─────────────────────────────────────────────────────────
let currentJobId = null;
let currentSSE   = null;
let stepStates   = {};

// ── DOM refs ───────────────────────────────────────────────────────
const form        = document.getElementById("search-form");
const queryInput  = document.getElementById("query-input");
const runBtn      = document.getElementById("run-btn");
const logPanel    = document.getElementById("log-panel");
const reportPanel = document.getElementById("report-panel");
const toastBox    = document.getElementById("toasts");

// ── Init ───────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  buildStepsList();
  loadPastReports();
  setupTabs();

  if (form) form.addEventListener("submit", handleSubmit);

  const copyBtn = document.getElementById("copy-btn");
  if (copyBtn) copyBtn.addEventListener("click", copyReport);

  const downloadBtn = document.getElementById("download-btn");
  if (downloadBtn) downloadBtn.addEventListener("click", downloadReport);
});

// ── Tabs ──────────────────────────────────────────────────────────
function setupTabs() {
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${target}`)?.classList.add("active");
    });
  });
}

function switchTab(name) {
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
  document.querySelector(`[data-tab="${name}"]`)?.classList.add("active");
  document.getElementById(`tab-${name}`)?.classList.add("active");
}

// ── Steps ─────────────────────────────────────────────────────────
function buildStepsList() {
  const list = document.getElementById("steps-list");
  if (!list) return;

  list.innerHTML = "";
  stepStates = {};

  STEPS.forEach(s => {
    stepStates[s.id] = "idle";

    const el = document.createElement("div");
    el.className = "step-item";
    el.id = `step-${s.id}`;
    el.innerHTML = `
      <div class="step-icon">${s.icon}</div>
      <div class="step-info">
        <div class="step-name">${s.name}</div>
        <div class="step-desc" id="step-desc-${s.id}">${s.desc}</div>
      </div>
      <div class="step-spinner"></div>`;
    list.appendChild(el);
  });
}

function setStep(stepNum, state, desc) {
  const el = document.getElementById(`step-${stepNum}`);
  if (!el) return;

  el.className = "step-item" +
    (state === "active" ? " active" :
     state === "done"   ? " done" :
     state === "error"  ? " error-state" : "");

  if (desc) {
    const d = document.getElementById(`step-desc-${stepNum}`);
    if (d) d.textContent = desc;
  }

  stepStates[stepNum] = state;
}

function resetSteps() {
  STEPS.forEach(s => setStep(s.id, "idle", s.desc));
}

// ── Log terminal ──────────────────────────────────────────────────
function appendLog(type, msg) {
  if (!logPanel) return;

  const div = document.createElement("div");
  div.className = `log-line log-${type}`;
  const ts = new Date().toLocaleTimeString("en-US", { hour12: false });

  div.innerHTML = `<span class="log-prefix">[${ts}]</span>${escHtml(msg)}`;
  logPanel.appendChild(div);
  logPanel.scrollTop = logPanel.scrollHeight;
}

function clearLog() {
  if (logPanel) logPanel.innerHTML = "";
}

// ── Submit query ───────────────────────────────────────────────────
async function handleSubmit(e) {
  e.preventDefault();

  if (runBtn?.disabled) return;

  const query = queryInput.value.trim();
  if (!query) return;

  if (currentSSE) {
    currentSSE.close();
    currentSSE = null;
  }

  resetSteps();
  clearLog();

  document.getElementById("idle-state")?.style.setProperty("display", "none");
  document.getElementById("running-state")?.style.setProperty("display", "block");
  document.getElementById("report-section")?.style.setProperty("display", "none");

  switchTab("live");
  setRunning(true);

  appendLog("system", `Starting research: "${query}"`);

  try {
    const fd = new FormData();
    fd.append("query", query);

    const res = await fetch("/research", { method: "POST", body: fd });

    let data;
    try {
      data = await res.json();
    } catch {
      appendLog("error", "Invalid server response");
      setRunning(false);
      return;
    }

    if (!res.ok || data.error) {
      appendLog("error", data.error || "Server error");
      setRunning(false);
      return;
    }

    currentJobId = data.job_id;
    appendLog("system", `Job started: ${currentJobId}`);

    openSSE(currentJobId);

  } catch (err) {
    appendLog("error", `Connection error: ${err.message}`);
    setRunning(false);
  }
}

// ── SSE stream ────────────────────────────────────────────────────
function openSSE(jobId) {
  const sse = new EventSource(`/stream/${jobId}`);
  currentSSE = sse;

  const handle = (type, e) => {
    const msg = e.data;
    if (!msg) return;

    if (type === "step") {
      const parts = msg.split(":");
      const stepNum = parseInt(parts[0]);
      const agentName = parts[1] || "";
      const desc = parts.slice(2).join(":");

      setStep(stepNum, "active", desc);
      appendLog("step", `▶ ${agentName}: ${desc}`);

    } else if (type === "step_done") {
      const parts = msg.split(":");
      const stepNum = parseInt(parts[0]);
      const info = parts.slice(1).join(":");

      setStep(stepNum, "done", info);
      appendLog("done", `✓ Step ${stepNum}: ${info}`);

    } else if (type === "warn") {
      appendLog("warn", `⚠ ${msg}`);

    } else if (type === "error") {
      appendLog("error", `✗ ${msg}`);
      STEPS.forEach(s => {
        if (stepStates[s.id] === "active") setStep(s.id, "error");
      });

      setRunning(false);
      sse.close();

      // Try loading report even on error — backend may have saved a partial result
      if (currentJobId) {
        loadReport(currentJobId).then(loaded => {
          if (loaded) {
            showToast("Research completed with warnings — report available.", "warn");
          } else {
            showToast("Research failed: " + msg, "error");
          }
        });
      } else {
        showToast("Research failed: " + msg, "error");
      }

    } else if (type === "done") {
      appendLog("done", `✅ ${msg}`);
      sse.close();

      setRunning(false);
      // Mark all still-active steps as done
      STEPS.forEach(s => {
        if (stepStates[s.id] === "active") setStep(s.id, "done");
      });
      loadReport(currentJobId);
      loadPastReports();
      showToast("Research complete!", "success");

    } else if (type === "info") {
      appendLog("info", `ℹ ${msg}`);
    }
  };

  ["step", "step_done", "warn", "error", "done", "info"]
    .forEach(ev => sse.addEventListener(ev, e => handle(ev, e)));

  // Stop reconnecting if stream 404s (job done/GC'd) or too many retries
  let reconnectAttempts = 0;
  sse.onerror = () => {
    sse.close();
    reconnectAttempts++;
    if (reconnectAttempts > 5) {
      appendLog("warn", "Stream ended.");
      setRunning(false);
      return;
    }
    appendLog("warn", "Stream disconnected. Reconnecting...");
    setTimeout(async () => {
      // Only reconnect if job is still running
      if (!currentJobId) return;
      const check = await fetch(`/report/${currentJobId}`).catch(() => null);
      if (!check || !check.ok) { setRunning(false); return; }
      const jobData = await check.json().catch(() => ({}));
      if (jobData.status === "done" || jobData.status === "error") {
        if (jobData.report) loadReport(currentJobId);
        setRunning(false);
        return;
      }
      openSSE(currentJobId);
    }, 2000);
  };
}

// ── Load report ───────────────────────────────────────────────────
async function loadReport(jobId) {
  try {
    const res = await fetch(`/report/${jobId}`);
    if (!res.ok) return false;
    const data = await res.json();

    if (data.report) {
      renderReport(data);
      switchTab("report");
      loadPastReports();
      return true;
    }
  } catch (err) {
    console.warn("loadReport error:", err);
  }
  return false;
}

async function loadPastReports() {
  const list = document.getElementById("reports-list");
  if (!list) return;

  try {
    const res = await fetch("/reports");
    const data = await res.json();
    
    if (data.reports && data.reports.length > 0) {
      list.innerHTML = "";
      data.reports.forEach(r => {
        const item = document.createElement("div");
        item.className = "report-item";
        item.innerHTML = `
          <div class="report-item-icon">📄</div>
          <div class="report-item-info">
            <div class="report-item-name">${r.name}</div>
            <div class="report-item-meta">${r.modified}</div>
          </div>
        `;
        item.addEventListener("click", () => loadReportFile(r.name));
        list.appendChild(item);
      });
    }
  } catch (err) {
    console.warn("Failed to load past reports", err);
  }
}

async function loadReportFile(filename) {
  try {
    const res = await fetch(`/report-file/${filename}`);
    const data = await res.json();
    
    if (data.content) {
      renderReport({ report: data.content, score: 0, papers_count: 0 });
      document.getElementById("badge-score").textContent = "⭐ Score: N/A";
      document.getElementById("badge-papers").textContent = "📄 Past Report";
      switchTab("report");
    }
  } catch (err) {
    showToast("Failed to load report", "error");
  }
}

let currentReportMd = "";

function renderReport(data) {
  currentReportMd = data.report || "";

  document.getElementById("report-section")?.style.setProperty("display", "block");

  const score = data.score || 0;
  document.getElementById("score-fill").style.width = `${score * 10}%`;
  document.getElementById("score-num").textContent = `${score}/10`;

  document.getElementById("badge-score").textContent = `⭐ Score: ${score}/10`;
  document.getElementById("badge-papers").textContent = `📄 ${data.papers_count} papers`;

  const html = marked.parse(currentReportMd, { mangle: false, headerIds: false });
  document.getElementById("report-body").innerHTML = html;

  if (window.hljs) {
    document.querySelectorAll("pre code").forEach(el => hljs.highlightElement(el));
  }
}

// ── Copy / Download ─────────────────────────────────────────────
function copyReport() {
  if (!currentReportMd) return;

  navigator.clipboard.writeText(currentReportMd).then(() => {
    showToast("Report copied!", "success");
  });
}

function downloadReport() {
  if (!currentReportMd) return;

  const blob = new Blob([currentReportMd], { type: "text/markdown" });
  const a = document.createElement("a");

  a.href = URL.createObjectURL(blob);
  a.download = `research_report_${Date.now()}.md`;
  a.click();
}

// ── Helpers ─────────────────────────────────────────────────────
function setRunning(running) {
  if (!runBtn) return;
  runBtn.disabled = running;
  runBtn.classList.toggle("loading", running);
}

function showToast(msg, type = "info") {
  if (!toastBox) return;

  const t = document.createElement("div");
  t.className = `toast ${type}`;
  t.textContent = msg;

  toastBox.appendChild(t);
  setTimeout(() => t.remove(), 3000);
}

function escHtml(s) {
  return String(s)
    .replace(/&/g,"&amp;")
    .replace(/</g,"&lt;")
    .replace(/>/g,"&gt;");
}

// ── Close SSE on exit ─────────────────────────────────────────────
window.addEventListener("beforeunload", () => {
  if (currentSSE) currentSSE.close();
});