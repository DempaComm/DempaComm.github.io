// Use the browser's force model at site generation time. No DOM or npm packages.
import {readFileSync} from "node:fs";

// The browser sources are ES modules even on Node versions that treat .js as CommonJS.
const load = name => import("data:text/javascript;base64," +
  readFileSync(new URL(name, import.meta.url)).toString("base64"));
const {visibleGraph, createLayout, settleLayout} = await load("graph_model.js");
const {defaults} = await load("graph_state.js");
const data = JSON.parse(readFileSync(0, "utf8"));

function settle(citations) {
  const {nodes, edges} = visibleGraph(data, {...defaults, citations});
  const layout = settleLayout(createLayout(nodes, edges), 300, 1);
  // Keep subpixel precision without publishing platform-specific last digits.
  return Object.fromEntries(layout.points.map(({slug, x, y}) =>
    [slug, [Number(x.toFixed(4)), Number(y.toFixed(4))]]));
}

console.log(JSON.stringify({all: settle(false), citations: settle(true)}));
