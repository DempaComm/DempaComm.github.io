import {headingNodes} from "./search-results.js";
import {matchLabel, searchStatements, showPassage, statementLink} from "./statement-search.js";

const form = document.querySelector("#statement-lookup");
const input = document.querySelector("#lookup-query");
const list = document.querySelector("#lookup-results");
const status = document.querySelector("#lookup-status");
const more = document.querySelector("#lookup-more");
const exact = document.querySelector("#lookup-exact");
const claims = document.querySelector("#lookup-claims");
const facets = document.querySelector("#lookup-facets");
const cards = [...document.querySelectorAll(".statement-shortcuts a, .statement-year-directory a")].map(link => {
  const path = link.getAttribute("href");
  const [scope, key] = path.split("/");
  return {link, path, scope, key, label: link.querySelector("strong").textContent,
    total: link.lastElementChild.textContent};
});
let generation = 0;
let matches = [];
let direct = 0;
let terms = [];

function save(link = document.activeElement) {
  const lookup = {query: input.value.trim(), exact: exact.checked, claims: claims.checked, count: list.children.length, y: scrollY,
    link: [...list.querySelectorAll("a")].indexOf(link)};
  history.replaceState({...history.state, lookup}, "");
}

function updateDirectory(query, ready) {
  facets.replaceChildren();
  const counts = new Map();
  for (const {item} of matches) {
    for (const key of [item.kind, item.paper_slug.slice(0, 4)]) counts.set(key, (counts.get(key) || 0) + 1);
  }
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (exact.checked) params.set("exact", "1");
  if (claims.checked) params.set("claims", "1");
  for (const {link, path, scope, key, label, total} of cards) {
    const count = counts.get(key) || 0;
    link.setAttribute("href", path + (params.size ? "?" + params : ""));
    link.lastElementChild.textContent = query && ready ? count + "件一致 / " + total : total;
    if (scope === "kinds" && count) {
      const shortcut = document.createElement("a");
      shortcut.href = link.href;
      shortcut.textContent = label + " " + count + "件";
      facets.append(shortcut);
    }
  }
  facets.hidden = !facets.childElementCount;
}

async function showMore(focus = false, count = 20) {
  const passages = [];
  const start = list.children.length;
  const fragment = document.createDocumentFragment();
  for (const entry of matches.slice(start, start + count)) {
    const {item} = entry;
    const row = document.createElement("li");
    row.append(statementLink(item));
    if (item.excerpt_html) {
      const excerpt = document.createElement("p");
      excerpt.className = "statement-excerpt";
      excerpt.append(headingNodes(item.excerpt_html));
      row.append(excerpt);
    }
    const source = document.createElement("span");
    if (!entry.rank) source.append(matchLabel(entry, terms) + " · ");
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
    passages.push(showPassage(row, entry, terms));
    fragment.append(row);
  }
  list.append(fragment);
  list.hidden = !matches.length;
  more.hidden = list.children.length >= matches.length;
  status.textContent = matches.length
    ? matches.length + "件が一致（" + list.children.length + "件表示）"
    : "一致する項目はありません。";
  if (direct < matches.length) {
    status.textContent += "　見出し・主張 " + direct + "件／原稿名による一致 " + (matches.length - direct) + "件";
  }
  if (focus) list.children[start]?.querySelector("a")?.focus();
  await Promise.all(passages);
}

async function lookup(saved = null) {
  const token = ++generation;
  const query = input.value.trim();
  const url = new URL(window.location.href);
  if (query) url.searchParams.set("q", input.value.trim());
  else url.searchParams.delete("q");
  if (exact.checked) url.searchParams.set("exact", "1");
  else url.searchParams.delete("exact");
  if (claims.checked) url.searchParams.set("claims", "1");
  else url.searchParams.delete("claims");
  history.replaceState({...history.state, lookup: saved}, "", url);
  matches = [];
  updateDirectory(query, false);
  list.replaceChildren();
  list.hidden = more.hidden = true;
  status.textContent = query ? "索引を検索しています…" : "";
  if (!query) return;
  try {
    const found = await searchStatements(query, exact.checked, claims.checked);
    if (token !== generation) return;
    ({terms, matches, direct} = found);
    updateDirectory(query, true);
    await showMore(false, Math.max(20, saved?.count || 0));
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
  exact.checked = new URLSearchParams(location.search).get("exact") === "1";
  claims.checked = new URLSearchParams(location.search).get("claims") === "1";
  const saved = history.state?.lookup;
  lookup(saved?.query === input.value && saved.exact === exact.checked && saved.claims === claims.checked ? saved : null);
}

form.addEventListener("submit", event => { event.preventDefault(); lookup(); });
input.addEventListener("input", () => lookup());
exact.addEventListener("change", () => lookup());
claims.addEventListener("change", () => lookup());
more.addEventListener("click", () => { showMore(true); save(); });
list.addEventListener("click", event => save(event.target.closest("a")));
window.addEventListener("pagehide", () => { if (list.children.length) save(); });
window.addEventListener("pageshow", event => { if (event.persisted) restore(); });
window.addEventListener("popstate", restore);
restore();
