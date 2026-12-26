import {indexedSection} from "./phrase-search.js";

// Reconstruct only the allowed text, marks and MathML in result labels.
const excerptNodes = (markup) => {
  const template = document.createElement("template");
  template.innerHTML = markup || "";
  const fragment = document.createDocumentFragment();
  const copy = (node, parent) => {
    if (node.nodeType === Node.TEXT_NODE) {
      parent.append(document.createTextNode(node.textContent));
    } else if (node.nodeType === Node.ELEMENT_NODE && node.tagName === "MARK") {
      const mark = document.createElement("mark");
      mark.textContent = node.textContent;
      parent.append(mark);
    } else {
      for (const child of node.childNodes) copy(child, parent);
    }
  };
  copy(template.content, fragment);
  return fragment;
};

export const headingNodes = (markup) => {
  const template = document.createElement("template");
  template.innerHTML = markup;
  const fragment = document.createDocumentFragment();
  const mathTags = new Set("math mi mn mo mtext mrow mstyle mfrac msqrt mroot msub msup msubsup munder mover munderover mmultiscripts mprescripts none mtable mtr mtd mspace menclose mpadded mphantom mfenced semantics".split(" "));
  const mathAttributes = new Set("mathvariant stretchy symmetric largeop movablelimits accent accentunder fence separator lspace rspace linethickness bevelled rowalign columnalign columnspan rowspan notation width height depth open close separators".split(" "));
  const copy = (node, parent) => {
    if (node.nodeType === Node.TEXT_NODE) {
      parent.append(document.createTextNode(node.textContent));
    } else if (node.nodeType === Node.ELEMENT_NODE) {
      if (["annotation", "annotation-xml", "script", "style"].includes(node.localName)) return;
      let target = parent;
      if (mathTags.has(node.localName)) {
        target = document.createElementNS("http://www.w3.org/1998/Math/MathML", node.localName);
        for (const attribute of node.attributes) {
          if (mathAttributes.has(attribute.name)) target.setAttribute(attribute.name, attribute.value);
        }
        parent.append(target);
      }
      // Unwrap source links and formatting; result labels are already links.
      for (const child of node.childNodes) copy(child, target);
    }
  };
  for (const child of template.content.childNodes) copy(child, fragment);
  return fragment;
};

const formulas = new Map();

function mathFor(id) {
  if (!formulas.has(id)) {
    const url = new URL("pagefind/math/" + encodeURIComponent(id) + ".json", import.meta.url);
    formulas.set(id, fetch(url).then(response => {
      if (!response.ok) throw new Error(response.statusText);
      return response.json();
    }).catch(error => { formulas.delete(id); throw error; }));
  }
  return formulas.get(id);
}

// Pagefind's related results supply an excerpt with marks, not absolute
// offsets. Align it to the original section before replacing any characters.
function relatedWindow(excerpt, text) {
  const left = text.indexOf(excerpt.textContent);
  if (left < 0) return null;
  let right = left;
  const marks = [];
  for (const child of excerpt.childNodes) {
    const end = right + child.textContent.length;
    if (child.localName === "mark") marks.push([right, end]);
    right = end;
  }
  return {left, right, marks};
}

function renderMath(excerpt, id, best) {
  const section = indexedSection(id, best.anchor?.id || "");
  if (!section?.math.length) return;
  const {text} = section;
  const range = best.window || relatedWindow(excerpt, text);
  if (!range) return;
  const {left, right, marks} = range;
  const spans = section.math.filter(([start, end]) => start < right && end > left);
  if (!spans.length) return;
  const append = (from, to) => {
    for (const [a, b] of marks) {
      if (b <= from || a >= to) continue;
      if (a > from) excerpt.append(text.slice(from, a));
      const mark = document.createElement("mark");
      mark.textContent = text.slice(Math.max(from, a), Math.min(to, b));
      excerpt.append(mark);
      from = Math.min(to, b);
    }
    if (from < to) excerpt.append(text.slice(from, to));
  };
  excerpt.replaceChildren();
  if (left) excerpt.append("…");
  let cursor = left;
  const replacements = [];
  for (const [start, end, index] of spans) {
    // Include a complete formula even when an excerpt edge falls inside it.
    if (cursor < start) append(cursor, start);
    const placeholder = document.createElement("span");
    placeholder.textContent = "〔数式〕";
    if (marks.some(([a, b]) => start < b && end > a)) placeholder.className = "formula-match";
    replacements.push([placeholder, index]);
    excerpt.append(placeholder);
    cursor = end;
  }
  append(cursor, right);
  if (right < text.length) excerpt.append("…");
  mathFor(id).then(items => {
    for (const [node, index] of replacements) {
      if (items[index]) node.replaceChildren(headingNodes(items[index]));
    }
  }).catch(() => { excerpt.title = "数式を読み込めませんでした。原稿で確認できます。"; });
}

export const resultItem = (data) => {
  const item = document.createElement("li");
  const title = document.createElement("h2");
  const link = document.createElement("a");
  const sections = data.sub_results || [];
  const best = sections.find(section => section.anchor) || sections[0] || data;
  link.href = best.url;
  link.textContent = data.meta?.title || data.url;
  title.append(link);
  const excerpt = document.createElement("p");
  excerpt.append(excerptNodes(best.excerpt || data.excerpt));
  renderMath(excerpt, data.fragmentId, best);
  item.append(title, excerpt);
  const anchored = sections.filter(section => section.anchor);
  if (anchored.length) {
    const passages = document.createElement("ul");
    passages.className = "fulltext-passages";
    for (const section of anchored.slice(0, 3)) {
      const passage = document.createElement("li");
      const jump = document.createElement("a");
      jump.href = section.url;
      const heading = data.meta?.[`heading_html_${section.anchor.id}`];
      if (heading) jump.append(headingNodes(heading));
      else jump.textContent = section.title;
      passage.append(jump);
      passages.append(passage);
    }
    item.append(passages);
  }
  return item;
};
