import {searchKey as normalized} from "./search-terms.js";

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
    } else if (["theorem", "definition", "proposition", "lemma", "corollary", "counterexample"].includes(kind)) {
      parameters.delete("kind");
      const query = parameters.toString();
      window.location.replace(`kinds/${kind}/${query ? `?${query}` : ""}`);
    }
    return;
  }
  const form = document.querySelector("#statement-filter");
  const query = document.querySelector("#statement-query");
  const kind = document.querySelector("#statement-kind");
  const year = document.querySelector("#statement-year");
  const paper = document.querySelector("#statement-paper");
  const reset = document.querySelector("#statement-reset");
  const status = document.querySelector("#statement-filter-status");
  const sections = [...document.querySelectorAll(".statement-section")];
  const items = [...document.querySelectorAll(".statement-list li[data-kind]")];
  if (!form || !query || !paper || !reset || !status) return;

  const searchText = new Map(items.map(item => [item, normalized(item.textContent)]));

  const update = () => {
    const words = normalized(query.value).split(/\s+/).filter(Boolean);
    const wantedKind = kind?.value || "";
    const wantedYear = year?.value || "";
    const wantedPaper = paper.value;
    let visible = 0;
    for (const item of items) {
      const matches =
        words.every(word => searchText.get(item).includes(word)) &&
        (!wantedKind || item.dataset.kind === wantedKind) &&
        (!wantedYear || item.dataset.year === wantedYear) &&
        (!wantedPaper || item.dataset.paper === wantedPaper);
      item.hidden = !matches;
      if (matches) visible += 1;
    }
    for (const section of sections) {
      const total = section.querySelectorAll(".statement-list li[data-kind]").length;
      const shown = section.querySelectorAll(".statement-list li[data-kind]:not([hidden])").length;
      section.hidden = shown === 0;
      const sectionCount = section.querySelector("[data-statement-count]");
      if (sectionCount) sectionCount.textContent = shown === total ? `${total}件` : `${total}件中${shown}件`;
    }
    status.textContent = `${items.length}件中${visible}件を表示しています。`;
    const url = new URL(window.location.href);
    const values = { q: query.value.trim(), kind: wantedKind, year: wantedYear, paper: wantedPaper };
    for (const [key, value] of Object.entries(values)) {
      value ? url.searchParams.set(key, value) : url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
  };

  const parameters = new URLSearchParams(window.location.search);
  query.value = parameters.get("q") || "";
  if (kind) kind.value = parameters.get("kind") || "";
  if (year) year.value = parameters.get("year") || "";
  paper.value = parameters.get("paper") || "";
  form.addEventListener("input", update);
  form.addEventListener("change", update);
  form.addEventListener("submit", (event) => event.preventDefault());
  reset.addEventListener("click", () => {
    form.reset();
    update();
    query.focus();
  });
  update();
})();
