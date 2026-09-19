#!/usr/bin/env python3
"""小宇宙公开单集取源 + 可选本地 Whisper 转写。无模型服务、密钥或 cookies。"""
import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from podcast import normalize, seconds

MODEL_NAME = 'ggml-large-v3-turbo-q5_0.bin'
MODEL_URL = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/' + MODEL_NAME
MODEL_SHA256 = '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2'
MODEL_BYTES = 574041195


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def save_json(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def episode_url(value):
    p = urlsplit(value)
    if p.scheme != 'https' or p.hostname not in ('www.xiaoyuzhoufm.com', 'xiaoyuzhoufm.com') or p.username or p.password or p.port:
        raise ValueError('请提供 https://www.xiaoyuzhoufm.com/episode/<单集ID> 规范链接')
    m = re.fullmatch(r'/episode/([a-fA-F0-9]{24})/?', p.path)
    if not m:
        raise ValueError('需要单集链接，不能把播客主页当作一集')
    return 'https://www.xiaoyuzhoufm.com/episode/' + m[1].lower()


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = False
        self.payload = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script' and dict(attrs).get('id') == '__NEXT_DATA__':
            self.capture = True

    def handle_endtag(self, tag):
        if tag == 'script':
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.payload.append(data)


def parse_episode(page, canonical):
    parser = PageParser()
    parser.feed(page)
    try:
        e = json.loads(''.join(parser.payload))['props']['pageProps']['episode']
    except (ValueError, KeyError, TypeError):
        raise ValueError('公开页面结构变化或没有单集数据；切换宿主浏览器读取，不猜私有接口')
    if e.get('eid') != canonical.rsplit('/', 1)[-1]:
        raise ValueError('返回的单集 ID 与请求不一致')
    if e.get('isPrivateMedia') or e.get('payType') not in (None, 'FREE'):
        raise ValueError('当前不是已确认的公开免费音频；请使用用户有权提供的媒体文件')
    media = (e.get('media') or {}).get('source') or {}
    if media.get('mode') not in (None, 'PUBLIC'):
        raise ValueError('音频不是公开来源')
    audio_url = (e.get('enclosure') or {}).get('url') or media.get('url')
    p = urlsplit(audio_url or '')
    if p.scheme != 'https' or p.username or p.password or not p.hostname or not (p.hostname == 'xyzcdn.net' or p.hostname.endswith('.xyzcdn.net')):
        raise ValueError('没有可确认的小宇宙公开音频地址；使用宿主提供的合法媒体读取能力')
    duration = e.get('duration')
    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or not math.isfinite(duration) or duration <= 0:
        raise ValueError('节目时长缺失或无效，需要人工核对')
    description = e.get('description') or ''
    chapters = []
    for line in description.splitlines():
        match = re.match(r'^\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s+(.+)', line)
        if match:
            h, m, s, title = match.groups()
            start = int(h or 0) * 3600 + int(m) * 60 + int(s)
            if int(s) < 60 and (not h or int(m) < 60) and start < duration:
                chapters.append({'start': start, 'title': title.strip()})
    # transcript.mediaId 是音频关联信息，不是逐字稿。
    return dict(version=1, platform='xiaoyuzhou', url=canonical, id=e['eid'],
                title=e['title'], show=(e.get('podcast') or {}).get('title', ''),
                duration=duration, date=e.get('pubDate'), audio_url=audio_url,
                description=description, chapters=chapters,
                cover=(e.get('image') or {}).get('picUrl', ''),
                transcript_status='not_acquired',
                transcript_note='公开元数据中的 mediaId 不代表已取得逐字稿；需要现成全文或转写')


def download(url, target, limit, expected_sha=None, allowed_host=None):
    target = Path(target)
    if target.exists():
        if expected_sha and sha(target) == expected_sha:
            return
        raise ValueError('文件已经存在且未经确认，拒绝覆盖：' + str(target))
    temp = target.with_suffix(target.suffix + '.part')
    request = urllib.request.Request(url, headers={'User-Agent': 'podcast-visualizer/0.2'})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            host = urlsplit(response.url).hostname or ''
            if urlsplit(response.url).scheme != 'https' or (allowed_host and not allowed_host(host)):
                raise ValueError('下载被重定向到未确认的来源')
            if response.status != 200:
                raise ValueError('完整下载未返回 HTTP 200')
            expected_size = response.headers.get('Content-Length')
            total = 0
            target.parent.mkdir(parents=True, exist_ok=True)
            with temp.open('wb') as output:
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    total += len(block)
                    if total > limit:
                        raise ValueError('文件超出预期大小，停止下载')
                    output.write(block)
            if not total or (expected_size and total != int(expected_size)):
                raise ValueError('下载不完整')
        if expected_sha and sha(temp) != expected_sha:
            raise ValueError('模型 SHA-256 不匹配，不使用这个文件')
        temp.replace(target)
    except Exception:
        # 保留原文件；只清除本次临时下载。
        temp.unlink(missing_ok=True)
        raise


def probe(path):
    if not shutil.which('ffprobe'):
        raise ValueError('缺少 ffprobe；由 Agent 使用宿主现有媒体能力或官方包管理器准备依赖')
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration,size', '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)['format']
    duration = float(data['duration'])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('无法确认完整音频时长')
    return duration


