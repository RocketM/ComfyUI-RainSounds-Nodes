# RainSounds Nodes

ComfyUI 的中文提示词与 LoRA 管理插件。通过可搜索的菜单组合提示词，按组管理和加载 LoRA。

## 安装

在 ComfyUI 的 `custom_nodes` 目录运行：

```bash
git clone https://github.com/RocketM/ComfyUI-RainSounds-Nodes.git
```

重启 ComfyUI 并刷新页面，即可在节点菜单的 **RainSounds** 分类中找到插件。需要支持 V3 节点 API 的 ComfyUI，无需额外安装 Python 依赖。提示词词库随插件提供，可离线使用。

## 示例工作流

下载 JSON 后拖入 ComfyUI：

- [提示词组合](examples/01-wildcard-text.json)：组合并预览提示词，无需加载模型。
- [LoRA 分组加载](examples/02-group-lora-loader.json)：加载模型与一组 LoRA。
- [LoRA Stack](examples/03-group-lora-stack.json)：将多组 LoRA 配置串接到 Loader。

LoRA 示例需要选择本机的模型文件。

## 节点概览

| 节点 | 用途 |
|---|---|
| 提示词节点 | 按角色、服装、饰品、动作、道具、场景、镜头、画风和 NSFW 分类选择内容，支持手动选择与随机组合。 |
| 提示词合并 | 合并多个节点的输出、去除重复标签，并追加自定义文本。 |
| Group LoRA Loader | 按组启停、拖动排序，独立调整 MODEL / CLIP 权重，浏览预览图和模型信息。 |
| Group LoRA Loader Stack | 输出可串接的 LoRA 配置，连接 Loader 的 `lora_stack` 输入使用。 |

提示词节点位于 **RainSounds / Wildcard**，输出可连接文本编码节点；LoRA 节点位于 **RainSounds / LoRA**。

---

[数据来源](data/sources.json) · [第三方声明](NOTICE.md) · [MIT 许可证](LICENSE)
