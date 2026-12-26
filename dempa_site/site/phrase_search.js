import {literalKey, queryTerms, statementNumber} from "./search-terms.js";

let index;

function loadIndex() {
  index ||= fetch(new URL("pagefind/phrases.json", import.meta.url)).then(async response => {
    if (!response.ok) throw new Error(response.statusText);
    const papers = await response.json();
    for (const paper of papers) {
      paper.sections = paper.sections.map(([id, title, text]) => ({id, title, text, key: literalKey(text)}));
    }
    return papers;
  }).catch(error => { index = null; throw error; });
  return index;
}

function passage(paper, section, found) {
  const {id, title, text, key} = section;
  const query = found[0];
  // Preserve the original spelling where possible. Normalization can change
  // offsets, so do not use a normalized offset to slice an incompatible string.
  const position = text.toLocaleLowerCase("ja").indexOf(query);
  const start = position < 0 ? found.index : position;
  const source = position < 0 ? key : text;
  const end = start + query.length;
  const excerpt = document.createElement("p");
  const mark = document.createElement("mark");
  mark.textContent = source.slice(start, end);
  excerpt.append((start > 40 ? "…" : "") + source.slice(Math.max(0, start - 40), start),
    mark, source.slice(end, end + 65) + (end + 65 < source.length ? "…" : ""));
  const url = paper.url + "?highlight=" + encodeURIComponent(mark.textContent) + (id ? "#" + encodeURIComponent(id) : "");
  return {url, anchor: id ? {id} : null, title, excerpt: excerpt.innerHTML};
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
