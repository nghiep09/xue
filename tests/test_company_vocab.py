"""Company lesson integrity, legacy HSK separation, script aliases and progress."""
import unittest
import hashlib, json, random
from collections import Counter
from pathlib import Path
from grammar import correct
from vocab_navigation import COMPANY_LEVEL, EXERCISE_TYPES, select_word_questions, group_lessons
from vocab_repository import VocabRepository
from vocab_study import WordIndex, WordQuizTracker, examples, word_id
from study_plus import make_exam, record_skill, validate_extra
from progress_rows import word_result
from practice_engine import speech_match

ASSETS = Path(__file__).resolve().parents[1]/'assets'
DIGEST='522efc3099a8ba14178be5f955b4a91a07c7a4610fb985b9e4e32a92afe5faaf'

class CompanyVocabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=VocabRepository(ASSETS)
        cls.idx=WordIndex(cls.repo.lessons)
        cls.lessons=group_lessons(cls.repo.lessons)[COMPANY_LEVEL]
        cls.raw=json.loads((ASSETS/'vocab/company.json').read_text(encoding='utf-8'))

    def test_source_preserved(self):
        fields=['hanzi','pinyin','meaning','hanviet','tokens','translation','accepted']
        source=[{k:w[k] for k in fields} for l in self.raw for w in l['words'] if w['origin']=='source']
        self.assertEqual(len(source),470)
        actual=hashlib.sha256(json.dumps(source,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.assertEqual(actual,DIGEST)
        self.assertEqual(sum(w['origin']=='supplement' for l in self.raw for w in l['words']),36)

    def test_groups_and_lesson_sizes(self):
        self.assertEqual(len(self.lessons),41)
        self.assertEqual(len({l['group_id'] for l in self.lessons}),11)
        self.assertEqual(len(self.idx.by_level[COMPANY_LEVEL]),506)
        self.assertTrue(all(10<=len(l['words'])<=15 for l in self.lessons))
        self.assertEqual(sum(len(v) for k,v in self.idx.by_level.items() if k.startswith('HSK')),5429)
        self.assertTrue(all(l['id'].startswith('COMPANY-') for l in self.lessons))

    def test_all_examples_and_questions(self):
        ids=set()
        for lesson in self.raw:
            for word in lesson['words']:
                for f in ('hanzi','traditional','simplified','pinyin','meaning','hanviet','translation'):
                    self.assertTrue(word[f],f)
                ex=examples(word)
                self.assertEqual(ex[0],(''.join(word['tokens']),word['translation']))
                self.assertEqual(len(ex),3)
                self.assertTrue(all(word['hanzi'] in a for a,b in ex))
                self.assertEqual(Counter(q['type'] for q in word['exercises']),dict.fromkeys(EXERCISE_TYPES,3))
                qs=select_word_questions(word,random.Random(42))
                self.assertEqual([q['type'] for q in qs],[*EXERCISE_TYPES,'speak_repeat'])
                for q in word['exercises']:
                    self.assertNotIn(q['id'],ids);ids.add(q['id'])
                    self.assertTrue(correct(q,q['answer']))
                    if q['type']=='multiple_choice':
                        self.assertEqual(len(set(q['options'])),4)
                        self.assertIn(q['answer'],q['options'])
                    elif q['type']=='fill_blank':
                        self.assertEqual(q['question'].count('____'),1)
                    elif q['type']=='reorder':
                        self.assertEqual(''.join(q['tokens']),q['answer'])
                self.assertEqual(word_id(lesson,word),word_id(dict(lesson,id='COMPANY-X'),word))
        self.assertEqual(len(ids),7590)

    def test_lazy_cache_and_separate_progress(self):
        repo=VocabRepository(ASSETS);idx=WordIndex(repo.lessons)
        self.assertEqual(repo.loaded_packs,())
        k=idx.by_level[COMPANY_LEVEL][0]
        qs=select_word_questions(idx.words[k][1],random.Random(42))
        self.assertEqual(repo.loaded_packs,('company.json',))
        tracker=WordQuizTracker(idx,qs)
        s={}
        for q in qs:self.assertTrue(tracker.answer(s,q,True))
        self.assertEqual(word_result(s,k),(100,True))
        self.assertEqual(word_result(s,idx.by_level['HSK1'][0]),(0,False))
        record_skill(s,'company',True);validate_extra(s)

    def test_script_search_and_speech(self):
        k=next(k for k in self.idx.by_level[COMPANY_LEVEL] if self.idx.words[k][1]['hanzi']=='職場不法侵害')
        w=self.idx.words[k][1]
        self.assertIn(k,self.idx.search(w['simplified'],COMPANY_LEVEL))
        q=select_word_questions(w,random.Random(12))[-1]
        self.assertTrue(q['acceptedAnswers'])
        self.assertEqual(speech_match(q['acceptedAnswers'][0],q['acceptedAnswers'][0]),100)
        self.assertIn(k,self.idx.search(w['hanzi'],COMPANY_LEVEL))
        self.assertIn(k,self.idx.search(w['pinyin'],COMPANY_LEVEL))
        self.assertRaises(ValueError,make_exam,self.idx,COMPANY_LEVEL)

if __name__=='__main__':unittest.main()
