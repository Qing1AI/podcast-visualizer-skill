<div align="center">

# Podcast Visualizer · 播客图解

### 把长对话，读成一幅好故事。

把音频播客、视频访谈或逐字稿，变成有信息密度、能回听、值得收藏的插图式阅读页。

[English](README.md) · **简体中文**

[![License: MIT](https://img.shields.io/badge/License-MIT-315C48.svg)](LICENSE)
[![Agent Skill](https://img.shields.io/badge/Agent-Skill-546C7A.svg)](SKILL.md)
[![Tested in Codex](https://img.shields.io/badge/Tested_in-Codex-263238.svg)](VALIDATION.md)

**[阅读完整案例 →](https://carpediem67.github.io/podcast-visualizer-skill/cases/bannatie-054/) · [下载 Skill](https://github.com/carpediem67/podcast-visualizer-skill/releases/latest)**

</div>

[![半拿铁苹果简史：科技绘本头图](docs/cases/bannatie-054/cards/00-cover.png)](https://carpediem67.github.io/podcast-visualizer-skill/cases/bannatie-054/)

**139 分钟对话 → 7 章图文 · 8 幅插画 · 12 个回听入口。** 保留原标题与主播署名，让插画和正文一起讲清内容。

使用 Codex / ChatGPT Work 的宿主原生能力，无需模型 API Key。已在 Codex 实测；Work 全流程尚待验证。

## 不只提炼金句，把内容讲明白

- **保留原标题与作者。** 节目名、主播和来源清楚可见，不自拟营销标题取代原题。
- **时间戳前置。** 先找到感兴趣的部分，再决定读或听。有经验证的公开音频时，可在页面直接定位播放；其他来源保留原链接和时间码。
- **总—分—总。** 开头交代主线，分章讲理由、例子、条件与分歧，结尾重新串起全篇。
- **图文融合。** 叙事科学绘本插画搭配编辑杂志式排版。正文可搜索、选择、复制，插图可放大与保存。
- **观点能回查。** 关键论述关联原稿与时间；覆盖不全、识别存疑时明确说明。
- **成品可带走。** 标准 HTML 导出内嵌图片、样式和交互，无需部署服务即可阅读；播放原音频仍需联网。

## 在 Codex 中使用

从 [Releases](https://github.com/carpediem67/podcast-visualizer-skill/releases/latest) 下载 `podcast-visualizer-0.3.1.zip`，解压后将 `podcast-visualizer` 文件夹放到 `~/.agents/skills/`。已有同名目录时先比较，保留自己的修改。新开任务刷新 Skill 列表。

也可以直接安装仓库：

```sh
mkdir -p ~/.agents/skills
git clone https://github.com/carpediem67/podcast-visualizer-skill.git ~/.agents/skills/podcast-visualizer
```

然后说：

```text
使用 $podcast-visualizer，把这集播客制作成中文图文阅读页：
（粘贴单集链接，或附音频、视频、字幕、逐字稿）

保留原标题和作者，前置时间戳，采用总分总结构。
要有信息密度，插画融入正文，讲清理由、例子、分歧和限定。
```

取源、编辑、原生配图、HTML 和检查由 Agent 完成，不需要配置模型接口。默认中文；可以指定其他输出语言。随包 HTML 的初始界面标签为中文，其他语言由 Agent 一并调整。

### 在 ChatGPT Work 中使用

通过工作区实际提供的 Skill 安装入口导入完整 ZIP；若支持，也可请 Work 的 `@skill-creator` 安装，再选择已安装的 Skill。文件交付、原生生图与转写能力取决于宿主。**Work 的完整安装与端到端生成尚未独立实测**，不能把读取 ZIP 附件当作安装成功。

## 真实案例：半拿铁 · 苹果简史

**原标题：** No.54 苹果简史1：嬉皮士、迷幻剂和不洗澡的男人｜硅谷神话④  
**节目：** 半拿铁 | 商业沉浮录 · **主播：** 刘飞、潇磊  
**发布：** 2023 年 6 月 7 日 · **时长：** 139 分 14 秒

[前往小宇宙收听原节目](https://www.xiaoyuzhoufm.com/episode/64804a7d6752b5f9de296733) · [打开图文案例](https://carpediem67.github.io/podcast-visualizer-skill/cases/bannatie-054/)

从《全球概览》、Altair 与家酿计算机俱乐部，到苹果早期产品与成长后的组织冲突，本案例以 **独立科技绘本头图、7 章插图、21 段正文、12 个收听入口** 串起主要论述，前有总览，后有总结。

案例正文为中文。原节目广告段后部分官方时间有偏移，页面明确使用按本次音频核对的编辑时间轴。公开版提供编辑转述与回听范围，**不再分发完整逐字稿或原音频文件**。插画由 AI 生成，是编辑性示意，不是历史照片或精确复原。本案例为独立制作，与半拿铁不存在官方合作或背书关系。

| 文化与工具 | 社群与协作 | 产品与日常 |
| :---: | :---: | :---: |
| <img src="docs/cases/bannatie-054/cards/01-catalogue.png" alt="文化与工具" width="280"> | <img src="docs/cases/bannatie-054/cards/03-community.png" alt="社群与协作" width="280"> | <img src="docs/cases/bannatie-054/cards/06-usefulness.png" alt="产品与日常" width="280"> |

## 输入与运行条件

| 输入 | 处理方式 |
| --- | --- |
| YouTube 等视频播客 | 优先已有字幕；画面含额外信息时，还需查看相关演示或关键画面。 |
| 小宇宙公开单集 | 获取公开元数据与音频，校验时长，完整转写后再编辑。 |
| 音视频文件 | 使用宿主已有媒体能力，或本地转写路线。 |
| SRT、VTT、文本 | 规范化材料，不补造不存在的时间码。 |
| 部分材料 | 标注实际范围，不宣称已覆盖全片。 |

完整体验需要宿主能够读来源、原生生成图片、写文件并检查结果。本地中文转写路线使用 **Python 3.9+、ffmpeg/ffprobe、whisper.cpp 与多语言模型**；默认权重约 574 MB，首次下载后缓存复用。这是本地推理，不是模型服务接口。Agent 检查现有依赖，并在宿主允许的范围内准备运行环境。

设计目标是发挥宿主提供的 GPT-6 内容理解与前端能力，以及 GPT Image 2.5 插画能力；**宿主未开放模型选择时，Skill 无法强行指定底层版本**。本项目不提供模型 API 兜底方案。付费或私人内容需要合法访问权限或用户提供材料；节目简介不能替代全文。

## 已验证到哪里

已在 Codex 试跑英文视频字幕与小宇宙中文音频，包括上述 139 分钟案例。最近一次本地检查通过 **24 项回归测试**、Skill 结构校验、桌面与手机宽度检查，以及时间定位、暂停、搜索、原文跳转、图片放大和下载哈希核对。

自动转写尚非逐句听校；手机宽度检查不等于实体手机测试。Work 全流程、真实断网与 file:// 打开仍未验证。详见 [验证范围](VALIDATION.md)。

## 参与改进

[SKILL.md](SKILL.md) 是工作入口；`references/` 保存取源、编辑与格式说明；`scripts/` 是标准库辅助脚本；`assets/viewer.html` 是可调整的阅读模板。真实案例单独放在 `docs/cases/`，不占用安装 ZIP 的体积。

```sh
python3 -m unittest discover -s tests -v
```

每次构建使用新的输出目录。不要提交音频缓存、模型权重、凭证或私人转写。欢迎改进来源准确性、多语言排版和宿主兼容性。

## 许可与署名

Skill 代码与原创项目文档采用 [MIT License](LICENSE)。项目原创插画在项目所拥有的权利范围内同样按 MIT 提供。第三方节目、音频、引用的标题、姓名和商标仍属于相应权利人，**不因进入案例而改为 MIT 许可**。详见 [第三方署名说明](THIRD_PARTY_NOTICES.md)。


独立社区 Skill，非 OpenAI 官方产品。上方标签表示许可、项目类型与实际测试环境，不代表官方认证。

创作者：**Qing1**。
