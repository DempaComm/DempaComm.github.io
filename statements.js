import {queryTerms} from "./search-terms.js";
import {matchLabel, statementEntry, statementRank, showPassage} from "./statement-search.js";

(() => {
  const directory = document.querySelector("[data-statement-directory]");
  if (directory) {
    const parameters = new URLSearchParams(window.location.search);
    const paper = parameters.get("paper") || "";
    const year = parameters.get("year") || paper.slice(0, 4);
    const kind = parameters.get("kind") || window.location.hash.slice(1);
    if (/^\d{4}$/.test(year)) {
      parameters.delete("year");
      const query = parameters.toString();
      window.location.replace(`years/${year}/${query ? `?${query}` : ""}`);
    } else if ([...directory.querySelectorAll("a")].some(a => a.getAttribute("href") === "kinds/" + kind + "/")) {
      parameters.delete("kind");
      const query = parameters.toString();
      window.location.replace(`kinds/${kind}/${query ? `?${query}` : ""}`);
    }
    return;
  }
  const form = document.querySelector("#statement-filter");
  const query = document.querySelector("#statement-query");
  const exact = document.querySelector("#statement-exact");
  const claims = document.querySelector("#statement-claims");
  const kind = document.querySelector("#statement-kind");
  const year = document.querySelector("#statement-year");
  const paper = document.querySelector("#statement-paper");
  const reset = document.querySelector("#statement-reset");
  const status = document.querySelector("#statement-filter-status");
  const sections = [...document.querySelectorAll(".statement-section")];
  const items = [...document.querySelectorAll(".statement-list li[data-kind]")];
  if (!form || !query || !paper || !reset || !status) return;

  const entries = new Map(items.map(item => {
    const link = item.querySelector("[data-claim]");
    return [item, statementEntry({
      title: link.textContent, paper_title: item.querySelector(":scope > span a").textContent,
      text: link.dataset.claim, has_formulas: link.hasAttribute("data-formulas"),
      symbols: JSON.parse(link.dataset.symbols || "[]"),
      paper_slug: item.dataset.paper, identifier: item.id.slice(("statement-" + item.dataset.paper + "-").length)
    })];
  }));

  const update = () => {
    const words = queryTerms(query.value, exact.checked);
    const wantedKind = kind?.value || "";
    const wantedYear = year?.value || "";
    const wantedPaper = paper.value;
    let visible = 0;
    let fromPaper = 0;
    for (const item of items) {
      const normal = entries.get(item);
      const entry = exact.checked ? statementEntry(normal.item, true) : normal;
      const rank = statementRank(entry, words);
      const matches =
        rank >= (claims.checked ? 1 : 0) &&
        (!wantedKind || item.dataset.kind === wantedKind) &&
        (!wantedYear || item.dataset.year === wantedYear) &&
        (!wantedPaper || item.dataset.paper === wantedPaper);
      item.hidden = !matches;
      if (matches) {
        visible += 1;
        item.querySelector(".paper-name-match")?.remove();
        if (!rank) {
          fromPaper++;
          const label = document.createElement("strong");
          label.className = "paper-name-match";
          label.textContent = matchLabel(entry, words) + " · ";
          item.querySelector(":scope > span").prepend(label);
        }
        showPassage(item, entry, words);
      }
    }
    for (const section of sections) {
      const total = section.querySelectorAll(".statement-list li[data-kind]").length;
      const shown = section.querySelectorAll(".statement-list li[data-kind]:not([hidden])").length;
      section.hidden = shown === 0;
      const sectionCount = section.querySelector("[data-statement-count]");
      if (sectionCount) sectionCount.textContent = shown === total ? `${total}件` : `${total}件中${shown}件`;
    }
    status.textContent = `${items.length}件中${visible}件を表示しています。`;
    if (fromPaper) status.textContent += " 見出し・主張 " + (visible - fromPaper) + "件／原稿名による一致 " + fromPaper + "件";
    const url = new URL(window.location.href);
    const values = { q: query.value.trim(), kind: wantedKind, year: wantedYear, paper: wantedPaper,
      exact: exact.checked ? "1" : "", claims: claims.checked ? "1" : "" };
    for (const [key, value] of Object.entries(values)) {
      value ? url.searchParams.set(key, value) : url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
  };

  const parameters = new URLSearchParams(window.location.search);
  exact.checked = parameters.get("exact") === "1";
  claims.checked = parameters.get("claims") === "1";
  claims.addEventListener("change", update);
  exact.addEventListener("change", update);
  query.value = parameters.get("q") || "";
  if (kind) kind.value = parameters.get("kind") || "";
  if (year) year.value = parameters.get("year") || "";
  paper.value = parameters.get("paper") || "";
  form.addEventListener("input", update);
  form.addEventListener("change", update);
  form.addEventListener("submit", (event) => event.preventDefault());
  reset.addEventListener("click", () => {
    exact.checked = false;
    claims.checked = false;
    form.reset();
    update();
    query.focus();
  });
  update();
})();
