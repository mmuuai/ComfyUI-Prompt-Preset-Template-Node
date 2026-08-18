from .node import (
    MmuuAIUniversalNode, MmuuAIUniversalNodeLegacy, MmuuAIUniversalNodeV060Legacy,
    MmuuAIUniversalNodeV061Legacy,
)

NODE_CLASS_MAPPINGS = {
    "MmuuAIUniversalNodeV054": MmuuAIUniversalNodeLegacy,
    "MmuuAIUniversalNodeV060": MmuuAIUniversalNodeV060Legacy,
    "MmuuAIUniversalNodeV061": MmuuAIUniversalNodeV061Legacy,
    "MmuuAIUniversalNodeV062": MmuuAIUniversalNode,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "MmuuAIUniversalNodeV054": "mmuuai万能节点（旧版兼容 V054）",
    "MmuuAIUniversalNodeV060": "mmuuai万能节点（旧版兼容 V060）",
    "MmuuAIUniversalNodeV061": "mmuuai万能节点（旧版兼容 V061）",
    "MmuuAIUniversalNodeV062": "mmuuai万能节点",
}
WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
