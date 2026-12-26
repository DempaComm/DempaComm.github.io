(() => {
  "use strict";
  const regions = [...document.querySelectorAll(".math-scroll")];
  let frame = 0;
  const updateScrollRegions = () => {
    frame = 0;
    // Read all widths before changing the DOM. A long paper can contain
    // thousands of inline formulae and would otherwise reflow for each one.
    const overflow = regions.map(region => region.scrollWidth > region.clientWidth + 1);
    regions.forEach((region, index) => {
      const overflowing = overflow[index];
      if (region.hasAttribute("tabindex") && region.classList.contains("math-overflow") === overflowing) return;
      region.tabIndex = overflowing ? 0 : -1;
      region.classList.toggle("math-overflow", overflowing);
      if (overflowing) {
        region.setAttribute("role", "region");
        region.setAttribute("aria-label", "数式・表（左右の矢印キーでスクロールできます）");
      } else {
        region.removeAttribute("role");
        region.removeAttribute("aria-label");
      }
    });
  };
  const schedule = () => {
    if (!frame) frame = requestAnimationFrame(updateScrollRegions);
  };
  if (typeof ResizeObserver !== "undefined") {
    const observer = new ResizeObserver(schedule);
    regions.forEach(region => observer.observe(region));
  }
  window.addEventListener("resize", schedule);
  window.addEventListener("load", schedule);
  document.fonts?.ready.then(schedule);
  schedule();

  function buildContents() {
    const article = document.querySelector("article.ltx_document");
    if (!article) return;
    // Copy prose and whole formulas only. Cloning a heading wholesale also
    // duplicates anchor ids, links, and keyboard controls for wide equations.
    function headingLabel(heading) {
      const label = document.createDocumentFragment();
      const copy = node => {
        if (node.nodeType === Node.TEXT_NODE) {
          label.append(node.textContent.replace(/\s+/g, " "));
        } else if (node.localName === "math") {
          const formula = node.cloneNode(true);
          formula.setAttribute("display", "inline");
          for (const part of [formula, ...formula.querySelectorAll("*")]) {
            for (const attr of ["id", "href", "xlink:href", "tabindex"]) part.removeAttribute(attr);
          }
          label.append(formula);
        } else if (node.nodeType === Node.ELEMENT_NODE && !node.matches(".ltx_note,script,style")) {
          for (const child of node.childNodes) copy(child);
        }
      };
      copy(heading);
      return label;
    }
    const sections = [...article.querySelectorAll(
      "section:is(.ltx_section,.ltx_subsection,.ltx_subsubsection,.ltx_bibliography)[id]"
    )].map(section => {
      const bibliography = section.classList.contains("ltx_bibliography");
      const heading = section.querySelector(":scope > .ltx_title");
      const generic = !heading || /^(?:references|bibliography|参考文献)$/i.test(heading.textContent.trim());
      const title = bibliography && generic ? "参考文献" : heading && headingLabel(heading);
      return {section, title, bibliography};
    }).filter(entry => entry.title);
    if (sections.length < 2 && !sections.some(entry => entry.bibliography)) return;
    const contents = document.createElement("details");
    contents.className = "reader-toc";
    contents.dataset.pagefindIgnore = "";
    const summary = document.createElement("summary");
    const nav = document.createElement("nav");
    nav.setAttribute("aria-label", "本文の節へ移動");
    contents.append(summary, nav);
    const linkTo = (target, title, level = "") => {
      const link = document.createElement("a");
      link.href = "#" + encodeURIComponent(target.id);
      link.append(title);
      link.className = level;
      link.addEventListener("click", () => {
        contents.open = false;
        if (!target.hasAttribute("tabindex")) target.tabIndex = -1;
        target.focus({preventScroll: true});
      });
      nav.append(link);
      return link;
    };
    const top = linkTo(article, "本文の先頭");
    const original = article.querySelector(".ltx_TOC");
    if (original) {
      if (!original.id) original.id = "dempa-original-toc";
      linkTo(original, "原稿の目次");
    }
    const bibLabels = sections.filter(entry => entry.bibliography)
      .map(entry => (entry.title.textContent ?? entry.title).trim());
    let bibNumber = 0;
    for (const entry of sections) {
      if (entry.bibliography) {
        const label = bibLabels[bibNumber++];
        if (bibLabels.filter(name => name === label).length > 1) {
          entry.title = label + "（" + bibNumber + "）";
        }
      }
      const level = ["subsection", "subsubsection"].find(name =>
        entry.section.classList.contains("ltx_" + name));
      entry.link = linkTo(entry.section, entry.title, level);
    }
    article.closest(".ltx_page_main").before(contents);
    let active, pending = false;
    const update = () => {
      pending = false;
      let low = 0, high = sections.length;
      const threshold = summary.offsetHeight + 32;
      while (low < high) {
        const mid = (low + high) >> 1;
        if (sections[mid].section.getBoundingClientRect().top <= threshold) low = mid + 1;
        else high = mid;
      }
      // Even a short bibliography can be reached when the document cannot
      // scroll far enough to align its heading with the sticky summary.
      if (scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2) {
        low = sections.length;
      }
      const next = sections[low - 1]?.link || top;
      if (active === next) return;
      active?.removeAttribute("aria-current");
      active = next;
      active.setAttribute("aria-current", "location");
      summary.replaceChildren("目次　", ...[...active.childNodes].map(node => node.cloneNode(true)));
    };
    const refresh = () => {
      if (!pending) requestAnimationFrame(update);
      pending = true;
    };
    contents.addEventListener("toggle", () => {
      if (contents.open) nav.scrollTop = active.offsetTop - nav.clientHeight / 3;
    });
    contents.addEventListener("keydown", event => {
      if (event.key === "Escape") { contents.open = false; summary.focus(); }
    });
    document.addEventListener("click", event => {
      if (!contents.contains(event.target)) contents.open = false;
    });
    for (const name of ["load", "resize", "scroll", "pageshow"]) {
      window.addEventListener(name, refresh, {passive: true});
    }
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(refresh).observe(article);
    update();
  }
  buildContents();

  const footnotes = [];
  for (const note of document.querySelectorAll(".ltx_note.ltx_role_footnote")) {
    const mark = note.querySelector(":scope > .ltx_note_mark");
    const content = note.querySelector(".ltx_note_content");
    if (!mark || !content) continue;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "footnote-toggle";
    button.setAttribute("aria-label", `脚注${mark.textContent.trim()}`);
    if (!content.id) {
      let identifier = `dempa-footnote-${footnotes.length + 1}`;
      while (document.getElementById(identifier)) identifier += "-note";
      content.id = identifier;
    }
    button.setAttribute("aria-controls", content.id);
    const setOpen = (open) => {
      content.hidden = !open;
      button.setAttribute("aria-expanded", String(open));
      schedule();
    };
    mark.replaceWith(button);
    button.append(mark);
    note.classList.add("footnote-interactive");
    setOpen(false);
    button.addEventListener("click", () => setOpen(content.hidden));
    note.addEventListener("keydown", event => {
      if (event.key === "Escape" && !content.hidden) {
        event.preventDefault();
        setOpen(false);
        button.focus({preventScroll: true});
      }
    });
    footnotes.push({note, setOpen});
  }
  document.addEventListener("click", event => {
    for (const {note, setOpen} of footnotes) {
      if (!note.contains(event.target)) setOpen(false);
    }
  });

  // Keep MathML intact: highlight prose using the locally generated Pagefind asset.
  const params = new URLSearchParams(window.location.search);
  if (params.has("highlight")) {
    import("/pagefind/pagefind-highlight.js").then(() => {
      new window.PagefindHighlight({
        highlightParam: "highlight",
        markOptions: {
          className: "pagefind-highlight",
          exclude: ["[data-pagefind-ignore]", "[data-pagefind-ignore] *", "math", "math *", "script", "style"],
          done: () => {
            for (const {note, setOpen} of footnotes) {
              if (note.querySelector("mark.pagefind-highlight")) setOpen(true);
            }
            const hash = window.location.hash.slice(1);
            let identifier = hash;
            try { identifier = decodeURIComponent(hash); } catch { /* Keep a literal malformed fragment. */ }
            const anchor = identifier ? document.getElementById(identifier) : null;
            const follows = node => !anchor || anchor.contains(node) ||
              (anchor.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING);
            let match;
            if (params.get("formula") === "1" && params.get("highlight")) {
              const query = params.get("highlight").replace(/\s+/gu, "");
              match = [...document.querySelectorAll("article.ltx_document math")].find(node =>
                follows(node) && node.textContent.replace(/\s+/gu, "").includes(query));
              match?.classList.add("reader-formula-hit");
            }
            match ||= [...document.querySelectorAll("mark.pagefind-highlight")].find(follows);
            const matchedNote = match?.closest(".footnote-interactive");
            if (matchedNote) footnotes.find(entry => entry.note === matchedNote)?.setOpen(true);
            const target = matchedNote || match || anchor;
            matchedNote?.querySelector(".footnote-toggle")?.focus({preventScroll: true});
            target?.scrollIntoView({block: "start"});
            schedule();
          }
        }
      });
    }).catch(error => console.warn("検索語の強調を読み込めませんでした。", error));
  }
})();
