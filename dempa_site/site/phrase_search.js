import {literalKey, queryTerms, statementNumber} from "./search-terms.js";

let index;
const byId = new Map();

export function indexedSection(id, anchor) {
  return byId.get(id)?.sections.find(section => section.id === anchor);
}

function loadIndex() {
  index ||= fetch(new URL("pagefind/phrases.json", import.meta.url)).then(async response => {
    if (!response.ok) throw new Error(response.statusText);
    const papers = await response.json();
    for (const paper of papers) {
      paper.sections = paper.sections.map(([id, title, text]) => ({
        id, title, text, key: literalKey(text), math: paper.ranges?.[id] || [],
      }));
      byId.set(paper.id, paper);
    }
    return papers;
  }).catch(error => { index = null; throw error; });
  return index;
}

function passage(paper, section, found) {
  const {id, title, text} = section;
  const query = found[0];
  // Preserve the original spelling where possible. Normalization can change
  // offsets, so do not use a normalized offset to slice an incompatible string.
  let start = text.toLocaleLowerCase("ja").indexOf(query);
  let end = start + query.length;
  if (start < 0) {
    start = Math.min(found.index, text.length);
    end = Math.min(start + query.length, text.length);
    while (!literalKey(text.slice(start, end)).includes(query) && (start || end < text.length)) {
      start = Math.max(0, start - 16);
      end = Math.min(text.length, end + 16);
    }
    while (start < end && literalKey(text.slice(start + 1, end)).includes(query)) start++;
    while (end > start && literalKey(text.slice(start, end - 1)).includes(query)) end--;
  }
  const left = Math.max(0, start - 40);
  const right = Math.min(text.length, end + 65);
  const excerpt = document.createElement("p");
  const mark = document.createElement("mark");
  mark.textContent = text.slice(start, end);
  excerpt.append((left ? "…" : "") + text.slice(left, start), mark,
    text.slice(end, right) + (right < text.length ? "…" : ""));
  const formula = section.math.some(([a, b]) => a <= start && end <= b);
  const url = paper.url + "?highlight=" + encodeURIComponent(mark.textContent)
    + (formula ? "&formula=1" : "") + (id ? "#" + encodeURIComponent(id) : "");
  return {url, anchor: id ? {id} : null, title, excerpt: excerpt.innerHTML,
    window: {left, right, marks: [[start, end]]}};
}

export async function phraseSearch(query, exact) {
  const numbered = !exact && statementNumber(query);
  const pattern = numbered || queryTerms(query, true)[0];
  if (!pattern) return [];
  const matches = [];
  for (const paper of await loadIndex()) {
    const hits = [];
    for (const section of paper.sections) {
      const found = pattern.exec(section.key);
      if (!found) continue;
      // The introduction can refer to a theorem long before its statement.
      if (numbered && numbered.test(literalKey(section.title))) {
        hits.unshift({section, found});
        break;
      }
      if (hits.length < 4) hits.push({section, found});
      if (hits.length >= 4 && !numbered) break;
    }
    if (!hits.length) continue;
    matches.push({id: paper.id, data: async () => ({
      url: paper.url, meta: paper.meta,
      sub_results: hits.map(({section, found}) => passage(paper, section, found)),
    })});
  }
  return matches;
}
