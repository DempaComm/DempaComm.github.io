import {headingNodes} from "./search-results.js";
import {searchKey as normalize} from "./search-terms.js";

const form = document.querySelector("#statement-lookup");
const input = document.querySelector("#lookup-query");
const list = document.querySelector("#lookup-results");
const status = document.querySelector("#lookup-status");
const more = document.querySelector("#lookup-more");
let loading;
let generation = 0;
let matches = [];

function entries() {
  if (!loading) {
    loading = fetch("statements.json").then(async response => {
      if (!response.ok) throw new Error(response.statusText);
      const {statements} = await response.json();
      return statements.map(item => ({
        item, title: normalize(item.title),
        search: normalize([item.title, item.paper_title, item.text].join(" ")),
      }));
    }).catch(error => { loading = null; throw error; });
  }
  return loading;
}

function showMore(focus = false) {
  const start = list.children.length;
  const fragment = document.createDocumentFragment();
  for (const {item} of matches.slice(start, start + 20)) {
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
    if (item.comparison) {
      const compare = document.createElement("a");
      compare.href = item.comparison;
      compare.textContent = "証明を読み比べる";
      source.append(" · ", compare);
    }
    row.append(source);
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

async function lookup() {
  const token = ++generation;
  const query = normalize(input.value);
  const url = new URL(window.location.href);
  if (query) url.searchParams.set("q", input.value.trim());
  else url.searchParams.delete("q");
  history.replaceState(history.state, "", url);
  matches = [];
  list.replaceChildren();
  list.hidden = more.hidden = true;
  status.textContent = query ? "索引を検索しています…" : "";
  if (!query) return;
  try {
    const all = await entries();
    if (token !== generation) return;
    const terms = query.split(/\s+/);
    matches = all.filter(entry => terms.every(term => entry.search.includes(term)));
    matches.sort((a, b) => Number(b.title.includes(query)) - Number(a.title.includes(query)));
    showMore();
  } catch {
    if (token === generation) status.textContent = "索引を読み込めませんでした。検索ボタンで再試行できます。";
  }
}

function restore() {
  input.value = new URLSearchParams(location.search).get("q") || "";
  lookup();
}

form.addEventListener("submit", event => { event.preventDefault(); lookup(); });
input.addEventListener("input", lookup);
more.addEventListener("click", () => showMore(true));
window.addEventListener("popstate", restore);
restore();
