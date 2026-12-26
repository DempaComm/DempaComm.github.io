import {literalKey, queryTerms, searchKey} from "./search-terms.js";

const indexes = new Map();
const identifier = text => searchKey(text).replace(/[\s‐‑−–-]/g, "");
const isRecordId = text => /^(?:mats\d{4}|urb\d{3}|(?:ur|pr|an|re|al)\d{2})$/.test(identifier(text));

function loadIndex(url) {
  if (!indexes.has(url)) {
    const request = fetch(url).then(async response => {
      if (!response.ok) throw new Error(response.statusText);
      return (await response.json()).map(row => ({
        ...row,
        key: identifier(row.id),
        titleKey: searchKey(row.title),
        heading: searchKey([row.id, row.title, row.byline, row.source].join(" ")),
        content: searchKey(row.text),
      }));
    }).catch(error => { indexes.delete(url); throw error; });
    indexes.set(url, request);
  }
  return indexes.get(url);
}

function result(row, terms) {
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.href = row.href;
  link.textContent = (isRecordId(row.id) ? row.id + "　" : "") + row.title;
  const source = document.createElement("small");
  source.textContent = [row.source, row.byline].filter(Boolean).join("　");
  item.append(link, source);
  if (row.text) {
    const excerpt = document.createElement("p");
    const position = terms.map(term => row.content.search(term)).find(i => i >= 0);
    const start = Math.max(0, (position || 0) - 24);
    excerpt.textContent = (start ? "…" : "") + row.text.slice(start, start + 105)
      + (row.text.length > start + 105 ? "…" : "");
    item.append(excerpt);
  }
  return item;
}

export function materialSearch(save) {
  const panel = document.querySelector("#material-matches");
  const list = document.querySelector("#material-results");
  const status = document.querySelector("#material-status");
  const more = document.querySelector("#material-more");
  const sources = [...document.querySelectorAll("[data-material-index]")];
  let rows = [], terms = [], warning = "", version = 0;

  function show(limit) {
    const offset = list.childElementCount;
    for (const row of rows.slice(offset, limit)) list.append(result(row, terms));
    more.hidden = list.childElementCount >= rows.length;
    status.textContent = rows.length + "件が一致" +
      (more.hidden ? "" : "（先頭" + list.childElementCount + "件を表示）") + warning;
  }

  more.addEventListener("click", () => {
    const offset = list.childElementCount;
    show(offset + 20);
    list.children[offset]?.querySelector("a").focus();
    save();
  });

  async function search(query, saved, phrase = false) {
    const serial = ++version;
    rows = [];
    list.replaceChildren();
    more.hidden = true;
    panel.hidden = !query;
    if (!query) return false;
    status.textContent = "資料を検索しています…";
    const all = await Promise.allSettled(sources.map(link => loadIndex(new URL("search.json", link.href).href)));
    if (serial !== version) return false;
    const unavailable = sources.filter((_, i) => all[i].status === "rejected").map(link => link.textContent);
    warning = unavailable.length ? "。「" + unavailable.join("」「") + "」を読み込めませんでした。再検索してください。" : "";
    const gathered = all.flatMap(entry => entry.status === "fulfilled" ? entry.value : []);
    const entries = !phrase ? gathered : gathered.map(row => ({
      ...row, titleKey: literalKey(row.title),
      heading: [row.id, row.title, row.byline, row.source].map(value => literalKey(value || "")).join("\n"),
      content: literalKey(row.text),
    }));
    const key = identifier(query);
    const exact = entries.filter(row => row.key === key);
    terms = queryTerms(query, phrase);
    // A document number is a lookup, not a loose match on digits in unrelated papers.
    const direct = exact.length && (isRecordId(query) || /^(ref|match|note|afterword)-/i.test(query));
    const rank = row => Number(terms.every(term => term.test(row.heading))) * 2
      + Number(terms.some(term => term.test(row.titleKey)));
    rows = direct ? exact : entries
      .filter(row => terms.every(term => term.test(row.heading) ||
        (!(term.source.endsWith("頁") && /原本\d+頁/.test(row.heading)) && term.test(row.content))))
      .sort((a, b) => rank(b) - rank(a));
    show(Math.max(3, saved?.materialCount || 0));
    return Boolean(direct);
  }
  return {search, count: () => list.childElementCount, isRecordId};
}
