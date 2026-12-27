import {neighborhood} from "./graph-model.js";
import {html, makeSvg, button, shortTitle} from "./graph-dom.js";

// Leave retained elements in place, including the focused SVG button or list item.
function reconcile(parent, children) {
  const visible = new Set(children);
  for (const element of Array.from(parent.children)) {
    if (!visible.has(element)) element.remove();
  }
  let next = parent.firstChild;
  for (const element of children) {
    if (element === next) next = next.nextSibling;
    else parent.insertBefore(element, next);
  }
}

function set(element, name, value) {
  const text = String(value);
  if (element.getAttribute(name) !== text) element.setAttribute(name, text);
}

export function createGraphView(svg, list, groups, on) {
  const lines = makeSvg("g", {class: "graph-links", "aria-hidden": "true"});
  const dots = makeSvg("g", {class: "graph-nodes"});
  const defs = makeSvg("defs");
  const arrow = makeSvg("marker", {id: "citation-arrow", markerUnits: "userSpaceOnUse",
    viewBox: "0 0 18 10", refX: 18, refY: 5, orient: "auto"});
  arrow.append(makeSvg("path", {d: "M0 1 L9 5 L0 9 Z", fill: "#efbd77"}));
  defs.append(arrow);
  svg.append(lines, dots);
  const nodes = new Map(), edges = new Map();

  function createNode(node) {
    const group = makeSvg("g", {class: "graph-point", role: "button", "data-graph-slug": node.slug});
    group.style.setProperty("--node-color", groups.get(node.group).color);
    const title = makeSvg("title"); title.textContent = node.title;
    const hit = makeSvg("circle", {class: "graph-point-hit"});
    const ring = makeSvg("circle", {class: "graph-point-ring", "vector-effect": "non-scaling-stroke"});
    const dot = makeSvg("circle", {class: "graph-point-dot"});
    const text = makeSvg("text", {class: "graph-point-label", "aria-hidden": "true", y: 4, "font-size": 11.5});
    text.textContent = shortTitle(node.title);
    group.append(title, hit, ring, dot, text);
    group.addEventListener("pointerenter", event => { if (event.pointerType !== "touch") on.hover(node.slug); });
    group.addEventListener("pointerleave", () => on.hover(""));
    group.addEventListener("focus", () => on.hover(node.slug));
    group.addEventListener("blur", () => on.hover(""));
    group.addEventListener("click", event => { event.stopPropagation(); on.click(node.slug, event.detail === 0); });
    const item = html("li");
    const control = button(node.title, () => on.select(node.slug, true), "graph-list-select");
    control.dataset.graphSlug = node.slug;
    item.append(control);
    return {group, dot, hit, ring, text, item, control, links: [],
      labelWidth: Array.from(text.textContent).length * 10.5 + 6};
  }

  // The caches are bounded by the catalog. Only the active subset participates
  // in keyboard navigation, label placement, highlighting and edge traversal.
  return (graph, options, keyboardSlug) => {
    if (options.citations && !defs.parentNode) svg.prepend(defs);
    if (!options.citations) defs.remove();
    const nodeElements = new Map();
    for (const node of graph.nodes) {
      if (!nodes.has(node.slug)) nodes.set(node.slug, createNode(node));
      const elements = nodes.get(node.slug);
      elements.links.length = 0;
      nodeElements.set(node.slug, elements);
    }
    const edgeElements = graph.edges.map(edge => {
      const kind = options.citations ? "citation" : options.explicit && edge.explicit.length
        ? "explicit" : options.paths && edge.reading_paths.length ? "paths" : "tags";
      if (!edges.has(edge)) {
        const element = makeSvg("line", {class: "graph-connection " + kind, "vector-effect": "non-scaling-stroke"});
        if (options.citations) element.setAttribute("marker-end", "url(#citation-arrow)");
        edges.set(edge, {element, edge, kind});
      }
      const entry = edges.get(edge);
      if (entry.kind !== kind) {
        entry.element.classList.replace(entry.kind, kind);
        entry.kind = kind;
      }
      nodeElements.get(edge.source).links.push(entry);
      nodeElements.get(edge.target).links.push(entry);
      return entry;
    });
    for (const node of graph.nodes) {
      const {group, links} = nodeElements.get(node.slug);
      set(group, "tabindex", node.slug === keyboardSlug ? "0" : "-1");
      set(group, "aria-label", `${node.title}、${node.year}年、つながり${links.length}件`);
    }
    reconcile(lines, edgeElements.map(entry => entry.element));
    reconcile(dots, [...nodeElements.values()].map(entry => entry.group));
    reconcile(list, [...graph.nodes].sort((a, b) => b.order - a.order).map(node => nodeElements.get(node.slug).item));
    return {nodeElements, edgeElements, arrow};
  };
}

