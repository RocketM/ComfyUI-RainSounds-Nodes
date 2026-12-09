import json
from comfy_api.latest import io
from .engine import (CONFIG, default_selection, default_character, parse_character,
                     has_random, select_tags, select_character)
from .engine import default_person, person_has_random, select_person
from . import compatibility


class TagModule(io.ComfyNode):
    module = ""
    label = ""
    legacy = False

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="TagForge_" + (cls.module if cls.legacy else cls.module.title()),
            display_name=cls.label + " Wildcard",
            category="RainSounds/Wildcard",
            is_deprecated=cls.legacy,
            description="按字段选择中文具体项。支持手动指定、部分随机和完全随机；不使用的字段保持关闭。",
            inputs=[
                io.Boolean.Input("enabled", display_name="总开关", default=True, label_on="", label_off=""),
                io.String.Input("selection", socketless=True, default=json.dumps(
                    (compatibility.default_selection if cls.legacy else default_selection)(cls.module))),
            ],
            outputs=[io.String.Output(display_name="标签提示词" if cls.legacy else "提示词"),
                     io.String.Output(display_name="抽取明细JSON" if cls.legacy else "记录")],
        )

    @classmethod
    def fingerprint_inputs(cls, enabled, selection):
        random_check = compatibility.has_random if cls.legacy else has_random
        return float("nan") if random_check(cls.module, selection, enabled) else "fixed"

    @classmethod
    def execute(cls, enabled, selection):
        prompt, report = (compatibility.select_tags if cls.legacy else select_tags)(cls.module, selection, enabled)
        details = json.dumps(report, ensure_ascii=False, indent=2)
        return io.NodeOutput(prompt, details, ui={"text": [prompt], "tagforge": [report]})


class CharacterLoader(io.ComfyNode):
    profile = "anima"

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="TagForge_" + cls.profile + "_character",
            display_name=CONFIG["profiles"][cls.profile],
            category="RainSounds/Wildcard", is_deprecated=True,
            description="从离线人物表读取身份与外观标签。不会加载模型或 LoRA。随机在完整筛选结果中抽取。",
            inputs=[
                io.Boolean.Input("enabled", display_name="启用", default=True),
                io.String.Input("selection", socketless=True, default=json.dumps(default_character())),
            ],
            outputs=[io.String.Output(display_name="组合"), io.String.Output(display_name="角色"),
                     io.String.Output(display_name="外观"), io.String.Output(display_name="记录")],
        )

    @classmethod
    def fingerprint_inputs(cls, enabled, selection):
        return float("nan") if enabled and parse_character(selection)["mode"] == "random" else "fixed"

    @classmethod
    def execute(cls, enabled, selection):
        prompt, identity, traits, row = select_character(cls.profile, selection, enabled)
        return io.NodeOutput(prompt, identity, traits, json.dumps(row, ensure_ascii=False, indent=2),
                             ui={"text": [prompt], "tagforge": [row]})


class MergeTags(io.ComfyNode):
    legacy = False
    @classmethod
    def define_schema(cls):
        return io.Schema(node_id="TagForge_merge" if cls.legacy else "TagForge_Prompt", display_name="提示词合并",
                         category="RainSounds/Wildcard", is_deprecated=cls.legacy,
                         is_output_node=True,
                         inputs=[io.Autogrow.Input("parts", template=io.Autogrow.TemplatePrefix(
                             input=io.String.Input("part", force_input=True), prefix="标签", min=0)),
                             io.String.Input("extra", default="", multiline=True, display_name="补充标签")],
                         outputs=[io.String.Output(display_name="提示词")])

    @classmethod
    def execute(cls, parts, extra):
        # Do not rewrite weights or character parentheses supplied by connected nodes.
        tags = [t.strip() for text in [*parts.values(), extra] for t in text.split(",") if t.strip()]
        prompt = ", ".join(dict.fromkeys(tags))
        return io.NodeOutput(prompt, ui={"text": [prompt]})


class Person(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(node_id='TagForge_Character', display_name='角色 Wildcard', category='RainSounds/Wildcard',
            description='选择模型角色或原创角色。完整外观、完整服装分别附加资料中的对应标签，默认关闭；切换来源保留各资料库的选择。',
            inputs=[io.Boolean.Input('enabled', display_name='总开关', default=True, label_on='', label_off=''),
                    io.String.Input('selection', socketless=True, default=json.dumps(default_person()))],
            outputs=[io.String.Output(display_name='组合'), io.String.Output(display_name='身份'),
                     io.String.Output(display_name='外观'), io.String.Output(display_name='记录'),
                     io.String.Output(display_name='服装')])

    @classmethod
    def fingerprint_inputs(cls, enabled, selection):
        return float('nan') if person_has_random(selection, enabled) else 'fixed'

    @classmethod
    def execute(cls, enabled, selection):
        combined, identity, appearance, report = select_person(selection, enabled)
        return io.NodeOutput(combined, identity, appearance, json.dumps(report, ensure_ascii=False, indent=2),
                             report.get('clothing_prompt', ''),
                             ui={'text': [combined], 'tagforge': [report]})


class TextInterface(io.ComfyNode):
    ident = ''
    label = ''

    @classmethod
    def define_schema(cls):
        return io.Schema(node_id=cls.ident, display_name=cls.label + " Wildcard", category='RainSounds/Wildcard',
            description='预留文本接口。开启时原样传递已连接文本；没有内置行为词库或随机组合功能。',
            inputs=[io.Boolean.Input('enabled', display_name='总开关', default=False, label_on='', label_off=''),
                    io.String.Input('text', display_name='文本输入', force_input=True, optional=True)],
            outputs=[io.String.Output(display_name='文本输出')])

    @classmethod
    def execute(cls, enabled, text=''):
        return io.NodeOutput(text if enabled else '')


NODE_CLASSES = [Person]
NODE_CLASSES += [type('TagForge_' + m['id'].title(), (TagModule,), {'module': m['id'], 'label': m['label']})
                 for m in CONFIG['modules'] if m['id'] != 'appearance']
NODE_CLASSES += [type(ident, (TextInterface,), {'ident': ident, 'label': label})
                 for ident, label in [('TagForge_NSFW_Solo', 'NSFW 单人'), ('TagForge_NSFW_Group', 'NSFW 多人')]]
NODE_CLASSES.append(MergeTags)
# Preserve previous node IDs, output sockets and saved states without exposing duplicates in the menu.
NODE_CLASSES += [type("TagForge_" + m["id"], (TagModule,), {"module": m["id"], "label": m["label"], 'legacy': True})
                for m in CONFIG["modules"]]
NODE_CLASSES += [type("TagForge_" + profile + "_character", (CharacterLoader,), {"profile": profile})
                 for profile in CONFIG["profiles"]]
NODE_CLASSES.append(type('TagForge_merge', (MergeTags,), {'legacy': True}))
