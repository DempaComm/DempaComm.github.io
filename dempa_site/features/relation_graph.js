import {visibleGraph, createLayout, stepLayout, fitView} from "./graph-model.js";
import {searchKey} from "../search-terms.js";
import {html, makeSvg, button, link, shortTitle} from "./graph-dom.js";
import {defaults, readOptions as parseOptions, optionsUrl} from "./graph-state.js";
import {paintLabels as paintLabelsView, highlight as highlightView, draw as drawView} from "./graph-view.js";
import {renderInspector} from "./graph-inspector.js";

const $ = id => document.getElementById(id);
const svg = $("paper-graph");
const workspace = document.querySelector(".graph-explorer");
const inspector = $("graph-detail");
const list = $("graph-paper-list");
const settings = document.querySelector(".graph-settings");
const accessibleList = document.querySelector(".graph-accessible-list");
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
async function start() {
  const response = await fetch("paper-graph.json");
  if (!response.ok) throw new Error(`Graph data: HTTP ${response.status}`);
  const data = await response.json();
  for (const node of data.nodes) {
    node.search_text = searchKey(node.search_text);
    node.titleKey = searchKey(node.title);
  }
  const byId = new Map(data.nodes.map(node => [node.slug, node]));
  const groups = new Map(data.groups.map(group => [group.id, group]));
  const locationKey = () => location.pathname + location.search;
  const readOptions = () => parseOptions(location.search, data, byId, groups);
  let options = readOptions();
  const saved = history.state?.paperGraph;
  const initial = saved?.location === locationKey() ? saved : null;
  let selected = byId.has(initial?.selected) ? initial.selected : options.paper;
  let hovered = "";
  let keyboardSlug = selected;
  let positions = new Map(initial?.positions || []);
  let graph = {nodes: [], edges: []};
  let layout;
  let view;
  let fitted;
  let nodeElements = new Map();
  let edgeElements = [];
  let degrees = new Map();
  let frame = 0;
  let saveTimer = 0;
  let searchTimer = 0;
  let paused = initial?.paused ?? reducedMotion.matches;
  let drag = null;
  let suppressClick = false;
  let expanded = false;
  let expandedScroll = 0;
  let restoring = false;

  const rememberPositions = () => {
    layout?.points.forEach(point => positions.set(point.slug, {x: point.x, y: point.y}));
  };
  const save = () => {
    if (restoring || !view) return;
    rememberPositions();
    const active = document.activeElement;
    history.replaceState({...history.state, paperGraph: {
      location: locationKey(), selected, view: {...view}, fitted: {...fitted},
      positions: [...positions], paused, listOpen: accessibleList.open, settingsOpen: settings.open,
      sidebarScroll: document.querySelector(".graph-sidebar").scrollTop,
      scrollX, scrollY: expanded ? expandedScroll : scrollY,
      focus: {id: active?.id || "", slug: active?.closest("[data-graph-slug]")?.dataset.graphSlug || "",
        list: active?.classList.contains("graph-list-select") || false,
        href: inspector.contains(active) ? active.getAttribute("href") : ""},
    }}, "");
  };
  const saveSoon = () => { clearTimeout(saveTimer); saveTimer = setTimeout(save, 180); };
  const updateUrl = () => history.replaceState(history.state, "", optionsUrl(options, location.href));
  const synchronizeControls = () => {
    for (const key of ["q", "tag", "year", "content", "labels", "spacing"]) {
      $(key === "q" ? "graph-query" : `graph-${key}`).value = options[key];
    }
    $("graph-citations").checked = options.citations;
    for (const key of ["tags", "paths", "explicit", "orphans"]) {
      const input = $("graph-" + key);
      input.checked = !options.citations && options[key];
      input.disabled = options.citations;
    }
    document.querySelectorAll("[data-graph-group]").forEach(element => {
      element.setAttribute("aria-pressed", String(options.group === element.dataset.graphGroup));
    });
    $("graph-all").hidden = !options.paper;
    $("graph-context").hidden = !options.paper;
    $("graph-context").textContent = options.paper ? `${shortTitle(byId.get(options.paper).title, 24)} · ${options.depth}段階のつながり` : "";
  };
  const viewState = () => ({svg, list, options, selected, hovered, graph, layout, view, fitted, nodeElements, edgeElements, degrees, scale});
  const aspect = () => Math.max(0.45, svg.clientWidth / Math.max(1, svg.clientHeight));
  const world = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());
  const scale = () => Math.max(0.1, svg.getScreenCTM()?.a || 1);

  function paintLabels() { paintLabelsView(viewState()); }
  const applyView = () => {
    svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.width} ${view.height}`);
    $("graph-zoom-level").value = `${Math.round(fitted.width / view.width * 100)}%`;
    paintLabels();
  };
  const fit = () => {
    fitted = fitView(layout.points, aspect());
    view = {...fitted};
    applyView();
    saveSoon();
  };
  const zoom = (factor, x, y) => {
    if (!layout) return;
    const anchor = x === undefined ? {x: view.x + view.width / 2, y: view.y + view.height / 2} : world(x, y);
    const nextWidth = Math.max(fitted.width / 6, Math.min(fitted.width * 2, view.width * factor));
    const ratio = nextWidth / view.width;
    view = {x: anchor.x - (anchor.x - view.x) * ratio, y: anchor.y - (anchor.y - view.y) * ratio,
      width: nextWidth, height: view.height * ratio};
    applyView(); saveSoon();
  };
  const pan = (x, y) => {
    view.x += x * view.width * 0.15; view.y += y * view.height * 0.15;
    applyView(); saveSoon();
  };
  function focusNode(slug, scroll = false) {
    const point = layout.byId.get(slug);
    if (point) {
      keyboardSlug = slug;
      nodeElements.forEach(({group}, id) => group.setAttribute("tabindex", id === slug ? "0" : "-1"));
      if (point.x < view.x + 20 || point.x > view.x + view.width - 20 || point.y < view.y + 20 || point.y > view.y + view.height - 20) {
        view.x = point.x - view.width / 2; view.y = point.y - view.height / 2; applyView();
      }
    }
    const target = nodeElements.get(slug)?.group || svg;
    target.focus({preventScroll: true});
    if (scroll) target.scrollIntoView({block: "nearest"});
    saveSoon();
  }
  function highlight() { highlightView(viewState()); }
  function draw() { drawView(viewState()); }
  function animate() {
    cancelAnimationFrame(frame);
    if (paused) return;
    const tick = () => {
      if (document.hidden || paused) { frame = 0; return; }
      let movement = 0;
      for (let step = 0; step < 3; step += 1) movement = stepLayout(layout, options.spacing / 100);
      draw();
      if (layout.iteration < 300 && movement > 0.012) frame = requestAnimationFrame(tick);
      else { frame = 0; saveSoon(); }
    };
    frame = requestAnimationFrame(tick);
  }
  function showInspector(focus = false) {
    renderInspector({inspector, svg, data, byId, groups, options, selected, nodeElements, edgeElements}, {
      clearSelection: () => { selected = ""; showInspector(); highlight(); svg.focus({preventScroll: true}); saveSoon(); },
      filterTag: tag => { options.tag = tag; options.paper = ""; change(true); },
      setDepth: value => { options.depth = value; change(true); },
      openNeighborhood: (slug, selectTarget = false) => {
        options = {...options, q: "", tag: "", year: "", content: "", group: "", paper: slug, depth: 1};
        if (selectTarget) selected = slug;
        change(true);
      },
      select,
      returnToGraph: () => focusNode(selected, true),
    }, focus);
    if (focus) {
      if ($("graph-detail-heading")) revealInspector();
      else { svg.focus({preventScroll: true}); svg.scrollIntoView({block: "nearest"}); }
    }
  }
  function select(slug, focus = false) {
    selected = slug; keyboardSlug = slug;
    nodeElements.forEach(({group}, id) => group.setAttribute("tabindex", id === slug ? "0" : "-1"));
    showInspector(focus); highlight(); saveSoon();
    if (!focus) revealInspector();
  }
  function revealInspector() {
    const heading = $("graph-detail-heading");
    if (!heading) return;
    if (matchMedia("(max-width: 760px)").matches) inspector.scrollIntoView({block: "start"});
    else {
      const sidebar = document.querySelector(".graph-sidebar");
      const position = heading.getBoundingClientRect();
      const bounds = sidebar.getBoundingClientRect();
      if (position.top < bounds.top || position.bottom > bounds.bottom) sidebar.scrollTop = settings.offsetHeight;
    }
  }
  function render(restored = null, focusInspector = false) {
    cancelAnimationFrame(frame);
    if (!restored) rememberPositions();
    graph = visibleGraph(data, {...options, q: searchKey(options.q || "")});
    if (!graph.nodes.some(node => node.slug === selected)) selected = "";
    if (options.citations && options.q.trim() && graph.matches.length === 1 && !selected) {
      selected = graph.matches[0];
    }
    hovered = "";
    layout = createLayout(graph.nodes, graph.edges, positions);
    // Start with an already legible arrangement, then gently settle the remaining forces.
    if (!restored) for (let step = 0; step < (reducedMotion.matches || paused ? 300 : 110); step += 1) stepLayout(layout, options.spacing / 100);
    degrees = new Map(graph.nodes.map(node => [node.slug, 0]));
    graph.edges.forEach(edge => { degrees.set(edge.source, degrees.get(edge.source) + 1); degrees.set(edge.target, degrees.get(edge.target) + 1); });
    svg.replaceChildren(); nodeElements = new Map(); edgeElements = [];
    const lines = makeSvg("g", {class: "graph-links", "aria-hidden": "true"});
    const dots = makeSvg("g", {class: "graph-nodes"});
    if (options.citations) {
      const marker = makeSvg("marker", {id: "citation-arrow", markerUnits: "userSpaceOnUse",
        viewBox: "0 0 18 10", refX: 18, refY: 5, orient: "auto"});
      marker.append(makeSvg("path", {d: "M0 1 L9 5 L0 9 Z", fill: "#efbd77"}));
      const defs = makeSvg("defs");
      defs.append(marker);
      svg.append(defs);
    }
    graph.edges.forEach(edge => {
      const kind = options.citations ? "citation" : options.explicit && edge.explicit.length
        ? "explicit" : options.paths && edge.reading_paths.length ? "paths" : "tags";
      const element = makeSvg("line", {class: "graph-connection " + kind, "vector-effect": "non-scaling-stroke"});
      if (options.citations) element.setAttribute("marker-end", "url(#citation-arrow)");
      lines.append(element); edgeElements.push({element, edge});
    });
    if (!graph.nodes.some(node => node.slug === keyboardSlug)) keyboardSlug = selected || graph.nodes[0]?.slug;
    graph.nodes.forEach(node => {
      const group = makeSvg("g", {class: "graph-point", role: "button", tabindex: node.slug === keyboardSlug ? "0" : "-1",
        "aria-label": `${node.title}、${node.year}年、つながり${degrees.get(node.slug)}件`, "data-graph-slug": node.slug});
      group.style.setProperty("--node-color", groups.get(node.group).color);
      const title = makeSvg("title"); title.textContent = node.title;
      const hit = makeSvg("circle", {class: "graph-point-hit"});
      const ring = makeSvg("circle", {class: "graph-point-ring", "vector-effect": "non-scaling-stroke"});
      const dot = makeSvg("circle", {class: "graph-point-dot"});
      const text = makeSvg("text", {class: "graph-point-label", "aria-hidden": "true"}); text.textContent = shortTitle(node.title);
      group.append(title, hit, ring, dot, text); dots.append(group);
      nodeElements.set(node.slug, {group, dot, hit, ring, text});
      group.addEventListener("pointerenter", event => { if (event.pointerType !== "touch" && !drag) { hovered = node.slug; highlight(); } });
      group.addEventListener("pointerleave", () => { hovered = ""; highlight(); });
      group.addEventListener("focus", () => { hovered = node.slug; highlight(); });
      group.addEventListener("blur", () => { hovered = ""; highlight(); });
      group.addEventListener("click", event => { event.stopPropagation(); if (!suppressClick) select(node.slug, event.detail === 0); });
    });
    svg.append(lines, dots);
    list.replaceChildren();
    [...graph.nodes].sort((a, b) => b.order - a.order).forEach(node => {
      const item = html("li");
      const control = button(node.title, () => select(node.slug, true), "graph-list-select");
      control.dataset.graphSlug = node.slug; item.append(control); list.append(item);
    });
    $("graph-count").textContent = `${graph.nodes.length} / ${data.nodes.length} 原稿 · ${graph.edges.length} つながり`;
    $("graph-list-count").textContent = `${graph.nodes.length}件`;
    if (options.citations) {
      const filtered = graph.matches.length < graph.nodes.length;
      $("graph-count").textContent = (filtered ? "一致 " + graph.matches.length + "件 · 関連を含む " : "")
        + graph.nodes.length + "原稿 · 引用 " + graph.edges.length + "件";
    }
    $("graph-empty").hidden = Boolean(graph.nodes.length);
    synchronizeControls();
    fitted = fitView(layout.points, aspect());
    view = restored?.view && Object.values(restored.view).every(Number.isFinite) && restored.view.width > 0 && restored.view.height > 0
      ? {...restored.view} : {...fitted};
    if (restored?.fitted) fitted = {...restored.fitted};
    draw(); applyView(); showInspector(focusInspector); highlight();
    if (!restored) animate();
    saveSoon();
  }
  function change(focusInspector = false) { clearTimeout(searchTimer); updateUrl(); render(null, focusInspector); }
  const reset = () => {
    clearTimeout(searchTimer); options = {...defaults}; selected = ""; change();
  };

  data.tags.forEach(tag => $("graph-tag").append(new Option(`${tag.name} (${tag.count})`, tag.name)));
  data.years.forEach(year => $("graph-year").append(new Option(`${year}年`, String(year))));
  data.groups.forEach(group => {
    const control = button("", () => { options.group = options.group === group.id ? "" : group.id; change(); }, "graph-group");
    control.dataset.graphGroup = group.id; control.style.setProperty("--group-color", group.color);
    control.append(html("span", "graph-group-dot"), html("span", "", group.label), html("small", "", String(group.count)));
    $("graph-legend").append(control);
  });
  $("graph-query").addEventListener("input", () => {
    options.q = $("graph-query").value;
    if (options.citations) { options.paper = ""; selected = ""; }
    clearTimeout(searchTimer);
    searchTimer = setTimeout(change, 160);
  });
  for (const key of ["tag", "year", "content"]) $(`graph-${key}`).addEventListener("change", event => { options[key] = event.target.value; change(); });
  for (const key of ["tags", "paths", "explicit", "orphans", "citations"]) $("graph-" + key).addEventListener("change", event => { options[key] = event.target.checked; change(); });
  $("graph-labels").addEventListener("change", event => { options.labels = event.target.value; updateUrl(); paintLabels(); saveSoon(); });
  $("graph-spacing").addEventListener("change", event => { options.spacing = Number(event.target.value); change(); });
  $("graph-reset").addEventListener("click", reset);
  $("graph-empty-reset").addEventListener("click", reset);
  $("graph-all").addEventListener("click", () => { options.paper = ""; change(); });
  $("graph-zoom-in").addEventListener("click", () => zoom(0.8));
  $("graph-zoom-out").addEventListener("click", () => zoom(1.25));
  $("graph-view-reset").addEventListener("click", fit);
  document.querySelectorAll("[data-pan-x]").forEach(control => control.addEventListener("click", () => pan(Number(control.dataset.panX), Number(control.dataset.panY))));
  const updateMotion = () => {
    const label = paused ? "配置の動きを再開する" : "配置の動きを止める";
    $("graph-motion").textContent = paused ? "▷" : "Ⅱ";
    $("graph-motion").setAttribute("aria-label", label); $("graph-motion").title = label;
    $("graph-motion").setAttribute("aria-pressed", String(paused));
  };
  $("graph-motion").addEventListener("click", () => {
    paused = !paused; updateMotion();
    if (paused) cancelAnimationFrame(frame);
    else { layout.iteration = 120; animate(); }
    saveSoon();
  });
  reducedMotion.addEventListener("change", () => { if (reducedMotion.matches) { paused = true; cancelAnimationFrame(frame); updateMotion(); } });
  svg.addEventListener("wheel", event => { event.preventDefault(); zoom(Math.exp(Math.max(-80, Math.min(80, event.deltaY)) * 0.003), event.clientX, event.clientY); }, {passive: false});
  svg.addEventListener("pointerdown", event => {
    if (event.pointerType === "touch" || event.button !== 0) return;
    const slug = event.target.closest("[data-graph-slug]")?.dataset.graphSlug;
    drag = {id: event.pointerId, slug, x: event.clientX, y: event.clientY, start: world(event.clientX, event.clientY), moved: false};
    if (slug) { layout.byId.get(slug).pinned = true; cancelAnimationFrame(frame); }
    svg.setPointerCapture(event.pointerId);
  });
  svg.addEventListener("pointermove", event => {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (Math.hypot(dx, dy) > 3) drag.moved = true;
    if (!drag.moved) return;
    svg.classList.add("is-dragging");
    const point = world(event.clientX, event.clientY);
    if (drag.slug) {
      const target = layout.byId.get(drag.slug); target.x = point.x; target.y = point.y; draw();
    } else {
      view.x -= point.x - drag.start.x; view.y -= point.y - drag.start.y; applyView();
    }
  });
  const endDrag = event => {
    if (!drag || event.pointerId !== drag.id) return;
    const {slug, moved} = drag;
    if (slug) layout.byId.get(slug).pinned = false;
    drag = null; svg.classList.remove("is-dragging");
    suppressClick = moved;
    // Pointer capture retargets the click to the canvas, so handle simple node taps here.
    if (slug && !moved && event.type !== "pointercancel") select(slug);
    if (svg.hasPointerCapture(event.pointerId)) svg.releasePointerCapture(event.pointerId);
    setTimeout(() => { suppressClick = false; }, 0);
    saveSoon();
  };
  svg.addEventListener("pointerup", endDrag);
  svg.addEventListener("pointercancel", endDrag);
  svg.addEventListener("keydown", event => {
    const slug = event.target.closest("[data-graph-slug]")?.dataset.graphSlug;
    if (["+", "=", "-", "0"].includes(event.key)) {
      event.preventDefault(); event.key === "0" ? fit() : zoom(event.key === "-" ? 1.25 : 0.8); return;
    }
    if (slug && ["Enter", " "].includes(event.key)) { event.preventDefault(); select(slug, true); return; }
    const direction = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
    if (!direction) return;
    event.preventDefault();
    if (!slug) { pan(...direction); return; }
    const origin = layout.byId.get(slug);
    const candidates = layout.points.filter(point => point.slug !== slug).map(point => {
      const dx = point.x - origin.x, dy = point.y - origin.y;
      const forward = dx * direction[0] + dy * direction[1];
      return {point, forward, score: Math.hypot(dx, dy) + Math.abs(dx * direction[1] - dy * direction[0]) * 2};
    }).filter(candidate => candidate.forward > 0).sort((a, b) => a.score - b.score);
    if (candidates.length) {
      focusNode(candidates[0].point.slug);
    }
  });
  const outside = [...document.body.children].filter(element => !element.contains(workspace) && element.tagName !== "SCRIPT");
  function setExpanded(value) {
    expanded = value;
    if (value) expandedScroll = scrollY;
    workspace.classList.toggle("is-expanded", value);
    document.body.classList.toggle("graph-expanded", value);
    outside.forEach(element => { element.inert = value; });
    $("graph-expand").setAttribute("aria-expanded", String(value));
    $("graph-expand").setAttribute("aria-label", value ? "通常の表示に戻す" : "関係図を広く表示");
    $("graph-expand").title = value ? "通常の表示に戻す" : "広く表示";
    if (!value) { scrollTo(0, expandedScroll); $("graph-expand").focus(); }
  }
  $("graph-expand").addEventListener("click", () => setExpanded(!expanded));
  document.addEventListener("keydown", event => {
    if (!expanded) return;
    if (event.key === "Escape") { event.preventDefault(); setExpanded(false); }
    if (event.key === "Tab") {
      const focusable = [...workspace.querySelectorAll('a, button, input, select, summary, [tabindex="0"]')]
        .filter(element => !element.closest("[hidden]") && element.getClientRects().length);
      const first = focusable[0], last = focusable.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });
  new ResizeObserver(() => {
    if (!view) return;
    if (Math.abs(view.width / view.height - aspect()) < 0.001) { paintLabels(); return; }
    const zoomFactor = fitted.width / view.width;
    const offsetX = (view.x + view.width / 2 - fitted.x - fitted.width / 2) / fitted.width;
    const offsetY = (view.y + view.height / 2 - fitted.y - fitted.height / 2) / fitted.height;
    fitted = fitView(layout.points, aspect());
    const width = fitted.width / zoomFactor, height = fitted.height / zoomFactor;
    view = {width, height, x: fitted.x + fitted.width * (0.5 + offsetX) - width / 2,
      y: fitted.y + fitted.height * (0.5 + offsetY) - height / 2};
    applyView();
  }).observe(svg);
  const restore = state => {
    restoring = true;
    requestAnimationFrame(() => {
      accessibleList.open = state.listOpen || false; settings.open = state.settingsOpen || false;
      const focus = state.focus || {};
      let element = focus.id ? $(focus.id) : null;
      if (focus.href) element = [...inspector.querySelectorAll("a")].find(item => item.getAttribute("href") === focus.href);
      if (focus.slug) element = focus.list ? [...list.querySelectorAll("button")].find(item => item.dataset.graphSlug === focus.slug) : nodeElements.get(focus.slug)?.group;
      element?.focus({preventScroll: true});
      document.querySelector(".graph-sidebar").scrollTop = state.sidebarScroll || 0;
      scrollTo(state.scrollX || 0, state.scrollY || 0); restoring = false;
    });
  };
  addEventListener("scroll", saveSoon, {passive: true});
  document.querySelector(".graph-sidebar").addEventListener("scroll", saveSoon, {passive: true});
  document.addEventListener("focusin", saveSoon);
  document.addEventListener("click", event => { if (event.target.closest("a")) save(); }, true);
  settings.addEventListener("toggle", saveSoon); accessibleList.addEventListener("toggle", saveSoon);
  addEventListener("pagehide", save);
  addEventListener("popstate", () => {
    clearTimeout(searchTimer);
    options = readOptions(); const state = history.state?.paperGraph;
    selected = state?.selected || options.paper; positions = new Map(state?.positions || []);
    render(state); if (state) restore(state);
  });
  updateMotion(); render(initial); if (initial) restore(initial);
}

start().catch(error => {
  console.error(error);
  $("graph-count").textContent = "関係図を読み込めませんでした";
  inspector.replaceChildren(html("h2", "", "関係図を読み込めませんでした"),
    html("p", "", "ページを再読み込みしてください。全原稿の一覧からも探せます。"),
    link("全原稿の一覧へ", "../archive/"));
});