def fetch(url, out):
    canonical = episode_url(url)
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    record = out / 'source.json'
    audio = out / 'audio.mp3'
    if record.exists():
        data = json.loads(record.read_text(encoding='utf-8'))
        if data['url'] != canonical:
            raise ValueError('目录属于另一集；请选择新目录')
        if audio.exists() and data.get('audio_sha256') == sha(audio):
            if abs(data['decoded_duration'] - data['duration']) > max(5, data['duration'] * .02):
                raise ValueError('缓存音频时长仍不一致，需要核对来源版本')
            return data
        if audio.exists():
            raise ValueError('已缓存音频发生变化；请用新目录重新取源')
    else:
        with urllib.request.urlopen(canonical, timeout=30) as response:
            page = response.read(5 * 1024 * 1024 + 1)
        if len(page) > 5 * 1024 * 1024:
            raise ValueError('页面超出预期大小')
        data = parse_episode(page.decode('utf-8'), canonical)
        save_json(record, data)
    download(data['audio_url'], audio, 2 * 1024**3,
             allowed_host=lambda h: h == 'xyzcdn.net' or h.endswith('.xyzcdn.net'))
    measured = probe(audio)
    delta = abs(measured - data['duration'])
    data.update(audio_sha256=sha(audio), decoded_duration=measured,
                metadata_duration_delta=round(delta, 3), download_bytes=audio.stat().st_size)
    save_json(record, data)
    if delta > max(5, data['duration'] * .02):
        raise ValueError('音频与元数据时长差异超过 2%/5秒，需要检查广告插入、版本或截断；不标记完整')
    return data


def normalize_asr(path):
    """隔离零时长片段并留痕，不捏造时间，不修改原始 VTT。"""
    blocks = re.split(r'\n\s*\n', Path(path).read_text(encoding='utf-8').strip())
    kept, excluded = [], []
    for block in blocks:
        match = re.search(r'([\d:.]+)\s+-->\s+([\d:.]+)', block)
        if match and seconds(match[1]) == seconds(match[2]):
            excluded.append(dict(start=seconds(match[1]), raw=block, reason='零时长，未伪造起止时间'))
        else:
            kept.append(block)
    with tempfile.TemporaryDirectory() as temp:
        clean = Path(temp) / 'normalized.vtt'
        clean.write_text('\n\n'.join(kept), encoding='utf-8')
        result = normalize(clean)
    result['excluded_cues'] = excluded
    if excluded:
        result['warnings'].append('隔离 %d 个零时长片段；文字保留在 excluded_cues，须复核漏字' % len(excluded))
    return result


def transcript_report(segments, duration):
    if not segments:
        raise ValueError('转写没有产生文字')
    gaps = []
    previous = 0.0
    repeats = []
    last = None
    for s in segments:
        if s['start'] is None or s['end'] > duration + 2:
            raise ValueError('转写时间缺失或超出音频范围')
        if s['start'] - previous > 20:
            gaps.append([round(previous, 2), round(s['start'], 2)])
        if s['text'] == last:
            repeats.append(s['id'])
        last = s['text']
        previous = max(previous, s['end'])
    if duration - previous > 20:
        gaps.append([round(previous, 2), round(duration, 2)])
    return dict(status='ASR_COMPLETE_REVIEW_REQUIRED', duration=duration,
                first_start=segments[0]['start'], last_end=segments[-1]['end'],
                segment_count=len(segments), gaps_over_20_seconds=gaps,
                adjacent_repeated_segments=repeats,
                note='进程完成不等于语义正确；空档可能是音乐或漏转，需核对。说话人未分离。')


