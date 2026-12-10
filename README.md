<h1 align="center">RainSounds Nodes</h1>
<p align="center">在 ComfyUI 里用中文挑选提示词，按组管理 LoRA。</p>
<p align="center"><a href="#安装">安装</a> · <a href="#从示例开始">示例工作流</a> · <a href="#提示词节点">提示词节点</a> · <a href="#服装与角色扮演">服装与角色扮演</a> · <a href="#lora-分组">LoRA 分组</a></p>

## 安装

在 ComfyUI 的 `custom_nodes` 目录运行：

```bash
git clone https://github.com/RocketM/ComfyUI-RainSounds-Nodes.git
```

重启 ComfyUI，按 **Ctrl+F5** 刷新页面，从节点菜单的 **RainSounds** 分类添加节点。需要支持 V3 节点 API（`comfy_api.latest`）的 ComfyUI，不需要额外安装 Python 依赖。角色、画师和标签词表随插件提供，可离线使用。

## 从示例开始

把工作流 JSON 拖到 ComfyUI 画布上：

| 我想做什么 | 示例工作流 |
|---|---|
| 第一次试用：不加载模型，直接查看生成的提示词 | [Wildcard 文本工作流](examples/01-wildcard-text.json) |
| 给 SDXL 模型加载一组 LoRA | [Group LoRA Loader](examples/02-group-lora-loader.json) |
| 把多个 LoRA 分组接到同一个 Loader | [Group LoRA Stack](examples/03-group-lora-stack.json) |

后两个示例需要选择本机的 checkpoint 和 LoRA，插件不附带模型权重。

## 提示词节点

在 **RainSounds / Wildcard** 中添加角色、服装、饰品、动作、道具、场景、镜头、画风或 NSFW 节点，把各自的 `提示词` 输出接到 **提示词合并**。每个输出都是 `STRING`：非空文本以英文逗号结尾，未选内容时不输出多余逗号。

节点默认使用 **手动指定**，具体字段默认 `⛔`。打开下拉后可输入中文或原始标签搜索；选择 `🎲` 后，执行时从该字段完整候选池中抽取。

**角色**　先选来源，再选系列和角色。支持 Anima、Anima 2.9B、Krea 2、MOSS-Image、WAI-illustrious-SDXL、Danbooru 和原创角色。默认只输出角色触发词；只有所选角色有对应记录时，才显示「完整外观」「完整服装」开关。两项默认关闭，也可通过「调整外观」手动补充。切换来源会保留各来源的选择。

Anima 使用 AnimaDex 补充角色资料，新增角色按 `Anima-1.0.csv` 核对触发词。页面关联的 LoRA 仅作为推荐信息，不用于筛除角色，也不会自动加载；Anima 2.9B 保留其独立候选名单。

**饰品、动作、道具、场景、镜头**　按需要选择具体字段。场景分为室内、室外和幻想；选择分支后只显示对应地点。未启用的字段不参与手动模式输出。

**画风**　从上到下依次选择 **画师来源 → 画师权重 → 画师**。单击「画师权重」打开 ComfyUI 原生输入弹窗；默认值为 `0.6,0.3,0.2`，按 Enter 确认、Esc 取消。画师设为 🎲 时，节点从所选来源抽取三位不同画师，依次赋权；只填两个权重就抽两位。固定选择的画师不加权。

![画风节点：画师来源、点击编辑的画师权重和画师选择](docs/images/style-artist.png)

**NSFW**　默认关闭。启用后先选参与者组合，再选动作、体位或其他细节；菜单只显示适用于当前组合的候选。

<details>
<summary><strong>手动指定、部分随机和完全随机有什么区别？</strong></summary>

| 模式 | 已固定 | 🎲 随机 | ⛔ 不使用 |
|---|---|---|---|
| 手动指定 | 保留 | 重抽 | 不输出 |
| 部分随机 | 保留 | 重抽 | 重抽 |
| 完全随机 | 重抽 | 重抽 | 重抽 |

界面根据模式显示当前有效状态，保存的具体选择仍会保留。随机只作用于适用字段，不会改变来源、穿搭方式、场景类型、参与者组合或总开关；搜索不会缩小随机抽取范围。

</details>

## 服装与角色扮演

先在 **穿搭方式** 选择套装、连衣裙、上下装或角色扮演，再搭配外套、内搭、衬裙、袜子、鞋子、领袖、下摆、面料和纹样。

**角色扮演** 包含女巫、巫师、神官、女祭司、牧师、修女、巫女、骑士、执事等通用职业与奇幻服装，以及舞台运动、传统礼服和节庆服饰。玩偶装统一为一个「玩偶服」选项。下拉保持平铺，可搜索「神职」「制服」「女巫」「玩偶服」或英文标签定位。

各选项使用标签或经过核对的标签组合。例如女巫装会组合女巫、帽子和长袍，神官法衣会组合神职与法衣标签。它们描述服装，实际效果仍取决于所用模型。服装颜色跟随对应衣物；选择赤脚时不会附加鞋子颜色。

## LoRA 分组

**Group LoRA Loader** 可按组启停、拖动排序，并分别设置每个 LoRA 的模型和 CLIP 权重。需要复用一组配置时，把 **Group LoRA Loader Stack** 的 `LORA_STACK` 输出连到 Loader 的 `lora_stack` 输入；Loader 先应用 Stack，再应用自己的条目。

将 `MODEL` 和 `CLIP` 接入 Loader，添加本机 LoRA 后连接到后续采样流程。第二权重留空时跟随第一权重；关闭的条目不加载。

使用 LC Save Image 保存图片时，[RainSounds 维护的 LC123 分支](https://github.com/RocketM/ComfyUI_LC123_nodes)支持识别本插件的 Loader / Stack，将有效 LoRA 及权重写入图片元数据。

---

[数据来源与收录范围](data/sources.json) · [第三方声明](NOTICE.md) · [MIT 许可证](LICENSE) · [项目开发 skill](.agents/skills/rainsounds-development/SKILL.md)
