import base64
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("podcast", ROOT / "scripts/podcast.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class RealFailureTests(unittest.TestCase):
    def test_original_title_author_and_linked_summary_survive_build(self):
        self.data['source']['title'] = '作者原题 <含符号>'
        self.data['source']['authors'] = ['作者甲', '作者乙']
        self.data['editorial']['title'] = '不应替换原题的编辑标题'
        self.data['editorial']['closing'] = {'text': '综合已有观点', 'claim_ids': [self.data['claims'][0]['id']]}
        source = self.base / 'content.json'
        source.write_text(json.dumps(self.data))
        p.build(source, self.base / 'site')
        page = (self.base / 'site/index.html').read_text()
        self.assertIn('<h1 id="page-title">作者原题 &lt;含符号&gt;</h1>', page)
        self.assertIn('作者甲、作者乙', page)
        self.assertNotIn('不应替换原题的编辑标题', page)
        self.assertLess(page.index('id="listen-first"'), page.index('id="stories"'))
        self.assertGreater(page.index('id="closing"'), page.index('id="stories"'))

    def test_cover_is_packaged_and_cannot_escape_source_directory(self):
        hero = {'image': self.data['cards'][0]['image'], 'alt': '封面', 'claim_ids': [self.data['claims'][0]['id']]}
        self.data['editorial']['hero'] = hero
        source = self.base / 'with-cover.json'
        source.write_text(json.dumps(self.data))
        out = self.base / 'cover-site'
        p.build(source, out)
        self.assertTrue((out / 'cards/00-cover.png').is_file())
        self.assertIn('hero-cover', (out / 'index.html').read_text())
        hero['image'] = '../outside.png'
        with self.assertRaises(ValueError): p.validate(self.data, self.base)

    def test_audio_credentials_and_unfounded_closing_are_rejected(self):
        self.data['source']['audio_url'] = 'https://example.com/audio?token=private'
        with self.assertRaises(ValueError): p.validate(self.data, self.base)
        self.data['source'].pop('audio_url')
        self.data['editorial']['closing'] = {'text': '结尾', 'claim_ids': ['not-a-claim']}
        with self.assertRaises(ValueError): p.validate(self.data, self.base)

    def test_paragraph_evidence_and_figure_position_are_checked(self):
        data = copy.deepcopy(self.data)
        data['cards'][0]['body'] = [{'heading': '理由', 'text': '需要对应依据', 'refs': ['missing']}]
        with self.assertRaises(ValueError):
            p.validate(data, self.base)
        data['cards'][0]['body'][0]['refs'] = [data['segments'][0]['id']]
        data['cards'][0]['figure_after'] = 2
        with self.assertRaises(ValueError):
            p.validate(data, self.base)
        data['cards'][0]['figure_after'] = 1
        self.assertEqual(p.validate(data, self.base)['status'], 'PASS')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.data = {'version': 1, 'source': {'title': '测试来源', 'show': '测试', 'kind': 'demo', 'url': '', 'language': 'zh', 'duration': 20, 'coverage': 'full', 'coverage_note': '测试数据', 'transcript_origin': '单元测试'}, 'editorial': {'title': '测试', 'subtitle': '测试', 'audience': '测试', 'not_covered': '测试', 'reading_minutes': 1, 'highlights': ['测试']}, 'segments': [{'id': 's1', 'start': 0, 'end': 20, 'speaker': '测试', 'text': '测试依据'}], 'claims': [{'id': 'c1', 'text': '测试观点', 'kind': '测试', 'refs': ['s1']}], 'cards': [{'id': 'card01', 'title': '测试', 'summary': '测试', 'alt': '测试', 'image': 'images/01.png', 'claim_ids': ['c1'], 'body': [{'heading': '测试', 'text': '测试正文'}]}]}
        (self.base / "images").mkdir()
        (self.base / "images/01.png").write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a6wkAAAAASUVORK5CYII="))

    def test_youtube_rollover_keeps_new_single_word_and_real_repetition(self):
        vtt = self.base / "rolling.vtt"
        vtt.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nhello<00:00:00.500><c> world</c>\n\n00:00:01.000 --> 00:00:01.010\nhello world\n \n\n00:00:01.010 --> 00:00:02.000\nhello world\nagain.\n\n00:00:02.000 --> 00:00:02.010\nagain.\n \n\n00:00:04.000 --> 00:00:05.000\nagain.\n")
        result = p.normalize(vtt)
        self.assertEqual([r["text"] for r in result["segments"]], ["hello world", "again.", "again."])
        self.assertEqual(result["segments"][1]["start"], 1.01)

    def test_missing_timestamp_is_never_invented(self):
        f = self.base / "input.txt"
        f.write_text("一个没有时间的观点")
        result = p.normalize(f)
        self.assertIsNone(result["segments"][0]["start"])
        self.assertIn("不得伪造",result["warnings"][0])

    def test_malformed_subtitle_does_not_silently_disappear(self):
        f = self.base / "input.srt"
        f.write_text("1\n00:00:02,000 --> 00:00:01,000\n倒序")
        with self.assertRaises(ValueError): p.normalize(f)

    def test_broken_evidence_stops_build(self):
        self.data["claims"][0]["refs"] = ["missing"]
        with self.assertRaises(ValueError): p.validate(self.data,self.base)

    def test_media_cannot_escape_with_symlink(self):
        outside = self.base / "private.png"
        outside.write_bytes(b"\x89PNG\r\n\x1a\nprivate")
        (self.base / "images/link.png").symlink_to(outside)
        with self.assertRaises(ValueError): p.image_asset(self.base / "images","link.png")

    def test_executable_and_credential_urls_are_rejected(self):
        for url in ["javascript:alert(1)", "https://user:secret@example.com/", "https://example.com/?token=secret", "https://example.com/\nfoo"]:
            with self.subTest(url=url), self.assertRaises(ValueError): p.safe_url(url)

    def test_platform_timestamp_preserves_episode_and_part(self):
        result = p.source_link("https://www.bilibili.com/video/BVexample?p=2&t=1", 75)
        self.assertIn("p=2", result)
        self.assertIn("t=75", result)
        self.assertEqual(p.source_link("https://example.com/episode",75),"https://example.com/episode")

    def test_untrusted_text_stays_text_and_build_is_offline(self):
        self.data["editorial"]["title"] = '<img src=x onerror="alert(1)">'
        self.data["cards"][0]["alt"] = "</script><script>alert(1)</script>"
        source = self.base / "content.json"
        source.write_text(json.dumps(self.data))
        target = self.base / "site"
        p.build(source,target)
        page = (target / "index.html").read_text()
        self.assertNotIn('<img src=x onerror=',page)
        self.assertNotIn('</script><script>alert(1)',page)
        self.assertIn("data:image/png;base64,",page)
        self.assertNotIn('src="https://',page)
        self.assertTrue((target / "cards/01-card01.png").is_file())
        with self.assertRaises(ValueError): p.build(source,target)

    def test_invalid_template_leaves_no_partial_deliverable(self):
        source = self.base / "content.json"
        source.write_text(json.dumps(self.data))
        template = self.base / "bad.html"
        template.write_text("@@UNKNOWN@@")
        target = self.base / "bad-site"
        with self.assertRaises(ValueError): p.build(source,target,template)
        self.assertFalse(target.exists())

if __name__ == "__main__":
    unittest.main()