export function paintLabels(state) {
  const {options, layout, view, fitted, nodeElements, labels, arrow} = state;
  if (!view) return;
  const zoom = fitted.width / view.width;
  const {unit, width, order} = labels;
  const densityScale = Math.min(1, Math.max(0.62, width / 760));
  const limit = Math.ceil(Math.max(3, Math.floor(width / 115)) * Math.min(10, zoom ** 1.8));
  if (options.citations) {
    set(arrow, "markerWidth", 18 * unit);
    set(arrow, "markerHeight", 10 * unit);
  }
  const occupied = [];
  let shown = 0;
  for (const {slug, important, neighbor} of order) {
    const elements = nodeElements.get(slug), point = layout.byId.get(slug);
    const radius = (3.4 + Math.sqrt(elements.links.length) * 1.1) * densityScale;
    // Keep the glyph, hit target, ring and title in screen pixels. One group
    // transform replaces separate geometry writes for every child on zoom.
    if (elements.unit !== unit) place(elements, point, unit);
    if (elements.radius !== radius) {
      elements.radius = radius;
      set(elements.dot, "r", radius);
      set(elements.hit, "r", Math.max(13, radius + 5));
      set(elements.ring, "r", radius + 5);
    }
    const labelWidth = elements.labelWidth * unit;
    const leftLabel = point.x + (radius + 7) * unit + labelWidth > view.x + view.width - 12 * unit;
    const offset = (leftLabel ? -1 : 1) * (radius + 7);
    if (elements.offset !== offset) {
      elements.offset = offset;
      set(elements.text, "text-anchor", leftLabel ? "end" : "start");
      set(elements.text, "x", offset);
    }
    let show = important || options.labels === "all" || (options.labels === "auto" && (neighbor || shown < limit));
    if (point.x < view.x || point.x > view.x + view.width || point.y < view.y || point.y > view.y + view.height) show = false;
    if (show) {
      const box = {x: leftLabel ? point.x - (radius + 7) * unit - labelWidth : point.x + (radius + 5) * unit,
        y: point.y - 10 * unit, width: labelWidth, height: 21 * unit};
      if (options.labels !== "all" && !important && occupied.some(other =>
        box.x < other.x + other.width && box.x + box.width > other.x &&
        box.y < other.y + other.height && box.y + box.height > other.y)) show = false;
      if (show) { occupied.push(box); shown += 1; }
    }
    if (show !== elements.visible) {
      elements.visible = show;
      elements.text.classList.toggle("is-visible", show);
    }
  }
}

export function highlight(state) {
  const {selected, hovered, graph, nodeElements, edgeElements, labels} = state;
  const active = hovered || selected;
  const neighbors = active ? neighborhood(active, graph.edges) : null;
  const order = [];
  nodeElements.forEach((elements, slug) => {
    const neighbor = Boolean(neighbors?.has(slug));
    const important = slug === hovered || slug === selected;
    order.push({slug, important, neighbor, degree: elements.links.length});
    elements.group.classList.toggle("is-dimmed", Boolean(active && !neighbor));
    elements.group.classList.toggle("is-selected", slug === selected);
    elements.group.classList.toggle("is-highlighted", slug === active);
    set(elements.group, "aria-pressed", slug === selected);
    set(elements.control, "aria-pressed", slug === selected);
  });
  edgeElements.forEach(({element, edge}) => {
    const connected = edge.source === active || edge.target === active;
    element.classList.toggle("is-highlighted", Boolean(active && connected));
    element.classList.toggle("is-dimmed", Boolean(active && !connected));
  });
  labels.order = order.sort((a, b) => b.important - a.important || b.neighbor - a.neighbor ||
    b.degree - a.degree || a.slug.localeCompare(b.slug));
  paintLabels(state);
}

function place(elements, point, unit) {
  elements.unit = unit;
  set(elements.group, "transform", `translate(${point.x},${point.y}) scale(${unit})`);
}

export function draw({layout, nodeElements, edgeElements, labels}) {
  layout.points.forEach(point => place(nodeElements.get(point.slug), point, labels.unit));
  edgeElements.forEach(({element, edge}) => {
    const a = layout.byId.get(edge.source), b = layout.byId.get(edge.target);
    set(element, "x1", a.x); set(element, "y1", a.y);
    set(element, "x2", b.x); set(element, "y2", b.y);
  });
}

export function movePoint(state, point) {
  const elements = state.nodeElements.get(point.slug);
  place(elements, point, state.labels.unit);
  for (const {edge, element} of elements.links) {
    const end = edge.source === point.slug ? "1" : "2";
    set(element, "x" + end, point.x);
    set(element, "y" + end, point.y);
  }
  // A moved label may free space for a different one, even on an unrelated node.
  paintLabels(state);
}
