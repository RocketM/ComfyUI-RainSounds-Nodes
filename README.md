# ComfyUI-RainSounds-Nodes

中文 Wildcard 提示词节点与 Group LoRA 分组管理器。角色、画师和分类词表随插件提供，安装后可离线使用。

## 安装

在 ComfyUI 的 `custom_nodes` 目录执行：

```bash
git clone https://github.com/RocketM/ComfyUI-RainSounds-Nodes.git
```

也可以下载仓库 ZIP，解压为 `custom_nodes/ComfyUI-RainSounds-Nodes`。需要支持 `comfy_api.latest`（V3 节点 API）的新版 ComfyUI；不需要安装其他节点包或额外 Python 依赖。重启 ComfyUI 后，在浏览器按 **Ctrl+F5**。

更新时在插件目录运行 `git pull`，然后重启并刷新。模型和 LoRA 权重需自行安装，本仓库不包含权重。

## 节点菜单

只有两个分类：

- **RainSounds / Wildcard**：角色、服装、饰品、动作、道具、场景、镜头、画风、两个预留文本接口、提示词合并。
- **RainSounds / LoRA**：Group LoRA Loader、Group LoRA Loader Stack。

旧版 Wildcard 内部节点 ID 和已保存连接保持兼容。旧节点标记为弃用，通常不会在新建菜单中重复出现。

## 示例工作流

| 文件 | 用途 |
|---|---|
| [01-wildcard-text.json](examples/01-wildcard-text.json) | 展示全部 Wildcard／文本节点，直接排队可查看文本结果，不生成图片 |
| [02-group-lora-loader.json](examples/02-group-lora-loader.json) | Group LoRA Loader → 文本编码／采样；附完整 SDXL 连接示例 |
| [03-group-lora-stack.json](examples/03-group-lora-stack.json) | Group LoRA Loader Stack → Loader 的 `lora_stack` 输入 → 采样 |

把 JSON 拖进 ComfyUI。两个 LoRA 示例需要先选择本机 SDXL checkpoint，并按需向分组添加兼容的 LoRA；默认未选任何 LoRA。换用 Anima、Krea 2、MOSS 等架构时，应使用对应模型、文本编码器和采样工作流。

## 角色触发词、完整外观与完整服装

角色来源：**Anima、Anima 2.9B、Krea 2、MOSS-Image、WAI-illustrious-SDXL、原创角色**。

模型角色按“系列 → 角色”选择。原始资料规范化为三部分：

- **角色／系列触发词**：角色身份与已有作品标签。
- **外观标签**：发型、发色、眼睛、体型、身体特征等。
- **服装标签**：服装、鞋袜、头饰、首饰和其他穿戴配件。

“完整外观”和“完整服装”默认关闭，仅在模型角色来源下显示，可独立开启：

| 完整外观 | 完整服装 | 组合输出 |
|---|---|---|
| 关闭 | 关闭 | 角色／系列触发词 |
| 开启 | 关闭 | 触发词 + 资料中的外观标签 |
| 关闭 | 开启 | 触发词 + 资料中的服装标签 |
| 开启 | 开启 | 触发词 + 外观 + 服装 |

**“完整”指该条资料已有的对应标签，不表示完整还原角色，也不会补造缺失服装。** 人数、`1girl`、`1boy`、`solo`、姿态、背景、质量等无关内容从角色资料中排除。来源只有触发词时，两个开关不会额外添加标签。角色服装变体本身如果属于角色标识，仍保留在触发词中。

“调整外观”用于手动添加外观字段，可与上述开关共同使用；原创角色仅使用这些手动字段。随机角色的身份、外观和服装始终取自同一条记录。切换来源保留各来源的角色选择，保存工作流后也会保留开关状态。

输出端口依次为 **组合、身份、外观、记录、服装**。服装端口追加在末尾，原来的四个端口编号保持不变。

## 画师与画风

画风节点新增“画师来源”和“画师”。画师名称保持原英文标签，可搜索、固定选择、不使用或随机抽取。各来源分别保存选中的画师。

