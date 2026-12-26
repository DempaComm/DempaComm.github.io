import {searchKey} from "./search-terms.js";

// All three directories use the same fields. A proof or an adjacent statement
// must never cause a match. The original MathML excerpt remains in the DOM.
export function statementEntry(item) {
  const title = searchKey(item.title);
  const header = title + " " + searchKey(item.paper_title);
  const body = searchKey(item.text);
  return {item, title, header, body, search: header + " " + body};
}

function passage(text, start, length) {
  const p = document.createElement("p");
  p.className = "statement-excerpt statement-match";
  const left = Math.max(0, start - 42);
  const end = start + length;
  const mark = document.createElement("mark");
  mark.textContent = text.slice(start, end);
  p.append((left ? "…" : "") + text.slice(left, start), mark,
    text.slice(end, end + 48) + (text.length > end + 48 ? "…" : ""));
  return p;
}

export function showPassage(row, entry, terms) {
  row.querySelectorAll(".statement-match").forEach(p => p.remove());
  const excerpt = row.querySelector(".statement-excerpt");
  if (excerpt) {
    for (const mark of excerpt.querySelectorAll("mark")) mark.replaceWith(mark.textContent);
    excerpt.normalize();
  }
  if (!terms.length) return;
  const visible = searchKey(excerpt?.textContent || "");
  const source = row.querySelector(":scope > span");
  for (const term of terms) {
    if (term.test(entry.header) || !term.test(entry.body)) continue;
    // Only wrap ordinary prose. Never split a math element or add markup
    // supplied by a query. Use the original spelling when possible.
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
      continue;
    }
    const text = term.test(entry.item.text) ? entry.item.text : entry.body;
    const match = term.exec(text);
    source.before(passage(text, match.index, match[0].length));
  }
}
