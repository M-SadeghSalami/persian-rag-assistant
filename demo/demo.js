/*
 * Demo mode for GitHub Pages: answers the page's /api calls in the browser
 * from data.json (the two sample documents), the way the server answers
 * when no language model is configured. Loaded before app.js.
 */
(function () {
  "use strict";

  const realFetch = window.fetch.bind(window);
  const ready = realFetch("data.json")
    .then((response) => response.json())
    .then((data) => ({ data, index: window.DemoSearch.createIndex(data) }));

  const READ_ONLY = "در این نسخه‌ی نمایشی اسناد ثابت‌اند. برای بارگذاری اسناد خودتان، برنامه را با Docker اجرا کنید.";

  function json(body, status = 200) {
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  }

  // RAGService.ask() in search mode.
  function ask(question, data, index) {
    question = question.trim();
    if (!data.chunks.length) return { answer: data.messages.no_documents, sources: [], mode: "empty", model: null };
    const hits = index.search(question, data.top_k);
    if (!hits.length) return { answer: data.messages.nothing_found, sources: [], mode: "empty", model: null };
    const sources = hits.map((h, i) => ({
      index: i + 1, doc_id: h.doc_id, title: h.title, text: h.text, score: Math.round(h.score * 1e4) / 1e4,
    }));
    return { answer: data.messages.search_only, sources, mode: "search", model: null };
  }

  async function handle(path, options) {
    const { data, index } = await ready;
    const method = (options.method || "GET").toUpperCase();
    if (path === "/api/health") {
      return json({ status: "ok", llm: "none", model: null, hybrid_search: false, auth_required: false });
    }
    if (path === "/api/documents" && method === "GET") return json(data.documents);
    if (path.startsWith("/api/documents")) return json({ detail: READ_ONLY }, 403);
    if (path === "/api/ask" && method === "POST") return json(ask(JSON.parse(options.body).question, data, index));
    return json({ detail: "Not Found" }, 404);
  }

  window.fetch = (input, options = {}) => {
    const url = typeof input === "string" ? input : input.url;
    return url.startsWith("/api/") ? handle(url, options) : realFetch(input, options);
  };

  // Example questions under the question box, one click each.
  document.addEventListener("DOMContentLoaded", () => {
    const examples = [
      "مدت گارانتی کالاهای الکترونیکی چقدر است؟",
      "هزینه‌ی اینترنت دورکاری تا چه سقفی پرداخت می‌شود؟",
      "تا چند روز می‌توانم کالا را مرجوع کنم؟",
      "هزينه اينترنت دوركاري",
    ];
    const box = document.createElement("div");
    box.className = "demo-examples";
    box.innerHTML = '<span class="hint">نمونه:</span>';
    for (const question of examples) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = question;
      button.addEventListener("click", () => {
        document.getElementById("question").value = question;
        document.getElementById("ask-form").requestSubmit();
      });
      box.appendChild(button);
    }
    document.getElementById("ask-form").after(box);
  });
})();
