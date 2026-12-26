import {aliases} from "./search-aliases.js";

// Keep kana voicing marks intact. Fold diacritics on Latin letters only.
const fold = text => text.normalize("NFKC").toLocaleLowerCase("ja")
  .normalize("NFD").replace(/([a-z])\p{M}+/gu, "$1").normalize("NFC").trim();
const groups = new Map(aliases.flatMap(group => group.map(value => [fold(value), group])));
const pattern = [...groups.keys()].sort((a, b) => b.length - a.length).map(term => {
  const literal = term.replace(/[.*+?^$()|[\]{}\\]/g, "\\$&");
  return /^[a-z]/.test(term) ? "(?<![a-z])" + literal + "(?![a-z])" : literal;
}).join("|");
const names = new RegExp(pattern, "gu");

// Replace within the phrase, so that "Urysohnの補題" remains a single query.
export const searchKey = text => fold(text).replace(names, term => groups.get(term)[0]);

export function bodyQueries(text) {
  const normalized = fold(text);
  const variants = new Set([text]);
  const matches = [...normalized.matchAll(names)];
  // Generate one query per spelling, avoiding a Cartesian product for long input.
  const count = matches.reduce((n, [term]) => Math.max(n, groups.get(term).length), 0);
  for (let i = 0; i < count; i++) {
    variants.add(normalized.replace(names, term => groups.get(term)[i] ?? groups.get(term)[0]));
  }
  return [...variants];
}
