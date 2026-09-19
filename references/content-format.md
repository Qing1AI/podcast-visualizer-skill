# 内容文件约定 v1

`content.json` 是原稿、观点和图解之间的对应关系。先读原稿，再生成观点与图片；不是让格式替你理解。

必需结构：

```json
{
  "version": 1,
  "source": {
    "title": "单集标题", "show": "节目名", "kind": "video",
    "url": "https://example.org/episode", "language": "zh",
    "duration": 600, "date": "2026-01-01", "coverage": "full",
    "coverage_note": "说明实际取得的范围和依据", "transcript_origin": "来源说明"
  },
  "editorial": {
    "title": "阅读页标题", "subtitle": "一句话说明", "audience": "适合谁",
    "not_covered": "原文没有回答什么", "reading_minutes": 3,
    "highlights": ["可快速判断价值的要点"], "accent": "#2448DB"
  },
  "segments": [{"id": "s001", "start": 0, "end": 30, "speaker": "嘉宾", "text": "原文"}],
  "claims": [{"id": "c01", "text": "有依据的转述", "kind": "观点", "refs": ["s001"]}],
  "cards": [{
    "id": "card01", "title": "图解主题", "kicker": "01 / 主题",
    "summary": "图解说明", "image": "images/01.png", "alt": "图片内容的文字描述",
    "claim_ids": ["c01"], "listen_start": 0, "listen_reason": "为什么值得回看这段",
    "body": [{"heading": "正文小标题", "text": "展开解释论点、原因、例子和限定。"}]
  }]
}
```

- `kind` 为 `audio`、`video`、`text` 或 `demo`。原创演示必须为 `demo`，不能伪造外部节目。
- `source.title` 必须保留原标题，构建器以它生成主标题；`editorial.title` 为兼容旧数据保留，不覆盖原题。`source.show` 保留节目名，`source.authors` 可填已确认的作者/主播字符串数组；不根据声音猜姓名。
- `editorial.closing` 为 `{title, text, claim_ids}`：总结须综合已有观点并引用其 ID，不引入正文与来源没有支持的新结论。新制作的完整页应填写；旧内容仍兼容。
- `source.audio_url` 可填写已确认、无鉴权参数的公开音频直链。构建器提供联网播放器和时间轴定位按钮，默认不预加载；须实测播放与跳转。不填时保留原站链接和时间码，不伪造页内播放。
- `url` 可为空；只接受 HTTP/HTTPS，禁止凭证和可执行 URL。私有媒体使用本地文件，不把访问令牌写进成品。
- `duration` 可为 null。`coverage` 为 `full`、`partial`、`unknown`；`coverage_note` 与 `transcript_origin` 必填。full 是编辑者基于取源证据的判断，校验器不证明真实音频完整。
- 无时间码的片段 `start`、`end` 同时为 null。时间已知时须合法且单调；不同说话人轻微重叠可以保留。
- 每条观点至少引用一个存在的片段；每张卡至少引用一个存在的观点。重要视觉关系在对应观点中写清楚。
- `body` 是可选择、复制和搜索的 HTML 正文，通常 2–4 段；段数按论证而定。真实访谈不能只有一句 summary。信息密度来自机制、例子与限定，不靠空泛标题或堆字。
- 可选顶层 `chapters`：`[{"start": 60, "title": "话题标题"}]`，保留原片顺序；只有来源可靠时填写时间。
- `listen_start` 指定回听切入点，省略则使用首个证据片段；`listen_reason` 会显示在阅读页。
- 原文记录不能含为了圆结论而补写的句子。引用 ID 有效不意味着语义正确，必须人工或 Agent 逐项核对。
- 图片路径相对于 `content.json` 所在目录，只允许该目录树内真实 PNG/JPEG/WebP；不使用 SVG 或外部 URL 充当生成图片。文件不可通过 `..` 或符号链接逃出目录。
- `accent` 是可选六位十六进制颜色。阅读时长是预估，不是经过测量的效率保证。
- `normalize` 返回 `{segments, warnings}`。保留其告警，读完原稿再由编辑者填写覆盖和观点。

命令：`check` 检查结构、引用、时间和图片文件；`build` 先检查再生成；`normalize` 支持 SRT/VTT/TXT（TXT 明确无时间），不会推测说话人。

插图式阅读补充（向后兼容 v1）：
- `body[].refs` 可引用原稿片段 ID，构建器校验存在性并在段落后生成时间入口；重要机制、限定和争议建议填写。
- `cards[].figure_after` 为从 1 开始的正文段落编号，控制插图出现位置，默认 1；必须位于已有段落之后。
- `cards[].caption` 为可选的可选择图注，说明图像对应的关系以及必要的隐喻边界。
- `cards` 保留为兼容字段名，表达文章章节；不要求一章一张完整海报。默认构建器将图片插入正文阅读流。

- `editorial.hero`：`{image, alt, caption, claim_ids}`，独立开篇头图。图片边界与随文图相同，claim_ids 绑定全片已有观点；模板使用 `@@HERO@@`。旧数据不填仍兼容，新制作默认填写。
