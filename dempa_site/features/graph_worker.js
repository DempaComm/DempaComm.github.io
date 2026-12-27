import {settleLayout} from "./graph-model.js";

// Only geometry and link weights cross this boundary. The page owns the SVG.
self.onmessage = ({data: {layout, steps, spacing}}) => {
  self.postMessage(settleLayout(layout, steps, spacing));
};
