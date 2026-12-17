"use strict";

const $ = (id) => document.getElementById(id);
const faDigits = (value) => String(value).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// Calls the API, asking once for the key when the server requires one.
async function api(path, options = {}, retry = true) {
  const headers = { ...(options.headers || {}) };
  const key = localStorage.getItem("apiKey");
  if (key) headers["X-API-Key"] = key;
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401 && retry) {
    const entered = prompt("کلید API این سرور را وارد کنید:");
    if (entered) {
      localStorage.setItem("apiKey", entered.trim());
      return api(path, options, false);
    }
  }
  if (!response.ok) {
    let detail = `خطای ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch (_) { /* not JSON */ }
    throw new Error(detail);
  }
  return response.status === 204 ? null : response.json();
}

async function loadStatus() {
  try {
    const health = await api("/api/health");
    $("status").textContent = health.model ? health.model : "فقط جست‌وجو";
    $("status").title = health.hybrid_search ? "جست‌وجوی ترکیبی: BM25 و embedding" : "جست‌وجوی کلیدواژه‌ای: BM25";
  } catch (_) {
    $("status").textContent = "سرور در دسترس نیست";
  }
}

// ---- documents ----

async function loadDocuments() {
  const docs = await api("/api/documents");
  const list = $("doc-list");
  list.innerHTML = "";
  $("doc-empty").hidden = docs.length > 0;
  for (const doc of docs) {
    const item = document.createElement("li");
    item.innerHTML = `
      <div>
        <bdi class="name">${escapeHtml(doc.title)}</bdi>
        <span class="info">${faDigits(doc.chunks)} بخش · <bdi>${escapeHtml(doc.filename)}</bdi></span>
      </div>
      <button type="button" aria-label="حذف ${escapeHtml(doc.title)}">حذف</button>`;
    item.querySelector("button").addEventListener("click", async () => {
      if (!confirm(`«${doc.title}» حذف شود؟`)) return;
      await api(`/api/documents/${doc.id}`, { method: "DELETE" });
      loadDocuments();
    });
    list.appendChild(item);
  }
}

async function upload(files) {
  const status = $("upload-status");
  for (const file of files) {
    status.textContent = `در حال پردازش «${file.name}»…`;
    const form = new FormData();
    form.append("file", file);
    try {
      const doc = await api("/api/documents", { method: "POST", body: form });
      status.textContent = `«${doc.title}» اضافه شد (${faDigits(doc.chunks)} بخش).`;
    } catch (error) {
      status.textContent = `«${file.name}»: ${error.message}`;
    }
  }
  loadDocuments();
}

function setupUpload() {
  const drop = $("upload-form");
  const input = $("file");
  $("pick").addEventListener("click", () => input.click());
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter") input.click(); });
  input.addEventListener("change", () => { upload([...input.files]); input.value = ""; });
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => {
    e.preventDefault();
    drop.classList.remove("over");
    upload([...e.dataTransfer.files]);
  });
}

// ---- questions ----

function renderAnswer(result) {
  const text = $("answer-text");
  text.classList.remove("error");
  // Escape first, then turn [n] citations into links to the matching source.
  text.innerHTML = escapeHtml(result.answer).replace(/\[(\d{1,2})\]/g, (match, n) =>
    result.sources.some((s) => s.index === Number(n))
      ? `<a href="#source-${n}" class="cite" data-n="${n}">${faDigits(n)}</a>`
      : match);

  const modes = { llm: result.model ? `پاسخ از ${result.model}` : "", search: "حالت جست‌وجو، بدون مدل زبانی", empty: "" };
  $("answer-meta").textContent = modes[result.mode] || "";

  const sources = $("sources");
  sources.innerHTML = "";
  $("sources-title").hidden = result.sources.length === 0;
  for (const source of result.sources) {
    const item = document.createElement("li");
    item.id = `source-${source.index}`;
    const excerpt = source.text.length > 500 ? `${source.text.slice(0, 500)}…` : source.text;
    item.innerHTML = `
      <div class="head"><span class="num">${faDigits(source.index)}</span><bdi>${escapeHtml(source.title)}</bdi></div>
      <p class="excerpt">${escapeHtml(excerpt)}</p>`;
    sources.appendChild(item);
  }
  $("answer").hidden = false;
}

async function ask(question) {
  const button = $("ask-button");
  button.disabled = true;
  button.textContent = "در حال جست‌وجو…";
  try {
    renderAnswer(await api("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }));
  } catch (error) {
    $("answer").hidden = false;
    $("answer-text").textContent = error.message;
    $("answer-text").classList.add("error");
    $("answer-meta").textContent = "";
    $("sources").innerHTML = "";
    $("sources-title").hidden = true;
  } finally {
    button.disabled = false;
    button.textContent = "بپرس";
  }
}

function setupAsk() {
  const field = $("question");
  $("ask-form").addEventListener("submit", (e) => {
    e.preventDefault();
    if (field.value.trim()) ask(field.value.trim());
  });
  field.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("ask-form").requestSubmit();
  });
  $("sources").parentElement.addEventListener("click", (e) => {
    const cite = e.target.closest(".cite");
    if (!cite) return;
    e.preventDefault();
    const target = $(`source-${cite.dataset.n}`);
    target.scrollIntoView({ behavior: "smooth", block: "nearest" });
    target.classList.add("flash");
    setTimeout(() => target.classList.remove("flash"), 1200);
  });

  // A link like /?q=... asks right away, so a question can be shared.
  const shared = new URLSearchParams(location.search).get("q");
  if (shared) {
    field.value = shared;
    ask(shared);
  }
}

setupUpload();
setupAsk();
loadStatus();
loadDocuments().catch((error) => { $("upload-status").textContent = error.message; });
