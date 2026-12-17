/* CREATORIGEMBOOK — UI (vanilla JS, sem build) */
"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

let pollTimer = null;
let activeJobKind = null; // "generation" | "test"

// ---------- abas ----------
$$(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".tab").forEach((b) => b.classList.remove("active"));
    $$(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $("#tab-" + btn.dataset.tab).classList.add("active");
    if (btn.dataset.tab === "galeria") loadGallery();
    if (btn.dataset.tab === "status") loadStatusTab();
  });
});

// ---------- config ----------
async function loadConfig() {
  const resp = await fetch("/api/config");
  const data = await resp.json();
  const themeSel = $("#gen-theme");
  data.themes.forEach((t) => {
    const opt = document.createElement("option");
    opt.value = t.key;
    opt.textContent = `${t.name} (${t.key})`;
    themeSel.appendChild(opt);
  });
  const methodSel = $("#gen-method");
  data.lineart_methods.forEach((m) => {
    const opt = document.createElement("option");
    opt.value = m;
    opt.textContent = m;
    if (m === data.defaults.lineart_method) opt.selected = true;
    methodSel.appendChild(opt);
  });
  $("#gen-pages").value = data.defaults.pages;
}

// ---------- status / polling ----------
async function fetchStatus() {
  const resp = await fetch("/api/status");
  return resp.json();
}

function renderJob(job) {
  if (!job) return;
  const isGen = job.kind === "generation";
  const box = isGen ? $("#gen-progress") : $("#test-progress");
  const label = isGen ? $("#gen-label") : $("#test-label");
  const logEl = isGen ? $("#gen-log") : $("#test-log");

  box.classList.remove("hidden");
  logEl.classList.remove("hidden");
  logEl.textContent = job.log.join("\n");
  logEl.scrollTop = logEl.scrollHeight;

  if (isGen && job.total > 0) {
    const pct = Math.round((job.current / job.total) * 100);
    $("#gen-bar").style.width = pct + "%";
    label.textContent = `página ${job.current}/${job.total} — ${job.label}`;
  } else if (job.status === "running") {
    label.textContent = `executando: ${job.label}`;
  } else if (job.status === "done") {
    label.innerHTML = `✅ concluído: ${job.label} <span class="badge">exit 0</span>`;
    if (isGen) $("#gen-bar").style.width = "100%";
  } else if (job.status === "error") {
    label.innerHTML = `❌ falhou: ${job.label} <span class="badge err">exit ${job.exit_code}</span>`;
  }
}

function startPolling() {
  if (pollTimer) return;
  pollTimer = setInterval(async () => {
    let status;
    try {
      status = await fetchStatus();
    } catch (e) {
      return; // servidor caiu — para de polular
    }
    renderJob(status.job);
    updateSysPill(status);
    if (!status.busy) {
      clearInterval(pollTimer);
      pollTimer = null;
      activeJobKind = null;
      setButtonsEnabled(true);
      if (status.job && status.job.kind === "generation") {
        loadGallery();
        $("#sys-status").textContent = "geração concluída";
      }
    }
  }, 1000);
}

function setButtonsEnabled(on) {
  $("#gen-submit").disabled = !on;
  $$(".test-btn").forEach((b) => (b.disabled = !on));
}

async function updateSysPill(status) {
  const pill = $("#sys-status");
  if (status.busy) {
    pill.textContent = "trabalhando…";
    pill.className = "pill";
  }
}

// ---------- gerar ----------
$("#gen-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const body = {
    theme: $("#gen-theme").value,
    pages: parseInt($("#gen-pages").value, 10) || 1,
    title: $("#gen-title").value,
    lineart_method: $("#gen-method").value,
  };
  const resp = await fetch("/api/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (resp.status === 409) {
    alert("Já existe uma geração ou teste em andamento. Aguarde terminar.");
    return;
  }
  if (!resp.ok) {
    alert("Falha ao iniciar geração (HTTP " + resp.status + ")");
    return;
  }
  $("#gen-log").classList.remove("hidden");
  $("#gen-log").textContent = "enfileirado…\n";
  activeJobKind = "generation";
  setButtonsEnabled(false);
  startPolling();
});

// ---------- galeria ----------
async function loadGallery() {
  const grid = $("#gallery-grid");
  try {
    const resp = await fetch("/api/books");
    const books = await resp.json();
    if (!books.length) {
      grid.innerHTML = '<p class="muted">Nenhum livro gerado ainda — use a aba Gerar.</p>';
      return;
    }
    grid.innerHTML = "";
    books.forEach((b) => {
      const card = document.createElement("div");
      card.className = "card";
      const img = document.createElement("img");
      img.src = b.thumb_url;
      img.alt = b.title;
      img.loading = "lazy";
      img.onerror = () => { img.style.display = "none"; };
      const body = document.createElement("div");
      body.className = "body";
      const title = document.createElement("div");
      title.className = "title";
      title.textContent = b.title;
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = b.name;
      const actions = document.createElement("div");
      actions.className = "actions";
      actions.innerHTML = b.has_pdf
        ? `<a class="btn-pdf" href="${b.pdf_url}" target="_blank">Abrir PDF</a>
           <button type="button" data-open="${b.name}">Abrir pasta</button>`
        : `<button type="button" data-open="${b.name}">Abrir pasta</button>
           <span class="muted">sem PDF</span>`;
      body.append(title, meta, actions);
      card.append(img, body);
      grid.appendChild(card);
    });
    grid.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await fetch(`/api/book/${encodeURIComponent(btn.dataset.open)}/open`, { method: "POST" });
      });
    });
  } catch (e) {
    grid.innerHTML = '<p class="muted">Erro ao carregar a galeria.</p>';
  }
}
$("#gallery-reload").addEventListener("click", loadGallery);

// ---------- testes ----------
$$(".test-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const resp = await fetch("/api/tests", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ suite: btn.dataset.suite }),
    });
    if (resp.status === 409) {
      alert("Já existe um trabalho em andamento. Aguarde terminar.");
      return;
    }
    if (!resp.ok) {
      alert("Suite inválida (HTTP " + resp.status + ")");
      return;
    }
    $("#test-log").classList.remove("hidden");
    $("#test-progress").classList.remove("hidden");
    $("#test-log").textContent = "enfileirado…\n";
    activeJobKind = "test";
    setButtonsEnabled(false);
    startPolling();
  });
});

// ---------- status tab ----------
async function loadStatusTab() {
  const status = await fetchStatus();
  const info = $("#status-info");
  const job = status.job;
  const cards = [
    ["Servidor", "local (127.0.0.1:5000)"],
    ["Fila", status.busy ? "ocupada" : "livre"],
    ["Último trabalho", job ? `${job.kind}: ${job.label}` : "nenhum"],
    ["Resultado", job ? `${job.status} (exit ${job.exit_code ?? "—"})` : "—"],
    ["Finalizado", job && job.finished_at ? job.finished_at : "—"],
  ];
  info.innerHTML = cards
    .map(([k, v]) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div></div>`)
    .join("");
  const logEl = $("#status-log");
  logEl.textContent = job && job.log.length ? job.log.join("\n") : "sem execuções nesta sessão do servidor.";
  logEl.scrollTop = logEl.scrollHeight;
}

// ---------- boot ----------
(async function boot() {
  await loadConfig();
  const status = await fetchStatus();
  updateSysPill(status);
  if (status.busy) {
    renderJob(status.job);
    setButtonsEnabled(false);
    startPolling();
  } else {
    $("#sys-status").textContent = "pronto";
    $("#sys-status").className = "pill ok";
  }
})();
