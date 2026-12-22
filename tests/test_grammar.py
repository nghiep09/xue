import unittest, tempfile, json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from grammar import load, correct, review_answer, write_json, validate
from youtube_links import youtube_url
ROOT=Path(__file__).resolve().parents[1]
class GrammarTests(unittest.TestCase):
    def test_import(self):
        # The app's grammar bank can be expanded independently of the Excel fixture.
        # load() validates structure, IDs, required fields and question formats.
        with self.subTest(file='assets/grammar.json'):
            d=load(ROOT/'assets/grammar.json')
            self.assertIs(validate(d),d)
            lessons=[l for v in d['levels'] for l in v['lessons']]
            self.assertTrue(lessons, 'Grammar bank must contain lessons')
            self.assertGreater(sum(len(l['exercises']) for l in lessons),0)
        # The fixed sample workbook still has six levels and thirty exercises.
        with self.subTest(file='tests/fixtures/Grammar.xlsx'):
            d=load(ROOT/'tests/fixtures/Grammar.xlsx')
            self.assertEqual(len(d['levels']),6)
            self.assertEqual(sum(len(l['exercises']) for v in d['levels'] for l in v['lessons']),30)
    def test_video_url(self):
        self.assertEqual(youtube_url('https://youtu.be/abc123xyz90'), 'https://youtu.be/abc123xyz90')
        self.assertEqual(youtube_url('https://www.youtube.com/watch?v=abc123xyz90'), 'https://www.youtube.com/watch?v=abc123xyz90')
        self.assertEqual(youtube_url('https://www.youtube.com/shorts/abc123xyz90'), 'https://www.youtube.com/shorts/abc123xyz90')
        self.assertFalse(youtube_url('https://www.youtube.com.evil.com/watch?v=abc123xyz90'))
        self.assertFalse(youtube_url('javascript:alert(1)'))
        self.assertFalse(youtube_url('https://example.com/video.mp4'))
        data=load(ROOT/'assets/grammar.json')
        data['levels'][0]['lessons'][0]['video_url']='https://youtu.be/abc123xyz90'
        self.assertIs(validate(data), data)
        data['levels'][0]['lessons'][0]['video_url']='https://evil.com'
        with self.assertRaises(ValueError): validate(data)

    def test_answers(self):
        q={'answer':'我是学生。','acceptedAnswers':['我是學生']}
        self.assertTrue(correct(q,'我 是 学生'));self.assertTrue(correct(q,'我是學生'));self.assertFalse(correct(q,'我是老师'))
    def test_review(self):
        q={'id':'Q1','answer':'是'};s={};now=datetime.now(timezone.utc)
        review_answer(s,q,'有',False,now);r=s['review']['Q1'];self.assertEqual(r['wrong'],1);self.assertEqual(datetime.fromisoformat(r['due']),now+timedelta(minutes=10))
        review_answer(s,q,'是',True,now);self.assertEqual(datetime.fromisoformat(r['due']),now+timedelta(days=1))
        review_answer(s,q,'是',True,now);self.assertEqual(r['streak'],2)
    def test_duplicate(self):
        d=load(ROOT/'assets/grammar.json');d['levels'].append(d['levels'][0]);self.assertRaises(ValueError,validate,d)
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'progress.json';write_json(p,{'best':{'G001':100}});self.assertEqual(json.loads(p.read_text())['best']['G001'],100)

class InAppYouTubeTests(unittest.TestCase):
    def test_video_id_formats(self):
        from youtube_links import youtube_video_id
        self.assertEqual(youtube_video_id('https://youtu.be/abc123xyz90'), 'abc123xyz90')
        self.assertEqual(youtube_video_id('https://www.youtube.com/watch?v=abc123xyz90&t=3'), 'abc123xyz90')
        self.assertEqual(youtube_video_id('https://www.youtube.com/shorts/abc123xyz90'), 'abc123xyz90')
        self.assertEqual(youtube_video_id('https://www.youtube.com/live/abc123xyz90'), 'abc123xyz90')
        self.assertEqual(youtube_video_id('https://www.youtube.com/embed/abc123xyz90'), 'abc123xyz90')
        self.assertEqual(youtube_video_id('https://youtu.be/abc123xyz90xxx'), '')
        self.assertEqual(youtube_video_id('https://www.youtube.com.evil.com/watch?v=abc123xyz90'), '')
