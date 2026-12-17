/* CREATORIGEMBOOK — UI (vanilla JS, sem build) */
"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const POLL_MS = 1000;
const MAX_POLL_FAILURES = 3;

let pollTimer = null;
let pollFailures = 0;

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

// ---------- helpers ----------
function setPill(text, cls) {
  const pill = $("#sys-status");
  pill.textContent = text;
  pill.className = "pill" + (cls ? " " + cls : "");
}

function badge(text, failed) {
  const el = document.createElement("span");
  el.className = "badge" + (failed ? " err" : "");
  el.textContent = text;
  return el;
}

function setButtonsEnabled(on) {
  $("#gen-submit").disabled = !on;
  $$(".test-btn").forEach((b) => (b.disabled = !on));
}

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

  // terminal states FIRST — they must not be preempted by the progress branch
  if (job.status === "done") {
    label.textContent = "";
    label.append(`✅ concluído: ${job.label} `, badge("exit 0"));
    if (isGen) $("#gen-bar").style.width = "100%";
    return;
  }
  if (job.status === "error") {
    label.textContent = "";
    label.append(`❌ falhou: ${job.label} `, badge(`exit ${job.exit_code}`, true));
    return;
  }
  if (isGen && job.total > 0) {
    const pct = Math.round((job.current / job.total) * 100);
    $("#gen-bar").style.width = pct + "%";
    label.textContent = `página ${job.current}/${job.total} — ${job.label}`;
  } else {
    label.textContent = `executando: ${job.label}`;
  }
}

function finishPill(job) {
  if (!job) {
    setPill("pronto", "ok");
  } else if (job.status === "error") {
    setPill("última execução falhou", "err");
  } else if (job.kind === "generation") {
    setPill("geração concluída", "ok");
  } else {
    setPill("testes concluídos", "ok");
  }
}

function stopPolling(reenable) {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
  pollFailures = 0;
  if (reenable) setButtonsEnabled(true);
}

function startPolling() {
  if (pollTimer) return;
  pollFailures = 0;
  pollTimer = setInterval(async () => {
    let status;
    try {
      status = await fetchStatus();
    } catch (e) {
      pollFailures += 1;
      if (pollFailures >= MAX_POLL_FAILURES) {
        // server died mid-job: stop, re-enable, tell the user
        stopPolling(true);
        setPill("sem conexão com o servidor", "err");
      }
      return;
    }
    pollFailures = 0;
    renderJob(status.job);
    if (!status.busy) {
      stopPolling(true);
      finishPill(status.job);
      if (status.job && status.job.kind === "generation") loadGallery();
    }
  }, POLL_MS);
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
  setButtonsEnabled(false); // close the double-click window immediately
  const resp = await fetch("/api/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (resp.status === 409) {
    setButtonsEnabled(true);
    alert("Já existe uma geração ou teste em andamento. Aguarde terminar.");
    return;
  }
  if (!resp.ok) {
    setButtonsEnabled(true);
    const detail = await resp.json().catch(() => ({}));
    alert("Falha ao iniciar geração: " + (detail.error || "HTTP " + resp.status));
    return;
  }
  $("#gen-log").classList.remove("hidden");
  $("#gen-log").textContent = "enfileirado…\n";
  setPill("trabalhando…");
  startPolling();
});

