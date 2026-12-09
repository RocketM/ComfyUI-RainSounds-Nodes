from server import PromptServer
from .backend.wildcard.nodes import NODE_CLASSES
from .backend.wildcard.api import register
from .backend.lora.group_loader import NODE_CLASS_MAPPINGS as GROUP_NODES, NODE_DISPLAY_NAME_MAPPINGS as GROUP_NAMES
from .backend.lora.group_stack import NODE_CLASS_MAPPINGS as STACK_NODES, NODE_DISPLAY_NAME_MAPPINGS as STACK_NAMES

WEB_DIRECTORY = "./web"
register(PromptServer.instance.routes)
register(PromptServer.instance.routes, legacy=True)

# ComfyUI's class registry supports V3 wildcard classes and classic LoRA loaders together.
# Retain historical wildcard IDs so existing workflows keep their connections and choices.
_schemas = [(cls, cls.GET_SCHEMA()) for cls in NODE_CLASSES]
NODE_CLASS_MAPPINGS = {schema.node_id: cls for cls, schema in _schemas} | GROUP_NODES | STACK_NODES
NODE_DISPLAY_NAME_MAPPINGS = {schema.node_id: schema.display_name for cls, schema in _schemas} | GROUP_NAMES | STACK_NAMES
