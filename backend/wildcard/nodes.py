import json
from comfy_api.latest import io
from .engine import CONFIG, default_selection, has_random, select_tags
from .engine import default_person, person_has_random, select_person
from .formatting import finish_prompt, merge_prompts


def prompt_outputs():
    return [io.String.Output(display_name='提示词')]


def prompt_result(prompt, report):
    prompt = finish_prompt(prompt)
    return io.NodeOutput(prompt, ui={'text': [prompt], 'tagforge': [report]})


class TagModule(io.ComfyNode):
    module = ""
    label = ""

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="TagForge_" + cls.module.title(),
            display_name=cls.label,
            category="RainSounds/Wildcard",
            description="按字段选择中文具体项。支持手动指定、部分随机和完全随机；不使用的字段保持关闭。",
            inputs=[
                io.Boolean.Input("enabled", display_name="总开关", default=True, label_on="", label_off=""),
                io.String.Input("selection", socketless=True, default=json.dumps(
                    default_selection(cls.module))),
            ],
            outputs=prompt_outputs(),
        )

    @classmethod
    def fingerprint_inputs(cls, enabled, selection):
        return float("nan") if has_random(cls.module, selection, enabled) else "fixed"

    @classmethod
    def execute(cls, enabled, selection):
        prompt, report = select_tags(cls.module, selection, enabled)
        return prompt_result(prompt, report)


class MergeTags(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(node_id="TagForge_Prompt", display_name="提示词合并",
                         category="RainSounds/Wildcard",
                         is_output_node=True,
                         inputs=[io.Autogrow.Input("parts", template=io.Autogrow.TemplatePrefix(
                             input=io.String.Input("part", force_input=True), prefix="标签", min=0)),
                             io.String.Input("extra", default="", multiline=True, display_name="补充标签")],
                         outputs=prompt_outputs())

    @classmethod
    def execute(cls, parts, extra):
        # Do not rewrite weights or character parentheses supplied by connected nodes.
        prompt = merge_prompts([*parts.values(), extra])
        return io.NodeOutput(prompt, ui={"text": [prompt]})


class Person(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(node_id='TagForge_Character', display_name='角色', category='RainSounds/Wildcard',
            description='选择模型角色或原创角色。完整外观、完整服装分别附加资料中的对应标签，默认关闭；切换来源保留各资料库的选择。',
            inputs=[io.Boolean.Input('enabled', display_name='总开关', default=True, label_on='', label_off=''),
                    io.String.Input('selection', socketless=True, default=json.dumps(default_person()))],
            outputs=prompt_outputs())

    @classmethod
    def fingerprint_inputs(cls, enabled, selection):
        return float('nan') if person_has_random(selection, enabled) else 'fixed'

    @classmethod
    def execute(cls, enabled, selection):
        combined, _, _, report = select_person(selection, enabled)
        return prompt_result(combined, report)


class AdultTagModule(io.ComfyNode):
    module = 'nsfw'
    label = 'NSFW'
    @classmethod
    def define_schema(cls):
        return io.Schema(node_id=cls.__name__, display_name=cls.label, category='RainSounds/Wildcard',
            description='先选参与者组合，再用普通下拉选择字段。可连接文本输入。',
            inputs=[io.Boolean.Input('enabled', display_name='总开关', default=False, label_on='', label_off=''),
                    io.String.Input('text', display_name='文本输入', force_input=True, optional=True),
                    io.String.Input('selection', socketless=True, optional=True,
                                    default=json.dumps(default_selection(cls.module)))],
            outputs=prompt_outputs())

    @classmethod
    def fingerprint_inputs(cls, enabled, text='', selection=None):
        return float('nan') if selection and has_random(cls.module, selection, enabled) else 'fixed'

    @classmethod
    def execute(cls, enabled, text='', selection=None):
        prompt, report = select_tags(cls.module, selection, enabled and bool(selection))
        prefix = finish_prompt(text) if enabled else ''
        combined = ' '.join(part for part in (prefix, prompt) if part)
        return prompt_result(combined, report)


NODE_CLASSES = [Person]
NODE_CLASSES += [type('TagForge_' + m['id'].title(), (TagModule,), {'module': m['id'], 'label': m['label']})
                 for m in CONFIG['modules'] if m['id'] not in ('appearance', 'nsfw')]
NODE_CLASSES.append(type('TagForge_NSFW', (AdultTagModule,), {}))
NODE_CLASSES.append(MergeTags)
