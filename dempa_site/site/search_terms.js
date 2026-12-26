import {aliases} from "./search-aliases.js";

// Keep kana voicing marks intact. Fold diacritics on Latin letters only.
// Compatibility normalization must not turn blackboard-bold sets into
// ordinary Latin letters (e.g. a search for real numbers into "r").
export const normalizeWidth = text => text.replace(/[^ℂℍℕℙℚℝℤ]+/gu, part => part.normalize("NFKC"));
const fold = text => normalizeWidth(text).toLocaleLowerCase("ja")
  .normalize("NFD").replace(/([a-z])\p{M}+/gu, "$1").normalize("NFC").trim();
const groups = new Map(aliases.flatMap(group => group.map(value => [fold(value), group])));
const pattern = [...groups.keys()].sort((a, b) => b.length - a.length).map(term => {
  const literal = term.replace(/[.*+?^$()|[\]{}\\]/g, "\\$&");
  return /^[a-z]/.test(term) ? "(?<![a-z])" + literal + "(?![a-z])" : literal;
}).join("|");
const names = new RegExp(pattern, "gu");

// Replace within the phrase, so that "Urysohnの補題" remains a single query.
const labels = {
  theorem: "定理", definition: "定義", lemma: "補題", proposition: "命題", corollary: "系",
  counterexample: "反例", fact: "事実", example: "例", remark: "注意", construction: "構成",
  conjecture: "予想", problem: "問題"
};
const numbered = new RegExp("((?<![a-z])(?:" + Object.keys(labels).join("|") + ")|" +
  Object.values(labels).join("|") + ")\\s*(\\d+(?:\\.\\d+)*)", "gu");

export const searchKey = text => fold(text)
  .replace(names, term => groups.get(term)[0])
  .replace(numbered, (_, label, number) => (labels[label] || label) + number)
  .replace(/(?<![a-z])p\.\s*(\d+)(?![\d.]|頁)/gu, "$1頁")
  .replace(/(\d+)\s*(?:ページ|頁)/gu, "$1頁");

export const literalKey = text => normalizeWidth(text).toLocaleLowerCase("ja").replace(/\s+/gu, " ").trim();

// Numbered headings need a decimal point even when Pagefind would drop it.
export function statementNumber(query) {
  const key = searchKey(query);
  for (const [name, label] of Object.entries(labels)) {
    if (!key.startsWith(label)) continue;
    const number = key.slice(label.length);
    if (/^\d+(?:\.\d+)*$/.test(number)) {
      return new RegExp("(?:" + label + "|\\b" + name + ")\\s*" +
        number.replaceAll(".", "\\.") + "(?!\\d|\\.\\d)", "iu");
    }
  }
  return null;
}

// Match a whole page or statement number, while keeping ordinary partial words.
export function queryTerms(query, exact = false) {
  const words = exact ? [literalKey(query)] : searchKey(query).split(/\s+/);
  return words.filter(Boolean).map(word => {
    const literal = word.replace(/[.*+?^$()|[\]{}\\]/g, "\\$&");
    const left = /^\d/.test(word) ? "(?<!\\d|\\d\\.)" : "";
    const right = /\d$/.test(word) ? "(?!\\d|\\.\\d)" : /^\\[a-z]+$/.test(word) ? "(?![a-z])" : "";
    return new RegExp(left + literal + right, "u");
  });
}

export function bodyQueries(text) {
  const normalized = fold(text);
  const variants = new Set([text]);
  const spaced = normalized.replace(numbered, (_, label, number) => label + " " + number);
  if (spaced !== normalized) variants.add(spaced);
  if (numbered.test(normalized) || /\d\s*(?:ページ|頁)/u.test(normalized)) variants.add(searchKey(text));
  numbered.lastIndex = 0;
  const matches = [...normalized.matchAll(names)];
  // Generate one query per spelling, avoiding a Cartesian product for long input.
  const count = matches.reduce((n, [term]) => Math.max(n, groups.get(term).length), 0);
  for (let i = 0; i < count; i++) {
    variants.add(normalized.replace(names, term => groups.get(term)[i] ?? groups.get(term)[0]));
  }
  return [...variants];
}
