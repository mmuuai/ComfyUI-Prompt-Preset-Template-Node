import { app } from "/scripts/app.js";

const NODE_TYPES = new Set(["MmuuAIUniversalNodeV060", "MmuuAIUniversalNodeV061", "MmuuAIUniversalNodeV062"]);
const MAX_IMAGES = 16;
const MAX_VIDEOS = 6;
const DEFAULT_WIDTH_SCALE = 4 / 3;
const WIDTH_MARKER = "mmuuaiDefaultWidthV060";

function ensureDefaultWidth(node) {
  node.properties ||= {};
  if (node.properties[WIDTH_MARKER]) return;
  const computed = node.computeSize();
  const currentWidth = Number(node.size?.[0]) || computed[0];
  const currentHeight = Number(node.size?.[1]) || computed[1];
  node.setSize([Math.ceil(currentWidth * DEFAULT_WIDTH_SCALE), currentHeight]);
  node.properties[WIDTH_MARKER] = true;
}

function inputNumber(name, prefix, maximum) {
  const text = String(name || "");
  if (!text.startsWith(prefix)) return 0;
  const value = Number(text.slice(prefix.length));
  return Number.isInteger(value) && value >= 1 && value <= maximum ? value : 0;
}

function hasLink(input) {
  return input?.link != null || (Array.isArray(input?.links) && input.links.length > 0);
}

function refreshInputSeries(node, prefix, type, maximum) {
  const connected = node.inputs
    .filter((input) => inputNumber(input?.name, prefix, maximum) && hasLink(input))
    .map((input) => inputNumber(input.name, prefix, maximum));
  const lastConnected = connected.length ? Math.max(...connected) : 0;
  const visibleCount = Math.min(maximum, Math.max(1, lastConnected + 1));

  for (let number = 1; number <= visibleCount; number += 1) {
    const name = `${prefix}${number}`;
    if (!node.inputs.some((input) => input.name === name)) node.addInput(name, type);
  }
  for (let index = node.inputs.length - 1; index >= 0; index -= 1) {
    const number = inputNumber(node.inputs[index]?.name, prefix, maximum);
    if (number > visibleCount && !hasLink(node.inputs[index])) node.removeInput(index);
  }
}

function refreshDynamicInputs(node) {
  if (!Array.isArray(node.inputs)) return;
  refreshInputSeries(node, "图片", "IMAGE", MAX_IMAGES);
  refreshInputSeries(node, "视频", "VIDEO", MAX_VIDEOS);
  const computed = node.computeSize();
  const currentWidth = Number(node.size?.[0]) || computed[0];
  node.setSize([Math.max(currentWidth, computed[0]), computed[1]]);
  node.graph?.setDirtyCanvas?.(true, true);
}

function scheduleRefresh(node) {
  for (const delay of [100, 500, 1000]) {
    setTimeout(() => refreshDynamicInputs(node), delay);
  }
}

app.registerExtension({
  name: "mmuuai.dynamic-media.v060.1",
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (!NODE_TYPES.has(nodeData?.name)) return;
    const originalCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function (...args) {
      const result = originalCreated?.apply(this, args);
      ensureDefaultWidth(this);
      scheduleRefresh(this);
      return result;
    };
    const originalConnectionsChange = nodeType.prototype.onConnectionsChange;
    nodeType.prototype.onConnectionsChange = function (...args) {
      const result = originalConnectionsChange?.apply(this, args);
      setTimeout(() => refreshDynamicInputs(this), 0);
      return result;
    };
  },
  nodeCreated(node) {
    if (NODE_TYPES.has(node.comfyClass)) {
      ensureDefaultWidth(node);
      scheduleRefresh(node);
    }
  },
  loadedGraphNode(node) {
    if (NODE_TYPES.has(node.comfyClass)) {
      ensureDefaultWidth(node);
      scheduleRefresh(node);
    }
  },
});