// ---------- galeria ----------
async function loadGallery() {
  const grid = $("#gallery-grid");
  try {
    const resp = await fetch("/api/books");
    const books = await resp.json();
    if (!books.length) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "Nenhum livro gerado ainda — use a aba Gerar.";
      grid.replaceChildren(p);
      return;
    }
    grid.replaceChildren();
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
      meta.textContent = b.date || b.name;

      const actions = document.createElement("div");
      actions.className = "actions";
      if (b.has_pdf) {
        const a = document.createElement("a");
        a.href = b.pdf_url;
        a.target = "_blank";
        a.rel = "noopener";
        a.textContent = "Abrir PDF";
        actions.appendChild(a);
      } else {
        const none = document.createElement("span");
        none.className = "muted";
        none.textContent = "sem PDF";
        actions.appendChild(none);
      }
      const openBtn = document.createElement("button");
      openBtn.type = "button";
      openBtn.textContent = "Abrir pasta";
      openBtn.addEventListener("click", async () => {
        await fetch(`/api/book/${encodeURIComponent(b.name)}/open`, { method: "POST" });
      });
      actions.appendChild(openBtn);

      body.append(title, meta, actions);
      card.append(img, body);
      grid.appendChild(card);
    });
  } catch (e) {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "Erro ao carregar a galeria.";
    grid.replaceChildren(p);
  }
}
$("#gallery-reload").addEventListener("click", loadGallery);

// ---------- testes ----------
$$(".test-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    setButtonsEnabled(false); // close the double-click window immediately
    const resp = await fetch("/api/tests", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ suite: btn.dataset.suite }),
    });
    if (resp.status === 409) {
      setButtonsEnabled(true);
      alert("Já existe um trabalho em andamento. Aguarde terminar.");
      return;
    }
    if (!resp.ok) {
      setButtonsEnabled(true);
      alert("Suite inválida (HTTP " + resp.status + ")");
      return;
    }
    $("#test-log").classList.remove("hidden");
    $("#test-progress").classList.remove("hidden");
    $("#test-log").textContent = "enfileirado…\n";
    setPill("trabalhando…");
    startPolling();
  });
});

// ---------- status tab ----------
async function loadStatusTab() {
  const info = $("#status-info");
  const logEl = $("#status-log");
  let status;
  try {
    status = await fetchStatus();
  } catch (e) {
    info.textContent = "";
    logEl.textContent = "Sem conexão com o servidor.";
    return;
  }
  const job = status.job;
  const sys = status.system || {};
  const cards = [
    ["Python", sys.python_version || "—"],
    ["Gerador", sys.gerador || "—"],
    ["Gerador pronto", sys.local ? (sys.local.pronto ? (sys.local.placa ? `sim (${sys.local.placa}, ${sys.local.memoria_gb} GB)` : "sim, no processador (mais devagar)") : sys.local.mensagem) : "—"],
    ["Servidor", "local (127.0.0.1:5000)"],
    ["Fila", status.busy ? "ocupada" : "livre"],
    ["Último trabalho", job ? `${job.kind}: ${job.label}` : "nenhum"],
    ["Resultado", job ? `${job.status} (exit ${job.exit_code ?? "—"})` : "—"],
    ["Finalizado", job && job.finished_at ? job.finished_at : "—"],
  ];
  info.replaceChildren(
    ...cards.map(([k, v]) => {
      const div = document.createElement("div");
      div.className = "stat";
      const kk = document.createElement("div");
      kk.className = "k";
      kk.textContent = k;
      const vv = document.createElement("div");
      vv.className = "v";
      vv.textContent = String(v);
      div.append(kk, vv);
      return div;
    })
  );

  const lines = job && job.log.length ? job.log : ["sem execuções nesta sessão do servidor."];
  const problems = (job ? job.log : []).filter(
    (l) => /50\d|DPI|error|failed/i.test(l)
  );
  logEl.textContent =
    (problems.length ? "— avisos/erros detectados —\n" + problems.join("\n") + "\n\n" : "") +
    lines.join("\n");
  logEl.scrollTop = logEl.scrollHeight;
}

// ---------- boot ----------
(async function boot() {
  try {
    await loadConfig();
    const status = await fetchStatus();
    if (status.busy) {
      renderJob(status.job);
      setButtonsEnabled(false);
      setPill("trabalhando…");
      startPolling();
    } else {
      finishPill(status.job);
    }
  } catch (e) {
    setPill("erro ao conectar", "err");
    setButtonsEnabled(false);
  }
})();
