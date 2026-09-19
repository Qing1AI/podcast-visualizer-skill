#!/usr/bin/env python3
"""Portable, offline helpers for the podcast-visualizer Skill (Python 3.9+)."""
import argparse
import base64
import hashlib
import html
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")
TIMING = re.compile(r"(?P<a>(?:\d+:)?\d{2}:\d{2}[.,]\d{3})\s*-->\s*(?P<b>(?:\d+:)?\d{2}:\d{2}[.,]\d{3})")


def seconds(value):
    parts = value.replace(",", ".").split(":")
    if len(parts) not in (2, 3):
        raise ValueError("无效时间码")
    if any(float(p) >= 60 for p in parts[-2:]):
        raise ValueError("时间码的分或秒超出范围")
    return sum(float(p) * 60 ** i for i, p in enumerate(reversed(parts)))


def clock(value):
    if value is None:
        return "时间未知"
    n = int(value)
    return ("%02d:%02d:%02d" % (n // 3600, n // 60 % 60, n % 60)
            if n >= 3600 else "%02d:%02d" % (n // 60, n % 60))


def normalize(path):
    raw = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    timed = Path(path).suffix.lower() in (".vtt", ".srt")
    rows, warnings = [], []
    last_display = []
    last_display_end = -1
    rolling = timed and bool(re.search(r"<\d{2}:\d{2}:\d{2}\.\d{3}>", raw))
    removed = 0
    for block in re.split(r"\n\n+", raw.strip()):
        if not block.strip():
            continue
        if timed:
            if re.match(r"^(NOTE|STYLE|REGION)(?:\s|$)", block):
                continue
            if block.startswith("WEBVTT") and "-->" not in block:
                continue
            match = TIMING.search(block)
            if not match:
                raise ValueError("存在无法识别的字幕块；未静默忽略：" + block[:80])
            start, end = seconds(match["a"]), seconds(match["b"])
            if end <= start:
                raise ValueError("字幕结束时间必须晚于开始")
            # Settings stay on the timing line; content starts on the next line.
            lines = block[match.end():].split("\n", 1)
            body = lines[1] if len(lines) > 1 else ""
            voice = re.search(r"<v(?:\.[^\s>]+)?\s+([^>]+)>", body)
            speaker = voice.group(1).strip() if voice else ""
            if rolling:
                lines = [line for line in body.splitlines() if line.strip()]
                display = [html.unescape(re.sub(r"<[^>]*>", "", line)).strip() for line in lines]
                fresh = []
                for line, clean in zip(lines, display):
                    # A timestamped line contains newly spoken words. Untimed
                    # carry-over lines can be suppressed only in adjacent cues.
                    stamped = bool(re.search(r"<\d{2}:\d{2}:\d{2}\.\d{3}>", line))
                    if not stamped and clean in last_display and start <= last_display_end + .05:
                        removed += 1
                    else:
                        fresh.append(line)
                body = "\n".join(fresh)
                last_display, last_display_end = display, end
                if not body.strip():
                    continue
            body = html.unescape(re.sub(r"<[^>]*>", "", body)).strip()
            if not body:
                warnings.append("空字幕：" + clock(start))
                continue
            if rows and start < rows[-1]["start"]:
                raise ValueError("字幕时间倒序，请检查来源或分块偏移")
            if rolling and rows and rows[-1]["text"] == body and start <= rows[-1]["end"] + .05:
                removed += 1
                continue
            if rows and rows[-1]["text"] == body and rows[-1]["speaker"] == speaker and start <= rows[-1]["end"]:
                rows[-1]["end"] = max(end, rows[-1]["end"])
                continue
        else:
            start = end = None
            speaker = ""
            body = block.strip()
        rows.append(dict(id="s%04d" % (len(rows) + 1), start=start, end=end, speaker=speaker, text=body))
    if not rows:
        raise ValueError("未读取到任何有效文本")
    if not timed:
        warnings.append("纯文本没有时间码；不得伪造回听位置")
    if removed:
        warnings.append("识别到逐字滚动字幕，去除 %d 个重复显示行/块；保留新增文本时间" % removed)
    return {"segments": rows, "warnings": warnings}


def safe_url(value):
    if not value:
        return ""
    if not isinstance(value, str) or re.search(r"[\x00-\x20]", value):
        raise ValueError("来源 URL 格式错误")
    p = urlsplit(value)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise ValueError("来源仅允许不含凭证的 HTTP/HTTPS URL")
    sensitive = {"token", "access_token", "auth", "authorization", "signature", "key", "api_key", "x-amz-signature"}
    if any(k.lower() in sensitive for k, _ in parse_qsl(p.query)):
        raise ValueError("来源链接包含疑似访问凭证，请使用规范单集链接")
    return value


def source_link(url, start):
    url = safe_url(url)
    if not url or start is None:
        return url
    p = urlsplit(url)
    host = p.hostname.lower()
    supported = host in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "bilibili.com", "www.bilibili.com")
    if not supported:
        return url
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in ("t", "start")]
    query.append(("t", str(int(start))))
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(query), p.fragment))


