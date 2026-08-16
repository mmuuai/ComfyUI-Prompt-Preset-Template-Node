import { app } from "/scripts/app.js";

const NODE_TYPE = "MmuuAIUniversalNodeV054";
const PREFIX = "图片";
const MAX_IMAGES = 16;
const DEFAULT_WIDTH_SCALE = 4 / 3;
const WIDTH_MARKER = "mmuuaiDefaultWidthV054";

function ensureDefaultWidth(node) {
  node.properties ||= {};
  if (node.properties[WIDTH_MARKER]) return;
  const computed = node.computeSize();
  const currentWidth = Number(node.size?.[0]) || computed[0];
  const currentHeight = Number(node.size?.[1]) || computed[1];
  node.setSize([Math.ceil(currentWidth * DEFAULT_WIDTH_SCALE), currentHeight]);
  node.properties[WIDTH_MARKER] = true;
}

function imageNumber(name) {
  const match = /^图片(\d+)$/.exec(String(name || ""));
  const value = match ? Number(match[1]) : 0;
  return value >= 1 && value <= MAX_IMAGES ? value : 0;
}

function hasLink(input) {
  return input?.link != null || (Array.isArray(input?.links) && input.links.length > 0);
}

function refreshImageInputs(node) {
  if (!Array.isArray(node.inputs)) return;
  const connected = node.inputs
    .filter((input) => imageNumber(input?.name) && hasLink(input))
    .map((input) => imageNumber(input.name));
  const lastConnected = connected.length ? Math.max(...connected) : 0;
  const visibleCount = Math.min(MAX_IMAGES, Math.max(1, lastConnected + 1));

  for (let number = 1; number <= visibleCount; number += 1) {
    const name = `${PREFIX}${number}`;
    if (!node.inputs.some((input) => input.name === name)) node.addInput(name, "IMAGE");
  }
  for (let index = node.inputs.length - 1; index >= 0; index -= 1) {
    const number = imageNumber(node.inputs[index]?.name);
    if (number > visibleCount && !hasLink(node.inputs[index])) node.removeInput(index);
  }
  const computed = node.computeSize();
  const currentWidth = Number(node.size?.[0]) || computed[0];
  node.setSize([Math.max(currentWidth, computed[0]), computed[1]]);
  node.graph?.setDirtyCanvas?.(true, true);
}

function scheduleRefresh(node) {
  for (const delay of [100, 500, 1000]) {
    setTimeout(() => refreshImageInputs(node), delay);
  }
}

app.registerExtension({
  name: "mmuuai.dynamic-images.v054",
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData?.name !== NODE_TYPE) return;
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
      setTimeout(() => refreshImageInputs(this), 0);
      return result;
    };
  },
  nodeCreated(node) {
    if (node.comfyClass === NODE_TYPE) {
      ensureDefaultWidth(node);
      scheduleRefresh(node);
    }
  },
  loadedGraphNode(node) {
    if (node.comfyClass === NODE_TYPE) {
      ensureDefaultWidth(node);
      scheduleRefresh(node);
    }
  },
});
