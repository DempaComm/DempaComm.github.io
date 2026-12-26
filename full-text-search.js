import {pagefind} from "./search-engine.js";
import {resultItem} from "./search-results.js";
import {materialSearch} from "./material-search.js";
import {literalKey, normalizeWidth, searchKey, bodyQueries, queryTerms, statementNumber} from "./search-terms.js";
import {phraseSearch} from "./phrase-search.js";
import {matchLabel, searchStatements, statementLink} from "./statement-search.js";

(() => {
  const form = document.querySelector("#fulltext-search-form");
  const input = document.querySelector("#fulltext-query");
  const status = document.querySelector("#fulltext-status");
  const results = document.querySelector("#fulltext-results");
  const more = document.querySelector("#fulltext-more");
  const reset = document.querySelector("#fulltext-reset");
  const exact = document.querySelector("#fulltext-exact");
  const shortcut = document.querySelector("#body-shortcut");
  const statements = document.querySelector("#statement-matches");
  const statementResults = document.querySelector("#statement-match-results");
  const statementStatus = document.querySelector("#statement-match-status");
  const statementAll = document.querySelector("#statement-all");
  const archive = document.querySelector("#fulltext-archive-link");
  if (!form || !input || !status || !results) return;

  const metadataPanel = document.querySelector("#metadata-matches");
  const metadataStatus = document.querySelector("#metadata-status");
  const metadataMore = document.querySelector("#metadata-more");
  const catalog = [...document.querySelectorAll("#metadata-results li")].map(row => ({
    row, text: searchKey(row.dataset.search), literal: literalKey(row.dataset.search),
  }));
  let metadataExpanded = false;

  function matchMetadata(query, expanded) {
    if (!metadataPanel) return;
    metadataExpanded = expanded;
    metadataPanel.hidden = !query;
    const words = queryTerms(query, exact.checked);
    let count = 0;
    for (const {row, text, literal} of catalog) {
      const match = words.length > 0 && words.every(word => word.test(exact.checked ? literal : text));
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
  let notice = "";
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
        exact: exact.checked,
        resultHref: active?.closest("#metadata-results, #material-results, #statement-matches") ? active.getAttribute("href") : "",
      },
    }, "");
  };


  const materials = materialSearch(saveView);

  async function relatedSearch(query) {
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

  async function bodySearch(query, phrase) {
    // A broad token search for 定理4.2 can otherwise match the unrelated number 42.
    const broad = !phrase && !statementNumber(query) && !/^[ℂℍℕℙℚℝℤ]$/.test(query);
    const [literal, related] = await Promise.allSettled([
      phraseSearch(query, phrase), broad ? relatedSearch(query) : [],
    ]);
    const first = literal.value || [];
    const seen = new Set(first.map(result => result.id));
    const rest = (related.value || []).filter(result => !seen.has(result.id));
    let message = "";
    if (literal.status === "rejected") message = "語句の索引を読み込めませんでした。再検索してください。";
    else if (related.status === "rejected") message = "関連検索の索引を読み込めませんでした。再検索してください。";
    else if (rest.length) message = "語句の一致" + first.length + "件、関連する結果" + rest.length + "件。";
    return {rows: [...first, ...rest], message};
  }

  async function showStatements(query, phrase, token) {
    const params = new URLSearchParams({q: query});
    if (phrase) params.set("exact", "1");
    statementAll.href = "../statements/?" + params;
    try {
      const {matches, direct, terms} = await searchStatements(query, phrase);
      if (token !== request || !matches.length) return;
      for (const entry of matches.slice(0, 3)) {
        const {item} = entry;
        const row = document.createElement("li");
        const paper = document.createElement("small");
        paper.textContent = (entry.rank ? "" : matchLabel(entry, terms) + " · ") + item.paper_title;
        row.append(statementLink(item), paper);
        statementResults.append(row);
      }
      statementStatus.textContent = matches.length + "件が一致" + (matches.length > 3 ? "（先頭3件を表示）" : "");
      if (direct < matches.length) {
        statementStatus.textContent += "　見出し・主張 " + direct + "件／原稿名による一致 " + (matches.length - direct) + "件";
      }
    } catch {
      if (token !== request) return;
      statementStatus.textContent = "定理・定義の索引を読み込めませんでした。再検索してください。";
    }
    statements.hidden = false;
  }

  async function showMore(token, focusNew = false) {
    if (more) more.disabled = true;
    try {
      const entries = await Promise.all(matches.slice(shown, shown + 20).map(async result =>
        ({...await result.data(), fragmentId: result.id})));
      if (token !== request) return;
      const items = entries.map(resultItem);
      for (const item of items) results.append(item);
      shown += entries.length;
      status.textContent = matches.length
        ? `${matches.length}件見つかりました。` + (shown < matches.length ? `先頭${shown}件を表示しています。` : "")
        : "一致するHTML本文はありません。";
      if (notice) status.textContent = (matches.length ? status.textContent : "") + notice;
      if (more) more.hidden = shown >= matches.length;
      if (focusNew) items[0]?.querySelector("h2 a")?.focus();
    } finally {
      if (token === request && more) more.disabled = false;
    }
  }

  async function search(query, saved = null) {
    const token = ++request;
    const normalized = normalizeWidth(query).trim();
    currentQuery = normalized;
    matchMetadata(normalized, Boolean(saved?.metadataExpanded));
    const phrase = exact.checked;
    const materialRequest = materials.search(normalized, saved, phrase);
    statementResults.replaceChildren();
    statements.hidden = shortcut.hidden = true;
    ready = false;
    results.replaceChildren();
    matches = [];
    notice = "";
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
      const record = materials.isRecordId(normalized) && await materialRequest;
      if (token !== request) return;
      const statementRequest = record ? null : showStatements(normalized, phrase, token);
      const body = record ? {rows: [], message: ""} : await bodySearch(normalized, phrase);
      if (token !== request) return;
      matches = body.rows;
      notice = body.message;
      shortcut.hidden = !matches.length;
      const limit = Number.isInteger(saved?.shown) ? Math.max(20, Math.min(saved.shown, matches.length)) : 20;
      // Restore in normal-sized batches, including when every result was open.
      do {
        await showMore(token);
      } while (token === request && shown < limit && shown < matches.length);
      if (token !== request) return;
      // Render each panel immediately. Only restoration of a saved scroll
      // position depends on the heights of the panels above the body hits.
      if (!saved) ready = true;
      const [direct] = await Promise.all([materialRequest, statementRequest]);
      if (token !== request) return;
      if (direct && !metadataPanel.querySelector("li:not([hidden])")) metadataPanel.hidden = true;
      if (direct && !matches.length) status.textContent = "項目番号に一致する資料を上に表示しました。";
      if (Number.isFinite(saved?.scrollY)) {
        requestAnimationFrame(() => {
          if (token !== request) return;
          const link = Number.isInteger(saved.link) ? [...results.querySelectorAll("a")][saved.link] : null;
          const metaLink = saved.resultHref && [...document.querySelectorAll("#metadata-results a, #material-results a, #statement-matches a")]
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

  const runSearch = (query, saved = null) => {
    const quoted = query.trim().match(/^"(.+)"$/u);
    if (quoted) {
      query = quoted[1].trim();
      input.value = query;
      exact.checked = true;
    }
    const url = new URL(window.location.href);
    query.trim() ? url.searchParams.set("q", query) : url.searchParams.delete("q");
    if (exact.checked) url.searchParams.set("exact", "1");
    else url.searchParams.delete("exact");
    window.history.replaceState({...window.history.state, fulltextSearch: saved}, "", url);
    search(query, saved);
  };

  exact.addEventListener("change", () => runSearch(input.value));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runSearch(input.value);
  });
  input.addEventListener("input", () => {
    if (!input.value.trim()) runSearch("");
  });
  reset?.addEventListener("click", () => {
    input.value = "";
    exact.checked = false;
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
    const params = new URLSearchParams(window.location.search);
    const query = params.get("q") || "";
    exact.checked = params.get("exact") === "1";
    const saved = window.history.state?.fulltextSearch;
    input.value = query;
    runSearch(query, saved?.query === normalizeWidth(query).trim() && saved.exact === exact.checked ? saved : null);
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