def image_asset(base, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ValueError("图片必须使用内容目录内的相对路径")
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_file():
        raise ValueError("图片不存在或超出内容目录：" + relative)
    blob = path.read_bytes()
    if blob.startswith(b"\x89PNG\r\n\x1a\n"):
        kind = ("image/png", ".png")
    elif blob.startswith(b"\xff\xd8\xff"):
        kind = ("image/jpeg", ".jpg")
    elif len(blob) >= 12 and blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        kind = ("image/webp", ".webp")
    else:
        raise ValueError("仅接受实际 PNG/JPEG/WebP 图片：" + relative)
    return path, blob, kind


def text_field(obj, key, required=True):
    value = obj.get(key, "")
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError("缺少或无效文本字段：" + key)
    return value


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def index_items(data, name):
    rows = data.get(name)
    if not isinstance(rows, list) or not rows:
        raise ValueError(name + " 必须是非空数组")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not ID.fullmatch(row["id"]):
            raise ValueError(name + " 中存在无效 ID")
        if row["id"] in result:
            raise ValueError(name + " 中存在重复 ID：" + row["id"])
        result[row["id"]] = row
    return result


def reference_list(row, key, available):
    refs = row.get(key)
    if not isinstance(refs, list) or not refs or any(not isinstance(x, str) or x not in available for x in refs):
        raise ValueError(row.get("id", "正文段落") + " 的 " + key + " 缺失或指向不存在的内容")


def validate(data, base):
    if not isinstance(data, dict):
        raise ValueError("内容必须是 JSON 对象")
    if data.get("version") != 1:
        raise ValueError("仅支持内容格式 version: 1")
    src, edit = data.get("source"), data.get("editorial")
    if not isinstance(src, dict) or not isinstance(edit, dict):
        raise ValueError("缺少 source/editorial")
    for key in ("title", "coverage_note", "transcript_origin"):
        text_field(src, key)
    if src.get("kind") not in ("audio", "video", "text", "demo"):
        raise ValueError("来源类型无效")
    if src.get("coverage") not in ("full", "partial", "unknown"):
        raise ValueError("覆盖范围必须为 full/partial/unknown")
    safe_url(src.get("url"))
    safe_url(src.get("audio_url"))
    if "authors" in src and (not isinstance(src["authors"], list) or any(not isinstance(v, str) or not v.strip() for v in src["authors"])):
        raise ValueError("authors 必须是已确认作者/主播名称的数组")
    if src["kind"] == "demo" and src.get("url"):
        raise ValueError("原创演示不能伪装成外部节目")
    duration = src.get("duration")
    if duration is not None and (not number(duration) or duration <= 0):
        raise ValueError("时长必须为正数或 null")
    for key in ("title", "subtitle", "audience", "not_covered"):
        text_field(edit, key)
    mins = edit.get("reading_minutes")
    if not number(mins) or not 0 < mins < 1000:
        raise ValueError("预估阅读分钟数无效")
    highlights = edit.get("highlights")
    if not isinstance(highlights, list) or not highlights or any(not isinstance(x, str) or not x.strip() for x in highlights):
        raise ValueError("缺少速览要点")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", edit.get("accent", "#2448DB")):
        raise ValueError("accent 必须是六位十六进制颜色")
    segments = index_items(data, "segments")
    claims = index_items(data, "claims")
    cards = index_items(data, "cards")
    closing = edit.get("closing")
    if closing is not None:
        if not isinstance(closing, dict):
            raise ValueError("closing 必须为总结对象")
        text_field(closing, "text")
        reference_list(closing, "claim_ids", claims)
    hero = edit.get("hero")
    if hero is not None:
        if not isinstance(hero, dict):
            raise ValueError("hero 必须为头图对象")
        text_field(hero, "alt")
        reference_list(hero, "claim_ids", claims)
        image_asset(base, hero.get("image"))
    previous = -1
    for row in segments.values():
        text_field(row, "text")
        start, end = row.get("start"), row.get("end")
        if start is None and end is None:
            continue
        if not number(start) or not number(end) or start < 0 or end <= start or start < previous:
            raise ValueError("片段时间无效或倒序：" + row["id"])
        if duration is not None and end > duration + 1:
            raise ValueError("片段超出节目时长：" + row["id"])
        previous = start
    for row in claims.values():
        text_field(row, "text")
        text_field(row, "kind")
        reference_list(row, "refs", segments)
    for row in cards.values():
        for key in ("title", "summary", "alt"):
            text_field(row, key)
        reference_list(row, "claim_ids", claims)
        body = row.get("body", [])
        if not isinstance(body, list):
            raise ValueError("body 必须为段落数组")
        for paragraph in body:
            if not isinstance(paragraph, dict):
                raise ValueError("正文段落必须为对象")
            text_field(paragraph, "heading")
            text_field(paragraph, "text")
            if "refs" in paragraph:
                reference_list(paragraph, "refs", segments)
        if "figure_after" in row and (type(row["figure_after"]) is not int or not 1 <= row["figure_after"] <= len(body)):
            raise ValueError("figure_after 必须定位到已有正文段落之后")
        if row.get("listen_start") is not None and (not number(row["listen_start"]) or row["listen_start"] < 0 or (duration and row["listen_start"] > duration)):
            raise ValueError("回听时间无效")
        image_asset(base, row.get("image"))
    for chapter in data.get("chapters", []):
        text_field(chapter, "title")
        if not number(chapter.get("start")) or chapter["start"] < 0 or (duration and chapter["start"] >= duration):
            raise ValueError("章节时间无效")
    warnings = []
    if src["coverage"] != "full":
        warnings.append("范围尚不完整，网页将显示：" + src["coverage_note"])
    if any(x.get("start") is None for x in segments.values()):
        warnings.append("部分或全部片段没有时间码")
    if not src.get("url"):
        warnings.append("无外部来源链接，仅提供原稿定位")
    return {"status": "PASS", "segments": len(segments), "claims": len(claims), "cards": len(cards), "warnings": warnings}


def esc(value):
    return html.escape(str(value), quote=True)


def segment_markup(row, src):
    label = clock(row.get("start"))
    if row.get("end") is not None:
        label += "–" + clock(row["end"])
    link = source_link(src.get("url"), row.get("start"))
    outgoing = ('<a href="' + esc(link) + '" rel="noopener noreferrer">打开原片 ↗</a>') if link else ""
    return ('<article class="segment" id="seg-' + esc(row["id"]) + '" data-search="' + esc(row["text"]) + '">'
            '<div class="segment-meta"><span>' + esc(label) + '</span><span>' + esc(row.get("speaker") or "说话人未标注") + '</span>' + outgoing + '</div>'
            '<p>' + esc(row["text"]).replace("\n", "<br>") + '</p></article>')


def build(data_path, out, template=None):
    data_path = Path(data_path).resolve()
    base = data_path.parent
    data = json.loads(data_path.read_text(encoding="utf-8"))
    report = validate(data, base)
    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError("输出目录非空；请使用新目录，避免覆盖已有成品")
    page = Path(template or ROOT / "assets/viewer.html").read_text(encoding="utf-8")
    known = {"TITLE", "SUBTITLE", "ACCENT", "SHOW", "KIND", "MINUTES", "NOTICE",
             "SOURCE_LINK", "SOURCE_TITLE", "COVERAGE", "ORIGIN", "AUDIENCE", "NOT_COVERED",
             "HIGHLIGHTS", "CARDS", "TOC", "SEGMENTS", "IMAGE_DATA", "CHAPTERS", "AUTHORS", "AUDIO", "CLOSING", "HERO"}
    used = set(re.findall(r"@@([A-Z_]+)@@", page))
    if not used.issubset(known) or not {"CARDS", "IMAGE_DATA", "SEGMENTS"}.issubset(used):
        raise ValueError("模板占位符缺失或无法识别")
    src, edit = data["source"], data["editorial"]
    segs = {r["id"]: r for r in data["segments"]}
    claims = {r["id"]: r for r in data["claims"]}
    card_html, image_data, manifest = [], [], []
    out.mkdir(parents=True, exist_ok=True)
    (out / "cards").mkdir(exist_ok=True)
    for i, card in enumerate(data["cards"]):
        path, blob, kind = image_asset(base, card["image"])
        filename = "%02d-%s%s" % (i + 1, card["id"], kind[1])
        (out / "cards" / filename).write_bytes(blob)
        uri = "data:" + kind[0] + ";base64," + base64.b64encode(blob).decode("ascii")
        image_data.append({"src": uri, "alt": card["alt"], "title": card["title"], "filename": filename})
        manifest.append({"file": "cards/" + filename, "sha256": hashlib.sha256(blob).hexdigest()})
        proof = []
        for cid in card["claim_ids"]:
            claim = claims[cid]
            refs = "".join('<a class="ref-link" href="#seg-' + esc(r) + '">原稿 ' + esc(clock(segs[r].get("start"))) + ' ↗</a>' for r in claim["refs"])
            quote = "".join('<blockquote>' + esc(segs[r]["text"]) + '</blockquote>' for r in claim["refs"])
            proof.append('<div class="claim"><span class="claim-kind">' + esc(claim["kind"]) + '</span><p>' + esc(claim["text"]) + '</p>' + refs + quote + '</div>')
        tags = card.get("kicker") or "%02d / 主题图解" % (i + 1)
        paragraphs = card.get("body", [])
        art = ('<figure class="inline-figure"><button class="art-button" data-open="' + str(i) + '" aria-label="放大：' + esc(card["title"]) + '"><img data-image="' + str(i) + '" alt="' + esc(card["alt"]) + '"><span class="art-hint">放大插图 ↗</span></button><figcaption>' + esc(card.get("caption") or card["alt"]) + '</figcaption></figure>')
        body_parts = []
        for pi, paragraph in enumerate(paragraphs, 1):
            refs = " ".join('<a class="ref-link" href="#seg-' + esc(r) + '">依据 ' + esc(clock(segs[r].get("start"))) + ' ↗</a>' for r in paragraph.get("refs", []))
            body_parts.append('<section class="editorial-paragraph"><h4>' + esc(paragraph["heading"]) + '</h4><p>' + esc(paragraph["text"]) + '</p>' + refs + '</section>')
            if pi == card.get("figure_after", 1):
                body_parts.append(art)
        body_html = "".join(body_parts) if paragraphs else art
        content = (card["title"] + " " + card["summary"] + " " + " ".join(p["heading"] + " " + p["text"] for p in paragraphs) + " " + " ".join(claims[c]["text"] for c in card["claim_ids"]))
        first_segment = segs[claims[card["claim_ids"][0]]["refs"][0]]
        listen_at = card.get("listen_start", first_segment.get("start"))
        listen_url = source_link(src.get("url"), listen_at)
        timed = listen_url != safe_url(src.get("url"))
        listen_label = ('回听 ' if timed else '打开节目 · 手动定位 ') + clock(listen_at)
        listen_html = ('<aside class="listen"><a href="' + esc(listen_url) + '" rel="noopener noreferrer">' + esc(listen_label) + ' ↗</a><span>' + esc(card.get("listen_reason") or "在原节目中理解这段讨论") + '</span></aside>') if listen_url else ""
        card_html.append(
            '<article class="story-card" id="' + esc(card["id"]) + '" data-search="' + esc(content) + '">'
            '<div class="story-body"><span class="eyebrow">' + esc(tags) + '</span><h3>' + esc(card["title"]) + '</h3><p class="story-deck">' + esc(card["summary"]) + '</p>' + body_html + listen_html +
            '<div class="card-actions"><button data-save="' + str(i) + '">保存图片 ↓</button><a href="#seg-' + esc(segs[claims[card["claim_ids"][0]]["refs"][0]]["id"]) + '">查看原稿 ↗</a></div>'
            '<details><summary>观点与原文依据 <span>＋</span></summary>' + "".join(proof) + '</details></div></article>')
    hero_html = ""
    hero = edit.get("hero")
    if hero:
        _, blob, image_kind = image_asset(base, hero["image"])
        filename = "00-cover" + image_kind[1]
        (out / "cards" / filename).write_bytes(blob)
        manifest.append({"file": "cards/" + filename, "sha256": hashlib.sha256(blob).hexdigest()})
        index = len(image_data)
        image_data.append({"src": "data:" + image_kind[0] + ";base64," + base64.b64encode(blob).decode("ascii"), "alt": hero["alt"], "title": src["title"] + " · 头图", "filename": filename})
        hero_html = ('<figure class="hero-cover"><button class="art-button" data-open="' + str(index) + '" aria-label="放大本期头图"><img data-image="' + str(index) + '" alt="' + esc(hero["alt"]) + '"><span class="art-hint">放大头图 ↗</span></button><figcaption>' + esc(hero.get("caption") or hero["alt"]) + '</figcaption></figure>')
    kind_label = {"audio": "音频播客", "video": "视频播客", "text": "逐字稿", "demo": "原创演示"}[src["kind"]]
    notice = ("原创对谈演示 · 非真实播客摘录 · 时间码为脚本定位" if src["kind"] == "demo"
              else ("全片文本导览" if src["coverage"] == "full" else "部分内容 / 覆盖待确认"))
    link = safe_url(src.get("url"))
    audio_url = safe_url(src.get("audio_url"))
    chapter_html = []
    for chapter in data.get("chapters", []):
        at, label = chapter["start"], chapter["title"]
        if audio_url:
            chapter_html.append('<button class="chapter-seek" data-seek="' + esc(at) + '"><time>' + esc(clock(at)) + '</time><span>' + esc(label) + '</span><span aria-hidden="true">▶</span></button>')
        else:
            chapter_html.append('<a href="' + esc(source_link(src.get("url"), at) or "#transcript") + '" rel="noopener noreferrer"><time>' + esc(clock(at)) + '</time><span>' + esc(label) + '</span><span>↗</span></a>')
    audio_html = ('<div class="episode-player"><audio id="episode-audio" controls preload="none" src="' + esc(audio_url) + '" aria-label="原始播客音频"></audio><div class="audio-tools"><button type="button" id="audio-pause" class="audio-pause">暂停收听</button> <span id="audio-position">尚未播放</span></div><p id="audio-status" role="status">点击下方时间，在本页收听对应位置。音频需联网；图文可离线阅读。</p><a href="' + esc(link) + '" rel="noopener noreferrer">也可打开原始节目 ↗</a></div>') if audio_url else ''
    closing = edit.get("closing")
    closing_html = ('<section class="closing" id="closing"><span class="eyebrow">回看全篇</span><h2 class="section-title">' + esc(closing.get("title") or "把这些线索放在一起") + '</h2><p>' + esc(closing["text"]) + '</p></section>') if closing else ''
    source_anchor = ('<a class="source-pill" href="' + esc(link) + '" rel="noopener noreferrer">原始节目 ↗</a>') if link else '<a class="source-pill" href="#transcript">阅读原始脚本 ↗</a>'
    replacements = {
        "TITLE": esc(src["title"]), "SUBTITLE": esc(edit["subtitle"]),
        "AUTHORS": esc("、".join(src.get("authors") or [src.get("show") or "作者未确认"])),
        "AUDIO": audio_html, "CLOSING": closing_html, "HERO": hero_html,
        "ACCENT": edit.get("accent", "#2448DB"), "SHOW": esc(src.get("show") or src["title"]),
        "KIND": esc(kind_label), "MINUTES": esc(edit["reading_minutes"]), "NOTICE": esc(notice),
        "SOURCE_LINK": source_anchor, "SOURCE_TITLE": esc(src["title"]),
        "COVERAGE": esc(src["coverage_note"]), "ORIGIN": esc(src["transcript_origin"]),
        "AUDIENCE": esc(edit["audience"]), "NOT_COVERED": esc(edit["not_covered"]),
        "HIGHLIGHTS": "".join("<li>" + esc(v) + "</li>" for v in edit["highlights"]),
        "CARDS": "".join(card_html),
        "TOC": "".join('<a href="#' + esc(c["id"]) + '"><span>0' + str(i + 1) + '</span>' + esc(c["title"]) + ' ↗</a>' for i, c in enumerate(data["cards"])),
        "SEGMENTS": "".join(segment_markup(r, src) for r in data["segments"]),
        "CHAPTERS": "".join(chapter_html),
        "IMAGE_DATA": json.dumps(image_data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
    }
    page = re.sub(r"@@([A-Z_]+)@@", lambda m: replacements[m[1]], page)
    (out / "index.html").write_text(page, encoding="utf-8")
    manifest.append({"file": "index.html", "sha256": hashlib.sha256(page.encode()).hexdigest()})
    (out / "manifest.json").write_text(json.dumps({"files": manifest, "validation": report}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "PASS", "html": str(out / "index.html"), "cards": len(image_data), "warnings": report["warnings"]}


def main():
    parser = argparse.ArgumentParser(description="播客图解：离线文本、证据和网页工具")
    commands = parser.add_subparsers(dest="command", required=True)
    n = commands.add_parser("normalize", help="规范化 SRT/VTT/TXT，不推测时间")
    n.add_argument("input")
    n.add_argument("--out", required=True)
    c = commands.add_parser("check", help="检查内容引用、时间和图片")
    c.add_argument("input")
    b = commands.add_parser("build", help="生成自包含网页和独立图片")
    b.add_argument("input")
    b.add_argument("--out", required=True)
    b.add_argument("--template")
    args = parser.parse_args()
    try:
        if args.command == "normalize":
            result = normalize(args.input)
            target = Path(args.out)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("x", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(json.dumps({"segments": len(result["segments"]), "warnings": result["warnings"]}, ensure_ascii=False))
        elif args.command == "check":
            path = Path(args.input).resolve()
            print(json.dumps(validate(json.loads(path.read_text(encoding="utf-8")), path.parent), ensure_ascii=False))
        else:
            print(json.dumps(build(args.input, args.out, args.template), ensure_ascii=False))
    except (ValueError, OSError, TypeError, KeyError) as e:
        print("BLOCK: " + str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
