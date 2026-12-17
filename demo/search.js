/*
 * Keyword search in the browser, for the GitHub Pages demo.
 *
 * A port of the server's search: query normalization and terms from app/text.py,
 * the FTS5 query from app/store.py, and SQLite FTS5's bm25() ranking. The chunks
 * come from data.json with the tokens FTS5 stored for them, so documents are
 * tokenized exactly as on the server; tests/test_demo.py checks that rankings match.
 *
 * Works as a browser script (window.DemoSearch) and as a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.DemoSearch = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const DIACRITICS = /[\u064b-\u065f\u0670\u0640]/g;
  const PRESENTATION_FORMS = /[\ufb50-\ufdff\ufe70-\ufeff]/;
  const WHITESPACE = /[ \t\u00a0\u200f\u200e]+/g;
  const TOKEN = /[\p{L}\p{N}]+/gu; // Python's [^\W_]+: letters and numbers
  const K1 = 1.2; // FTS5 bm25() constants
  const B = 0.75;

  function createIndex(data) {
    const charMap = new Map(Object.entries(data.char_map));
    const fold = new Map(Object.entries(data.fts5.fold));
    const separators = new Set(data.fts5.separators);
    const stopwords = new Set(data.stopwords);
    const rows = data.chunks;
    const avgdl = rows.reduce((total, row) => total + row.tokens.length, 0) / rows.length;

    // text.normalize()
    function normalize(text) {
      if (PRESENTATION_FORMS.test(text)) text = text.normalize("NFKC");
      text = Array.from(text, (ch) => charMap.get(ch) ?? ch).join("");
      text = text.replace(DIACRITICS, "").replaceAll("\u200c", " ").replace(WHITESPACE, " ");
      return text.toLowerCase().trim();
    }

    // text.query_terms(): normalized tokens without stopwords, deduplicated.
    function queryTerms(question) {
      const tokens = normalize(question).match(TOKEN) || [];
      const terms = tokens.filter((t) => !stopwords.has(t));
      return [...new Set(terms.length ? terms : tokens)];
    }

    // FTS5 tokenizes each quoted term again with unicode61: it folds case and
    // Latin diacritics, and a few characters split a term.
    function phraseTokens(term) {
      const tokens = [];
      let current = "";
      for (const ch of term) {
        if (separators.has(ch)) {
          if (current) tokens.push(current);
          current = "";
        } else {
          current += fold.get(ch) ?? ch;
        }
      }
      if (current) tokens.push(current);
      return tokens;
    }

    // Occurrences of a phrase in a row; with a prefix query the last token may be a prefix.
    function count(tokens, phrase, prefix) {
      let n = 0;
      for (let i = 0; i + phrase.length <= tokens.length; i++) {
        const match = phrase.every((p, j) =>
          prefix && j === phrase.length - 1 ? tokens[i + j].startsWith(p) : tokens[i + j] === p);
        if (match) n++;
      }
      return n;
    }

    // store.keyword_search(): one phrase per term, a prefix match for terms of 3 or
    // more characters, OR between them, ranked by FTS5's bm25() (sign flipped).
    function keywordSearch(terms, limit) {
      const phrases = terms
        .map((t) => ({ tokens: phraseTokens(t), prefix: [...t].length >= 3 }))
        .filter((p) => p.tokens.length);
      if (!phrases.length) return [];
      const freq = rows.map((row) => phrases.map((p) => count(row.tokens, p.tokens, p.prefix)));
      const idf = phrases.map((_, i) => {
        const hits = freq.filter((f) => f[i] > 0).length;
        const value = Math.log((rows.length - hits + 0.5) / (hits + 0.5));
        return value <= 0 ? 1e-6 : value;
      });
      const hits = [];
      rows.forEach((row, r) => {
        if (!freq[r].some((f) => f > 0)) return;
        let score = 0;
        freq[r].forEach((f, i) => {
          score += idf[i] * (f * (K1 + 1)) / (f + K1 * (1 - B + (B * row.tokens.length) / avgdl));
        });
        hits.push({ chunk_id: row.id, doc_id: row.doc_id, title: row.title, text: row.text, score });
      });
      hits.sort((a, b) => b.score - a.score || a.chunk_id - b.chunk_id);
      return hits.slice(0, limit);
    }

    // RAGService.search() without embeddings.
    function search(question, limit) {
      return keywordSearch(queryTerms(question), limit * 2).slice(0, limit);
    }

    return { normalize, queryTerms, keywordSearch, search };
  }

  return { createIndex };
});