- Anima／Anima 2.9B 输出对应的 `@artist` 标签，并处理空格、括号转义。
- Krea 2／MOSS-Image 输出 `in the style of Artist Name`，不附带样例人物、场景或动作描述。
- Danbooru 输出画师标签，不自动追加模型专用前缀。

画师来源只决定候选库与提示词格式，不加载或切换基础模型。

## 随机模式

新建 Wildcard 默认 **手动指定**，具体字段默认“不使用”。

| 模式 | 已指定具体值 | 设为随机 | 设为不使用 |
|---|---|---|---|
| 🔒 手动指定 | 固定输出 | 不输出 | 不输出 |
| 🎲 部分随机 | 固定输出 | 每次执行重抽 | 不输出 |
| 🔓 完全随机 | 每次执行重抽 | 每次执行重抽 | 不输出 |

部分随机时，未固定的行显示 🎲；完全随机时，各选项行显示 🎲。显示变化不改写菜单中保存的选项。“不使用”即使显示为 🎲，也不会自动启用。来源等配置行始终显示具体配置。

菜单搜索只用于查找，不缩小随机候选池。随机可能连续选中同一条；有效随机节点每次执行都会重抽，完全固定的节点可正常缓存。

## Group LoRA

支持分组、批量选择、拖拽排序、组开关、Model／CLIP 独立权重、本地预览与模型资料。Loader 的 MODEL、CLIP 均可选，可用于只修改模型或只修改文本编码器的连接。

Stack 输出标准 `LORA_STACK`，可以接本插件 Loader 的 `lora_stack` 输入或其他兼容节点。Loader 先应用输入 Stack，再应用自身各行。禁用行、双权重为零的行以及找不到的 LoRA 文件会跳过。

模型库使用 ComfyUI 配置的 LoRA 目录。正常浏览优先使用本地 sidecar 和预览；用户主动请求模型资料时才查询 Civitai。原 LC123 插件无需安装。

## 数据来源与范围

快照整理日期：**2026-12-09**。候选收录、目录作者的通过名单和模型逐项验证是不同概念。

| 角色来源 | 条目数 | 收录依据 |
|---|---:|---|
| Anima | 35,623 | AnimaDex 公开快照，排除已知关联 LoRA 记录；并非逐项通过名单 |
| Anima 2.9B | 39,165 | 对应社区候选词表；部分已有 AnimaDex 资料 |
| Krea 2 | 3,520 | 本地目录的通过名单及有效生成记录 |
| MOSS-Image | 34,388 | 本地 v0.1.2 目录应用已有修订后按角色／作品去重；上游未作通过／失败筛选 |
| WAI-illustrious-SDXL | 4,471 | 作者模型页提供的 **V11 已测试名单**去重；不是当前 v17 的逐项验证，原表仅有角色触发词 |

| 画师来源 | 条目数 | 收录依据 |
|---|---:|---|
| Anima | 15,879 | AnimaDex 公开画师目录 |
| Anima 2.9B | 52,375 | BetaDoggo 的 Anima 2.9B Preview V1 画师候选 |
| Krea 2 | 67 | 本地目录通过名单中的画师记录 |
| MOSS-Image | 146 | 本地目录中明确以画师命名的风格记录，未声称逐项通过 |
| Danbooru | 34,196 | BetaDoggo 发布的 Danbooru 2024-12-10 画师标签快照，不属于某一模型的通过名单 |

来源链接与处理范围见 [data/sources.json](data/sources.json)，第三方声明见 [NOTICE.md](NOTICE.md)。中文角色名沿用已有译名与来源；缺少可靠译名时直接显示原标签。

## 目录

```text
backend/wildcard/   Wildcard 节点、词表引擎、API 与旧版兼容
backend/lora/       LoRA 加载、Stack 和本地模型库
web/wildcard/       Wildcard 界面
web/lora/           LoRA 分组界面
data/              离线运行词表与来源说明
examples/          示例工作流
licenses/          第三方许可证
```

运行词表采用 JSON 或 gzip 压缩 JSON，由插件自动读取。仓库不包含设计截图、开发日志、测试服务、参考项目源码或模型文件。