def transcribe(out, model, cpu=False, prompt=''):
    out = Path(out).resolve()
    data = json.loads((out / 'source.json').read_text(encoding='utf-8'))
    audio = out / 'audio.mp3'
    if sha(audio) != data.get('audio_sha256'):
        raise ValueError('输入音频与取源记录不一致')
    for executable in ('ffmpeg', 'whisper-cli'):
        if not shutil.which(executable):
            raise ValueError('缺少 ' + executable + '；请由 Agent 准备本地依赖或调用宿主转写能力')
    model = Path(model).expanduser().resolve()
    if not model.is_file():
        raise ValueError('模型不存在；使用 model 命令下载官方权重，无需 API 密钥')
    fingerprint = dict(audio=sha(audio), model=sha(model), language='zh', prompt=prompt)
    report_path = out / 'asr-report.json'
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding='utf-8'))
        if report.get('input') == fingerprint and all((out / name).exists() and sha(out / name) == digest for name, digest in report.get('output_sha256', {}).items()) and report.get('output_sha256'):
            return report
        raise ValueError('已有不同的转写结果；使用新的工作目录保留旧版')
    wav = out / 'audio-16k.wav'
    if not wav.exists():
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', str(audio), '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', str(wav)], check=True)
    elif abs(probe(wav) - data['decoded_duration']) > .1:
        raise ValueError('缓存 WAV 时长不一致，请检查上一次音频转换')
    stem = out / 'asr-working'
    command = ['whisper-cli', '-m', str(model), '-f', str(wav), '-l', 'zh', '-oj', '-ovtt', '-otxt', '-of', str(stem)]
    if cpu:
        command.append('-ng')
    if prompt:
        command += ['--prompt', prompt]
    with (out / 'asr.log').open('w', encoding='utf-8') as log:
        run = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    if run.returncode:
        raise ValueError('本地转写失败，详见 asr.log；Metal 不可用时请求宿主权限或改用 --cpu，不把失败当作转写成功')
    normalized = normalize_asr(stem.with_suffix('.vtt'))
    report = transcript_report(normalized['segments'], data['decoded_duration'])
    report.update(input=fingerprint, engine='whisper.cpp', model_file=model.name,
                  language='zh', normalization_warnings=normalized['warnings'])
    for ext in ('.vtt', '.txt', '.json'):
        stem.with_suffix(ext).replace(out / ('transcript' + ext))
    save_json(out / 'segments.json', normalized)
    report['output_sha256'] = {name: sha(out / name) for name in ('transcript.vtt', 'transcript.txt', 'transcript.json', 'segments.json')}
    save_json(report_path, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('doctor')
    model = commands.add_parser('model')
    model.add_argument('--cache', type=Path, default=Path.home() / '.cache/podcast-visualizer')
    for name in ('fetch', 'prepare'):
        command = commands.add_parser(name)
        command.add_argument('url')
        command.add_argument('--out', required=True, type=Path)
        if name == 'prepare':
            command.add_argument('--model', type=Path, default=Path.home() / '.cache/podcast-visualizer' / MODEL_NAME)
            command.add_argument('--cpu', action='store_true')
            command.add_argument('--prompt', default='')
    args = parser.parse_args()
    try:
        if args.command == 'doctor':
            result = {x: shutil.which(x) for x in ('ffmpeg', 'ffprobe', 'whisper-cli')}
            result['default_model'] = str(Path.home() / '.cache/podcast-visualizer' / MODEL_NAME)
            result['model_exists'] = Path(result['default_model']).is_file()
        elif args.command == 'model':
            target = args.cache.expanduser() / MODEL_NAME
            download(MODEL_URL, target, MODEL_BYTES, MODEL_SHA256)
            result = dict(model=str(target), sha256=sha(target))
        else:
            data = fetch(args.url, args.out)
            result = dict(status='SOURCE_COMPLETE', title=data['title'], duration=data['decoded_duration'], out=str(args.out))
            if args.command == 'prepare':
                result = transcribe(args.out, args.model, args.cpu, args.prompt)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        print('BLOCK: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
