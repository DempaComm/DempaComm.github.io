import {literalKey, queryTerms, searchKey} from "./search-terms.js";
import {headingNodes} from "./search-results.js";

let directory;
const formulas = new Map();

function json(path) {
  return fetch(new URL(path, import.meta.url)).then(response => {
    if (!response.ok) throw new Error(response.statusText);
    return response.json();
  });
}

// All directories share the same fields. A proof or an adjacent statement
// must never cause a match.
export function statementEntry(item, exact = false) {
  const key = exact ? literalKey : searchKey;
  const title = key(item.title);
  const paper = key(item.paper_title);
  const body = key(item.text);
  const symbols = (item.symbols || []).map(literalKey);
  const claim = [title, body, ...symbols].join("\n");
  return {item, title, paper, body, symbols, claim, search: claim + "\n" + paper, key};
}

export function statementRank(entry, terms) {
  if (terms.every(term => term.test(entry.title))) return 2;
  if (terms.every(term => term.test(entry.claim))) return 1;
  return terms.every(term => term.test(entry.search)) ? 0 : -1;
}

export function matchLabel(entry, terms) {
  return terms.every(term => term.test(entry.paper))
    ? "原稿名のみ一致" : "原稿名を含めて一致";
}

export async function searchStatements(query, exact = false, claimsOnly = false) {
  directory ||= json("statements/statements.json").then(({statements}) =>
    statements.map(item => statementEntry(item))).catch(error => { directory = null; throw error; });
  const terms = queryTerms(query, exact);
  const all = await directory;
  const matches = [];
  for (const normal of all) {
    const entry = exact ? statementEntry(normal.item, true) : normal;
    const rank = statementRank(entry, terms);
    if (rank >= (claimsOnly ? 1 : 0)) matches.push({...entry, rank});
  }
  matches.sort((a, b) => b.rank - a.rank);
  return {terms, matches, direct: matches.filter(entry => entry.rank > 0).length};
}

export function statementLink(item) {
  const link = document.createElement("a");
  link.href = item.href;
  if (item.title_html) link.append(headingNodes(item.title_html));
  else link.textContent = item.title;
  return link;
}

async function mathFor(item) {
  if (!item.has_formulas) return [];
  const year = item.paper_slug.slice(0, 4);
  if (!formulas.has(year)) {
    formulas.set(year, json("statements/years/" + year + "/formulas.json")
      .catch(error => { formulas.delete(year); throw error; }));
  }
  const map = await formulas.get(year);
  const spans = map[item.paper_slug + "-" + item.identifier];
  if (!spans) throw new Error("数式の位置を取得できませんでした。");
  return spans;
}

// Even when name aliases or number spacing change the length, slice only
// the original string. Formula positions refer to its UTF-16 offsets.
function matchRange(entry, term) {
  const text = entry.item.text;
  const literal = term.exec(text);
  if (literal) return [literal.index, literal.index + literal[0].length];
  const hit = term.exec(entry.body);
  let start = Math.min(text.length, hit.index);
  let end = Math.min(text.length, start + hit[0].length);
  while (!term.test(entry.key(text.slice(start, end))) && (start > 0 || end < text.length)) {
    start = Math.max(0, start - 8);
    end = Math.min(text.length, end + 8);
  }
  while (start < end && term.test(entry.key(text.slice(start + 1, end)))) start++;
  while (end > start && term.test(entry.key(text.slice(start, end - 1)))) end--;
  return [start, end];
}

function passage(text, start, end, spans) {
  const p = document.createElement("p");
  p.className = "statement-excerpt statement-match";
  const left = Math.max(0, start - 42);
  const right = Math.min(text.length, end + 48);
  if (left) p.append("…");
  const appendText = (from, to) => {
    if (from >= to) return;
    if (from < start) p.append(text.slice(from, Math.min(to, start)));
    if (from < end && to > start) {
      const mark = document.createElement("mark");
      mark.textContent = text.slice(Math.max(from, start), Math.min(to, end));
      p.append(mark);
    }
    if (to > end) p.append(text.slice(Math.max(from, end), to));
  };
  let cursor = left;
  for (const [first, last, markup] of spans) {
    if (last <= left) continue;
    if (first >= right) break;
    appendText(cursor, first);
    const rendered = headingNodes(markup);
    if (first < end && last > start) rendered.firstElementChild?.classList.add("formula-match");
    p.append(rendered);
    cursor = last;
  }
  appendText(cursor, right);
  if (right < text.length) p.append("…");
  return p;
}

const latest = new WeakMap();
export async function showPassage(row, entry, terms) {
  const token = {};
  latest.set(row, token);
  row.querySelectorAll(".statement-match").forEach(p => p.remove());
  const excerpt = row.querySelector(".statement-excerpt");
  if (excerpt) {
    for (const math of excerpt.querySelectorAll(".formula-match")) math.classList.remove("formula-match");
    for (const mark of excerpt.querySelectorAll("mark")) mark.replaceWith(mark.textContent);
    excerpt.normalize();
  }
  const visible = entry.key(excerpt?.textContent || "");
  const source = row.querySelector(":scope > span");
  const missing = [];
  for (const term of terms) {
    if (term.test(entry.title)) continue;
    if (!term.test(entry.body)) {
      const index = entry.symbols.findIndex(text => term.test(text));
      if (index < 0) continue;
      const formula = excerpt?.querySelectorAll("math")[index];
      if (formula && term.test(literalKey(formula.textContent))) formula.classList.add("formula-match");
      else missing.push(index);
      continue;
    }
    if (term.test(visible) && excerpt) {
      for (const node of [...excerpt.childNodes]) {
        if (node.nodeType !== Node.TEXT_NODE) continue;
        const match = term.exec(node.data);
        if (!match) continue;
        const mark = document.createElement("mark");
        mark.textContent = match[0];
        const tail = node.splitText(match.index);
        tail.splitText(match[0].length);
        tail.replaceWith(mark);
        break;
      }
    } else missing.push(term);
  }
  if (!missing.length) return;
  try {
    const spans = await mathFor(entry.item);
    if (latest.get(row) !== token) return;
    for (const term of missing) {
      const [start, end] = typeof term === "number" ? spans[term] : matchRange(entry, term);
      source.before(passage(entry.item.text, start, end, spans));
    }
  } catch {
    if (latest.get(row) !== token) return;
    const p = document.createElement("p");
    p.className = "statement-match";
    p.textContent = "一致箇所の数式を読み込めませんでした。見出しから本文を開けます。";
    source.before(p);
  }
}
