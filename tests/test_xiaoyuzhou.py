import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import xiaoyuzhou as x

URL = 'https://www.xiaoyuzhoufm.com/episode/0123456789abcdef01234567'


def page(**changes):
    episode = dict(eid=URL.rsplit('/', 1)[-1], title='原创测试', duration=100,
                   payType='FREE', isPrivateMedia=False,
                   enclosure={'url': 'https://media.xyzcdn.net/demo.mp3'},
                   description='00:05 开始\n01:10 后半段', transcript={'mediaId': 'audio-id'})
    episode.update(changes)
    return '<script type="application/json" id="__NEXT_DATA__">' + json.dumps({'props': {'pageProps': {'episode': episode}}}) + '</script>'


class SourceTests(unittest.TestCase):
    def test_zero_length_asr_is_preserved_for_review_without_fake_times(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'raw.vtt'
            original = 'WEBVTT\n\n00:00:01.000 --> 00:00:01.000\n待核对词\n\n00:00:02.000 --> 00:00:03.000\n有效内容\n'
            path.write_text(original)
            result = x.normalize_asr(path)
            self.assertEqual(path.read_text(), original)
            self.assertEqual(len(result['segments']), 1)
            self.assertEqual(result['segments'][0]['start'], 2)
            self.assertIn('待核对词', result['excluded_cues'][0]['raw'])
            self.assertIn('零时长', result['warnings'][-1])

    def test_canonical_episode_only(self):
        self.assertEqual(x.episode_url(URL+'?utm_source=share'), URL)
        for bad in ('https://example.com/episode/0123456789abcdef01234567', URL.replace('/episode/', '/podcast/'), URL.replace('https:', 'file:'), URL.replace('www.', 'user@www.')):
            with self.assertRaises(ValueError): x.episode_url(bad)

    def test_media_id_is_not_transcript(self):
        data = x.parse_episode(page(), URL)
        self.assertEqual(data['transcript_status'], 'not_acquired')
        self.assertEqual([c['start'] for c in data['chapters']], [5, 70])

    def test_paywall_and_private_not_followed(self):
        for fields in ({'payType':'PAY'}, {'isPrivateMedia':True}, {'media':{'source':{'mode':'PRIVATE'}}}):
            with self.assertRaises(ValueError): x.parse_episode(page(**fields), URL)

    def test_wrong_episode_or_changed_structure(self):
        for html in (page(eid='different'), '<html>login</html>'):
            with self.assertRaises(ValueError): x.parse_episode(html, URL)

    def test_media_origin_and_duration(self):
        for fields in ({'enclosure':{'url':'https://localhost/private'}}, {'duration':True}, {'duration':float('nan')}, {'duration':0}):
            with self.assertRaises(ValueError): x.parse_episode(page(**fields), URL)

    def test_gaps_are_review_items_not_completeness_claims(self):
        report = x.transcript_report([dict(id='s1',start=2,end=5,text='你好'),dict(id='s2',start=35,end=40,text='你好')],100)
        self.assertEqual(report['gaps_over_20_seconds'], [[5,35],[40,100]])
        self.assertEqual(report['adjacent_repeated_segments'], ['s2'])
        self.assertEqual(report['status'], 'ASR_COMPLETE_REVIEW_REQUIRED')

    def test_empty_and_out_of_range_transcripts_fail(self):
        for segments in ([], [dict(id='s1',start=0,end=200,text='错误')]):
            with self.assertRaises(ValueError): x.transcript_report(segments,100)

    def test_cached_bad_duration_still_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory); (out/'audio.mp3').write_bytes(b'test')
            x.save_json(out/'source.json', {'url':URL,'audio_sha256':x.sha(out/'audio.mp3'),'decoded_duration':200,'duration':100})
            with self.assertRaises(ValueError): x.fetch(URL,out)

    def test_cached_audio_modification_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory); (out/'audio.mp3').write_bytes(b'changed')
            x.save_json(out/'source.json', {'url':URL,'audio_sha256':'old'})
            with self.assertRaises(ValueError): x.fetch(URL,out)

    def test_download_checksum_and_partial_cleanup(self):
        class Response:
            status=200; url='https://huggingface.co/file'; headers={'Content-Length':'4'}
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self,n):
                if getattr(self,'done',False):return b''
                self.done=True;return b'data'
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'model.bin'
            with patch.object(x.urllib.request,'urlopen',return_value=Response()):
                with self.assertRaises(ValueError):x.download(Response.url,out,4,'wrong')
            self.assertFalse(out.exists());self.assertFalse(out.with_suffix('.bin.part').exists())
            with patch.object(x.urllib.request,'urlopen',return_value=Response()):
                x.download(Response.url,out,4,hashlib.sha256(b'data').hexdigest())
            self.assertEqual(out.read_bytes(),b'data')


if __name__ == '__main__': unittest.main()
