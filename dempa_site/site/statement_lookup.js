import {headingNodes} from "./search-results.js";
import {queryTerms} from "./search-terms.js";
import {statementEntry, showPassage} from "./statement-search.js";

const form = document.querySelector("#statement-lookup");
const input = document.querySelector("#lookup-query");
const list = document.querySelector("#lookup-results");
const status = document.querySelector("#lookup-status");
const more = document.querySelector("#lookup-more");
let loading;
let generation = 0;
let matches = [];
let terms = [];

function save(link = document.activeElement) {
  const lookup = {query: input.value.trim(), count: list.children.length, y: scrollY,
    link: [...list.querySelectorAll("a")].indexOf(link)};
  history.replaceState({...history.state, lookup}, "");
}

function entries() {
  if (!loading) {
    loading = fetch("statements.json").then(async response => {
      if (!response.ok) throw new Error(response.statusText);
      const {statements} = await response.json();
      return statements.map(statementEntry);
    }).catch(error => { loading = null; throw error; });
  }
  return loading;
}

function showMore(focus = false, count = 20) {
  const start = list.children.length;
  const fragment = document.createDocumentFragment();
  for (const entry of matches.slice(start, start + count)) {
    const {item} = entry;
    const row = document.createElement("li");
    const link = document.createElement("a");
    link.href = item.href;
    link.textContent = item.title;
    row.append(link);
    if (item.excerpt_html) {
      const excerpt = document.createElement("p");
      excerpt.className = "statement-excerpt";
      excerpt.append(headingNodes(item.excerpt_html));
      row.append(excerpt);
    }
    const source = document.createElement("span");
    const paper = document.createElement("a");
    paper.href = "../papers/" + encodeURIComponent(item.paper_slug) + "/";
    paper.textContent = item.paper_title;
    source.append(paper);
    if (item.source === "original") source.append(" · 元記事（はてなブログ）");
    if (item.source === "supplement") source.append(" · 索引での補足・本文の定義へ");
    if (item.comparison) {
      const compare = document.createElement("a");
      compare.href = item.comparison;
      compare.textContent = "証明を読み比べる";
      source.append(" · ", compare);
    }
    row.append(source);
    showPassage(row, entry, terms);
    fragment.append(row);
  }
  list.append(fragment);
  list.hidden = !matches.length;
  more.hidden = list.children.length >= matches.length;
  status.textContent = matches.length
    ? matches.length + "件が一致（" + list.children.length + "件表示）"
    : "一致する項目はありません。";
  if (focus) list.children[start]?.querySelector("a")?.focus();
}

async function lookup(saved = null) {
  const token = ++generation;
  const query = input.value.trim();
  const url = new URL(window.location.href);
  if (query) url.searchParams.set("q", input.value.trim());
  else url.searchParams.delete("q");
  history.replaceState({...history.state, lookup: saved}, "", url);
  matches = [];
  list.replaceChildren();
  list.hidden = more.hidden = true;
  status.textContent = query ? "索引を検索しています…" : "";
  if (!query) return;
  try {
    const all = await entries();
    if (token !== generation) return;
    terms = queryTerms(query);
    matches = all.filter(entry => terms.every(term => term.test(entry.search)));
    const inTitle = entry => Number(terms.every(term => term.test(entry.title)));
    matches.sort((a, b) => inTitle(b) - inTitle(a));
    showMore(false, Math.max(20, saved?.count || 0));
    if (saved) requestAnimationFrame(() => {
      if (token !== generation) return;
      list.querySelectorAll("a")[saved.link]?.focus({preventScroll: true});
      scrollTo({top: saved.y, behavior: "instant"});
    });
  } catch {
    if (token === generation) status.textContent = "索引を読み込めませんでした。検索ボタンで再試行できます。";
  }
}

function restore() {
  input.value = new URLSearchParams(location.search).get("q") || "";
  const saved = history.state?.lookup;
  lookup(saved?.query === input.value ? saved : null);
}

form.addEventListener("submit", event => { event.preventDefault(); lookup(); });
input.addEventListener("input", () => lookup());
more.addEventListener("click", () => { showMore(true); save(); });
list.addEventListener("click", event => save(event.target.closest("a")));
window.addEventListener("pagehide", () => { if (list.children.length) save(); });
window.addEventListener("pageshow", event => { if (event.persisted) restore(); });
window.addEventListener("popstate", restore);
restore();
