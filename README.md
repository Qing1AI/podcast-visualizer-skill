<div align="center">

# Podcast Visualizer · 播客图解

### Long conversations. Illustrated understanding.

Turn an audio podcast, video interview, or transcript into an illustrated reading page—with context, substance, and a way back to the conversation.

**English** · [简体中文](README.zh-CN.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-315C48.svg)](LICENSE)
[![Agent Skill](https://img.shields.io/badge/Agent-Skill-546C7A.svg)](SKILL.md)
[![Tested in Codex](https://img.shields.io/badge/Tested_in-Codex-263238.svg)](VALIDATION.md)

**[Explore the live example →](https://carpediem67.github.io/podcast-visualizer-skill/cases/bannatie-054/) · [Download Skill](https://github.com/carpediem67/podcast-visualizer-skill/releases/latest)**

</div>

[![Apple history: an illustrated listening journal](docs/cases/bannatie-054/cards/00-cover.png)](https://carpediem67.github.io/podcast-visualizer-skill/cases/bannatie-054/)

**139 minutes → 7 chapters · 8 illustrations · 12 listening entry points.** Original episode identity, substantive writing, and artwork that explains the story.

Built for native Codex / ChatGPT Work capabilities, without model API keys. Tested in Codex; Work end-to-end validation is pending.

## Read the podcast, keep the context

- **Original title and creator credit.** Preserve the episode's identity instead of inventing a promotional headline.
- **Timestamps up front.** Find the part you care about before reading. Verified public audio can play and seek inside the page; other sources retain their original links and timestamps.
- **Overview → chapters → synthesis.** Follow the argument, including reasons, examples, disagreements, and limits.
- **Illustrations woven into the text.** Narrative science-book art meets editorial layout. Text stays selectable and searchable; images can be enlarged and saved.
- **Traceable interpretation.** Important claims connect to timestamped source passages. Missing coverage and uncertain transcription remain visible.
- **A portable result.** The standard HTML export embeds its images, CSS, and JavaScript. Reading works without a hosted service; streaming the original episode still needs internet.

## Try it in Codex

Download `podcast-visualizer-0.3.1.zip` from [Releases](https://github.com/carpediem67/podcast-visualizer-skill/releases/latest), extract it, and place the `podcast-visualizer` folder under `~/.agents/skills/`. If a copy already exists, compare it before replacing your changes. Start a new task to refresh the Skill list.

Or install the repository directly:

```sh
mkdir -p ~/.agents/skills
git clone https://github.com/carpediem67/podcast-visualizer-skill.git ~/.agents/skills/podcast-visualizer
```

Then ask:

```text
Use $podcast-visualizer to turn this episode into an illustrated reading page:
[episode link, audio/video file, or transcript]

Write in English. Keep the original title and creator, put timestamps first,
and preserve the reasoning, examples, disagreements, and uncertainty.
```

The agent handles source retrieval, content editing, native image generation, HTML production, and checks. You do not need to configure a model endpoint. Chinese is the default output language; ask for another language when needed. The included HTML starter has Chinese interface labels, which the agent should adapt for other output languages.

### ChatGPT Work

Import the complete Skill ZIP through the Skill installation flow available in your workspace. If available, ask Work's `@skill-creator` to install it, then select the installed Skill. File delivery, image generation, and transcription depend on the host's available capabilities. **Work end-to-end installation and generation have not yet been independently tested**; reading an uploaded ZIP alone is not installation.

## A real example: 半拿铁 · Apple history

**Original episode:** No.54 苹果简史1：嬉皮士、迷幻剂和不洗澡的男人｜硅谷神话④  
**Show:** 半拿铁 | 商业沉浮录 · **Hosts:** 刘飞、潇磊  
**Published:** June 7, 2023 · **Length:** 139 min 14 sec

[Listen to the original on Xiaoyuzhou](https://www.xiaoyuzhoufm.com/episode/64804a7d6752b5f9de296733) · [Read the illustrated case](https://carpediem67.github.io/podcast-visualizer-skill/cases/bannatie-054/)

This case follows the conversation from *Whole Earth Catalog*, Altair and the Homebrew Computer Club, through Apple's early products, to the organizational tensions that followed growth. The result contains **a dedicated storybook cover, 7 illustrated chapters, 21 substantive paragraphs, and 12 listening entry points**, with an opening overview and a closing synthesis.

The published reading page is in Chinese. Its source navigation uses the downloaded episode's actual timeline: some publisher timestamps drift after an advertising segment. The public case contains editorial paraphrases and listening ranges, **not a redistributed transcript or audio file**. Illustrations are AI-generated editorial interpretations, not historical photographs or exact reconstructions. This is an independent example, not an endorsement or official adaptation by the podcast creators.

| Culture & tools | Community & collaboration | Products & everyday life |
| :---: | :---: | :---: |
| <img src="docs/cases/bannatie-054/cards/01-catalogue.png" alt="Culture & tools" width="280"> | <img src="docs/cases/bannatie-054/cards/03-community.png" alt="Community & collaboration" width="280"> | <img src="docs/cases/bannatie-054/cards/06-usefulness.png" alt="Products & everyday life" width="280"> |

## Sources and requirements

| Input | Approach |
| --- | --- |
| YouTube and other video podcasts | Prefer available captions; inspect meaningful visual material when it adds information. |
| Public Xiaoyuzhou episodes | Retrieve public metadata and audio, verify duration, transcribe the complete episode, then edit. |
| Audio/video files | Use available native media tools or the local transcription path. |
| SRT, VTT, or text | Normalize the supplied material; do not invent missing timestamps. |
| Partial material | Label the actual coverage instead of claiming a complete summary. |

The complete experience needs a host that can read sources, generate images natively, write files, and inspect the result. The optional local Chinese transcription path uses **Python 3.9+, ffmpeg/ffprobe, whisper.cpp, and a multilingual model**. The default model is approximately 574 MB and is cached after the first download. This is local inference, not a model service API. The agent checks existing dependencies and prepares what the host permits.

The design targets strong GPT-6 reasoning/frontend capabilities and GPT Image 2.5 illustration capabilities **when exposed by the host**. The Skill cannot force a backend model version that the host does not expose. It contains no API fallback. Private or paid content requires authorized access or user-supplied material; show notes alone are not a full transcript.

## What has been tested

Codex trials cover English video captions and Chinese Xiaoyuzhou audio, including the 139-minute case above. The latest local check passed **24 regression tests**, Skill structure validation, desktop/mobile-width inspection, timestamp seeking, pause, search, source navigation, image enlargement, and a downloaded-image hash check.

Transcripts have not been checked word-for-word by listening. Mobile-width checks are not physical-device tests. Work end-to-end use and actual offline/file-URL opening remain unverified. See [validation scope](VALIDATION.md).

## For contributors

The workflow lives in [SKILL.md](SKILL.md). Source handling, editorial guidance and content format are in `references/`; `scripts/` provides standard-library helpers; `assets/viewer.html` is the adaptable reading-page template. The public real-world case lives separately under `docs/cases/` and is not bundled into the installable Skill ZIP.

```sh
python3 -m unittest discover -s tests -v
```

Use a new output directory for each build. Keep source caches, credentials, downloaded audio, model weights, and private transcripts out of contributions. Improvements to source accuracy, multilingual typography, and host compatibility are welcome.

## License and attribution

The Skill's code and original project documentation are released under the [MIT License](LICENSE). Original project illustrations are offered under the same terms to the extent the project holds rights in them. Third-party episodes, audio, quoted titles, names, and trademarks remain with their respective rights holders and are **not relicensed by this repository**. See [third-party attribution](THIRD_PARTY_NOTICES.md).


An independent community Skill, not an official OpenAI product. Badges describe the license, project type, and tested environment; they are not certification.

Created by **Qing1**.
