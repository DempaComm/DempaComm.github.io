import {pagefind} from "./search-engine.js";
import {resultItem} from "./search-results.js";
import {materialSearch} from "./material-search.js";
import {searchKey, bodyQueries} from "./search-terms.js";

(() => {
  const form = document.querySelector("#fulltext-search-form");
  const input = document.querySelector("#fulltext-query");
  const status = document.querySelector("#fulltext-status");
  const results = document.querySelector("#fulltext-results");
  const more = document.querySelector("#fulltext-more");
  const reset = document.querySelector("#fulltext-reset");
  const archive = document.querySelector("#fulltext-archive-link");
  if (!form || !input || !status || !results) return;

  const metadataPanel = document.querySelector("#metadata-matches");
  const metadataStatus = document.querySelector("#metadata-status");
  const metadataMore = document.querySelector("#metadata-more");
  const catalog = [...document.querySelectorAll("#metadata-results li")].map(row => ({
    row, text: searchKey(row.dataset.search),
  }));
  let metadataExpanded = false;

  function matchMetadata(query, expanded) {
    if (!metadataPanel) return;
    metadataExpanded = expanded;
    metadataPanel.hidden = !query;
    const words = searchKey(query).split(/\s+/).filter(Boolean);
    let count = 0;
    for (const {row, text} of catalog) {
      const match = words.length > 0 && words.every(word => text.includes(word));
      if (match) count++;
      row.hidden = !match || (!expanded && count > 5);
    }
    metadataMore.hidden = expanded || count <= 5;
    metadataStatus.textContent = count + "件が一致" + (!expanded && count > 5 ? "（先頭5件を表示）" : "");
  }

  metadataMore?.addEventListener("click", () => {
    matchMetadata(currentQuery, true);
    metadataPanel.querySelectorAll("li:not([hidden]) a")[5]?.focus();
    saveView();
  });

  let request = 0;
  let matches = [];
  let shown = 0;
  let currentQuery = "";
  let ready = false;
  const saveView = (active = document.activeElement) => {
    // Do not replace a saved view with an empty, still-loading result list.
    if (!ready) return;
    window.history.replaceState({
      ...window.history.state,
      fulltextSearch: {
        query: currentQuery, shown, metadataExpanded, scrollX: window.scrollX, scrollY: window.scrollY,
        link: [...results.querySelectorAll("a")].indexOf(active),
        materialCount: materials.count(),
        resultHref: active?.closest("#metadata-results, #material-results") ? active.getAttribute("href") : "",
      },
    }, "");
  };


  const materials = materialSearch(saveView);

  async function bodySearch(query) {
    const engine = await pagefind();
    const responses = await Promise.all(bodyQueries(query).map(term => engine.search(term)));
    const unique = new Map();
    for (const response of responses) {
      for (const result of response.results) {
        if (!unique.has(result.id)) unique.set(result.id, result);
      }
    }
    return [...unique.values()];
  }

  async function showMore(token, focusNew = false) {
    if (more) more.disabled = true;
    try {
      const entries = await Promise.all(matches.slice(shown, shown + 20).map(result => result.data()));
      if (token !== request) return;
      const items = entries.map(resultItem);
      for (const item of items) results.append(item);
      shown += entries.length;
      status.textContent = matches.length
        ? `${matches.length}件見つかりました。` + (shown < matches.length ? `先頭${shown}件を表示しています。` : "")
        : "一致するHTML本文はありません。";
      if (more) more.hidden = shown >= matches.length;
      if (focusNew) items[0]?.querySelector("h2 a")?.focus();
    } finally {
      if (token === request && more) more.disabled = false;
    }
  }

  async function search(query, saved = null) {
    const token = ++request;
    const normalized = query.normalize("NFKC").trim();
    currentQuery = normalized;
    matchMetadata(normalized, Boolean(saved?.metadataExpanded));
    const materialRequest = materials.search(normalized, saved);
    ready = false;
    results.replaceChildren();
    matches = [];
    shown = 0;
    if (more) { more.hidden = true; more.disabled = false; }
    if (archive) archive.href = `../archive/${normalized ? `?q=${encodeURIComponent(normalized)}` : ""}`;
    if (!normalized) {
      status.textContent = "検索語を入力してください。";
      ready = true;
      return;
    }
    status.textContent = "検索中です…";
    try {
      const [direct, body] = await Promise.all([materialRequest,
        materials.isRecordId(normalized) ? materialRequest.then(found => found ? [] : bodySearch(normalized))
          : bodySearch(normalized)]);
      if (token !== request) return;
      if (direct && !metadataPanel.querySelector("li:not([hidden])")) metadataPanel.hidden = true;
      matches = body;
      const limit = Number.isInteger(saved?.shown) ? Math.max(20, Math.min(saved.shown, matches.length)) : 20;
      // Restore in normal-sized batches, including when every result was open.
      do {
        await showMore(token);
      } while (token === request && shown < limit && shown < matches.length);
      if (token !== request) return;
      if (direct && !matches.length) status.textContent = "項目番号に一致する資料を上に表示しました。";
      if (Number.isFinite(saved?.scrollY)) {
        requestAnimationFrame(() => {
          if (token !== request) return;
          const link = Number.isInteger(saved.link) ? [...results.querySelectorAll("a")][saved.link] : null;
          const metaLink = saved.resultHref && [...document.querySelectorAll("#metadata-results a, #material-results a")]
            .find(item => item.getAttribute("href") === saved.resultHref);
          (metaLink || link)?.focus({preventScroll: true});
          window.scrollTo(saved.scrollX || 0, saved.scrollY);
          ready = true;
        });
      } else ready = true;
    } catch (error) {
      if (token !== request) return;
      console.error(error);
      ready = true;
      status.textContent = "全文検索索引を読み込めませんでした。しばらくしてから再度お試しください。";
    }
  }

  const runSearch = (query) => {
    const url = new URL(window.location.href);
    query.trim() ? url.searchParams.set("q", query) : url.searchParams.delete("q");
    window.history.replaceState({...window.history.state, fulltextSearch: null}, "", url);
    search(query);
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runSearch(input.value);
  });
  input.addEventListener("input", () => {
    if (!input.value.trim()) runSearch("");
  });
  reset?.addEventListener("click", () => {
    input.value = "";
    runSearch("");
    input.focus();
  });

  more?.addEventListener("click", () => {
    const token = request;
    showMore(token, true).then(() => {
      if (token === request) saveView();
    }).catch(error => {
      if (token !== request) return;
      console.error(error);
      status.textContent = "続きの結果を読み込めませんでした。もう一度お試しください。";
    });
  });

  const restore = () => {
    const query = new URLSearchParams(window.location.search).get("q") || "";
    const saved = window.history.state?.fulltextSearch;
    input.value = query;
    search(query, saved?.query === query.normalize("NFKC").trim() ? saved : null);
  };
  document.addEventListener("click", event => {
    const link = event.target.closest("a[href]");
    if (link) saveView(link);
  });
  document.addEventListener("focusin", () => saveView());
  let saveTimer = 0;
  window.addEventListener("scroll", () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => saveView(), 150);
  }, {passive: true});
  window.addEventListener("pagehide", () => { clearTimeout(saveTimer); saveView(); });
  window.addEventListener("pageshow", event => { if (event.persisted) restore(); });
  window.addEventListener("popstate", restore);
  restore();
})();
