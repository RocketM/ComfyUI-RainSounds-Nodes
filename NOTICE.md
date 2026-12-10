# 第三方来源

本项目原创代码采用 MIT 许可证。第三方代码、标签、名称和人物资料按各自来源的授权提供；本项目的 MIT 许可证不改变这些来源的权利。

- **Group LoRA**：移植并修改自 lonecatone23 的 ComfyUI_LC123_nodes，2026-12-09 本地快照。MIT 许可证见 `licenses/LC123-MIT.txt`。使用独立 RainSounds 节点类型、路由、样式及缓存命名空间。
- **AnimaDex**：角色与画师元数据参考 [zetaneko/AnimaDex](https://github.com/zetaneko/AnimaDex) 和 [公开目录](https://animadex.net)。MIT 文本见 `licenses/AnimaDex-MIT.txt`。角色快照由 [wrt122311/ComfyUI-Animadex-Node](https://github.com/wrt122311/ComfyUI-Animadex-Node) 提供；不捆绑其插件源码或图片。
- **Krea 2／MOSS-Image 目录**：来自 [ukr8b3g-cmyk/Krea2-Character-Catalog](https://github.com/ukr8b3g-cmyk/Krea2-Character-Catalog) 与 [MOSS-Image-Character-Catalog](https://github.com/ukr8b3g-cmyk/MOSS-Image-Character-Catalog)。许可证见 `licenses/Character-Catalog-MIT.txt`；仅包含必要的文本元数据，不包含样例图片。
- **WAI 角色**：使用 [作者模型页](https://civitai.com/models/827184) 所链接的 [V11 已测试名单](https://huggingface.co/datasets/sieecc/WAI-NSFW-illustrious-SDXL)。补充译名来自官方模型页所链接的 [mirabarukaso/character_select_stand_alone_app](https://github.com/mirabarukaso/character_select_stand_alone_app)，MIT 文本见 `licenses/Character-Select-MIT.txt`。
- **模型候选／Danbooru 标签**：[BetaDoggo/danbooru-tag-list](https://github.com/BetaDoggo/danbooru-tag-list)，具体发布文件与日期见 `data/sources.json`。
- **Danbooru 角色表**：使用 [DraconicDragon/dbr-e621-lists-archive](https://github.com/DraconicDragon/dbr-e621-lists-archive) 的角色标签快照，见[上游许可文本](licenses/Danbooru-DraconicDragon-Unlicense.txt)。
- **中文名**：[amenorira/danbooru-tags-data-zh](https://github.com/amenorira/danbooru-tags-data-zh) 与 [ffdkj 中文标签表](https://github.com/ffdkj/ffdkj-Danbooru_Tag-Chinese-English-Translation-Table)，许可证分别见 `licenses/amenorira-MIT.txt`、`licenses/ffdkj-MIT.txt`。部分名称还有逐条登记的网页来源，保存在名称数据的 `source` 字段中。
- **标签别名核对**：[NovelAI-CN Danbooru 别名快照](https://github.com/TomorrowX6/NovelAI-CN/blob/main/data/raw/danbooru-aliases.tsv)，用于建立精确标签对应关系。

字段分类曾参考本地 ComfyUI-SlaaneshController、ComfyUI-slaanesh_pandemonium、Reference-Codex 及 Danbooru 标签表。发布包不包含这些参考项目的源码，也不依赖这些项目运行。
