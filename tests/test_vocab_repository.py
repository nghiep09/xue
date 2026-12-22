"""Split-file regressions and the sixth generated speaking question."""
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from vocab_repository import VocabRepository, rebuild_index, read_json
from vocab_study import WordIndex, WordQuizTracker, word_id
from vocab_navigation import select_word_questions, group_lessons
from practice_engine import speech_match, SPEECH_PASS_SCORE

ROOT = Path(__file__).resolve().parents[1] / 'assets'


class VocabularyRepositoryTests(unittest.TestCase):
    def test_startup_reads_index_only(self):
        with patch('vocab_repository.read_json', wraps=read_json) as reads:
            repo = VocabRepository(ROOT)
            idx = WordIndex(repo.lessons)
            self.assertEqual(repo.loaded_packs, ())
            self.assertEqual([call.args[0].name for call in reads.call_args_list], ['vocab_index.json'])
            self.assertEqual(len(idx.search('', level='HSK1')), 300)
            self.assertTrue(idx.search('愛'))
            self.assertEqual(repo.loaded_packs, ())
            for level in ('HSK1','HSK5','HSK1'):
                word = idx.words[idx.by_level[level][0]][1]
                questions = select_word_questions(word, random.Random(18))
                self.assertEqual(len(questions),6)
                self.assertEqual(repo.loaded_packs, (level+'.json',))
                self.assertTrue(all(idx.questions[q['id']] == word.stable_id for q in questions))

    def test_full_metadata_and_loaded_questions_match_packs(self):
        repo = VocabRepository(ROOT)
        idx = WordIndex(repo.lessons)
        for path in repo.paths.values():
            lessons = read_json(path)
            for lesson in lessons:
                for original in lesson['words']:
                    k = word_id(lesson, original)
                    l, lazy = idx.words[k]
                    self.assertEqual(l['id'], lesson['id'])
                    self.assertEqual(dict(lazy), original)
                    self.assertTrue(all(idx.questions[q['id']] == k for q in original['exercises']))
        self.assertLessEqual(len(repo.loaded_packs),1)

    def test_new_pack_and_index_regeneration(self):
        original = read_json(ROOT / 'vocab/HSK1.json')[0]
        with tempfile.TemporaryDirectory() as d:
            assets = Path(d)
            (assets/'vocab').mkdir()
            p1 = assets/'vocab/HSK1.json'
            p1.write_text(json.dumps([original],ensure_ascii=False),encoding='utf-8')
            rebuild_index(assets)
            self.assertEqual(VocabRepository(assets).loaded_packs, ())
            new = json.loads(json.dumps(original).replace('HSK1-L01','HSK6-L01').replace('APPVOC-hsk1-','APPVOC-hsk6-'))
            (assets/'vocab/HSK6.json').write_text(json.dumps([new],ensure_ascii=False),encoding='utf-8')
            repo = VocabRepository(assets)
            self.assertEqual(list(group_lessons(repo.lessons)),['HSK1','HSK6'])
            self.assertEqual(repo.loaded_packs, ())
            idx=WordIndex(repo.lessons)
            self.assertEqual(len(idx.by_level['HSK6']),len(new['words']))
            original['words'][0]['meaning']='Thay đổi nghĩa của từ trong pack'
            p1.write_text(json.dumps([original],ensure_ascii=False),encoding='utf-8')
            self.assertEqual(VocabRepository(assets).lessons[0]['words'][0]['meaning'],original['words'][0]['meaning'])
            rebuild_index(assets)
            with patch('vocab_repository.read_json',wraps=read_json) as reads:
                repo=VocabRepository(assets)
                self.assertEqual(len(reads.call_args_list),1)
                self.assertEqual(repo.lessons[0]['words'][0]['meaning'],original['words'][0]['meaning'])

    def test_speech_completes_word_and_skip_does_not_count_wrong(self):
        repo=VocabRepository(ROOT)
        index=WordIndex(repo.lessons)
        k=index.by_level['HSK1'][0]
        qs=select_word_questions(index.words[k][1],random.Random(8))
        tracker=WordQuizTracker(index,qs)
        state={}
        for q in qs[:5]:self.assertTrue(tracker.answer(state,q,True))
        self.assertEqual(state['word_progress'][k]['rating'],0)
        self.assertTrue(tracker.answer(state,qs[-1],True))
        self.assertEqual(state['word_progress'][k]['attempts'],6)
        self.assertEqual(state['word_progress'][k]['rating'],2)
        tracker=WordQuizTracker(index,qs)
        skipped={}
        for q in qs[:5]:tracker.answer(skipped,q,True)
        tracker.skip(qs[-1])
        self.assertEqual(skipped['word_progress'][k]['attempts'],5)
        self.assertEqual(skipped['word_progress'][k]['wrong'],0)
        self.assertEqual(skipped['word_progress'][k]['rating'],0)
        self.assertEqual(tracker.remaining[k],0)
        tracker=WordQuizTracker(index,qs)
        wrong={}
        for q in qs[:5]:tracker.answer(wrong,q,True)
        tracker.answer(wrong,qs[-1],False)
        self.assertEqual(wrong['word_progress'][k]['wrong'],1)
        self.assertEqual(wrong['word_progress'][k]['rating'],0)

    def test_read_aloud_match(self):
        w=VocabRepository(ROOT).lessons[0]['words'][0]
        q=select_word_questions(w,random.Random(42))[-1]
        self.assertEqual(speech_match(q['answer'],q['question']),100)
        self.assertEqual(speech_match(q['answer'],q['question'].rstrip('。！？')),100)
        self.assertLess(speech_match(q['answer'],''),SPEECH_PASS_SCORE)
        self.assertLess(speech_match(q['answer'],'xyz'),SPEECH_PASS_SCORE)
        self.assertLess(speech_match(q['answer'],'龘'),SPEECH_PASS_SCORE)

if __name__=='__main__':
    unittest.main()
