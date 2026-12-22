import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch
from collections import Counter
from practice_engine import answer_ok, chinese_only
from grammar import normalize
from listening_repository import PACKS, read_json
from listening_sentence_repository import available_sentence_levels, load_sentence_pack, review_sentence_items, prepare_sentence_question
from dialogue_voice import speech_preferences, update_speech_preferences, voice_options

ASSETS=Path(__file__).resolve().parents[1]/'assets'

class ListeningSentenceTests(unittest.TestCase):
    def test_lazy_level_and_review(self):
        with patch('listening_sentence_repository.read_json',wraps=read_json) as reader:
            self.assertEqual(available_sentence_levels(ASSETS),list(PACKS))
            self.assertEqual(reader.call_count,0)
            rows=load_sentence_pack(ASSETS,'Level 4 · Trung cấp')
            self.assertTrue(rows)
            self.assertEqual([x.args[0].name for x in reader.call_args_list],['HSK4.json'])
        with patch('listening_sentence_repository.read_json',wraps=read_json) as reader:
            found=review_sentence_items(ASSETS,{rows[0]['id'],'G-legacy-vocabulary'})
            self.assertEqual(found,[rows[0]])
            self.assertEqual([x.args[0].name for x in reader.call_args_list],['HSK4.json'])
        self.assertEqual(review_sentence_items(ASSETS,{'G-legacy-vocabulary'}),[])

    def test_all_sentences_and_three_questions_each(self):
        ids=set(); sentences=set(); qids=set(); rng=random.Random(51)
        levels=available_sentence_levels(ASSETS)
        self.assertEqual(len(levels),7)
        counts=[]
        for level in levels:
            rows=load_sentence_pack(ASSETS,level);counts.append(len(rows))
            for item in rows:
                self.assertEqual(item['level'],level)
                self.assertNotIn(item['id'],ids);ids.add(item['id'])
                self.assertNotIn(chinese_only(item['han']),sentences);sentences.add(chinese_only(item['han']))
                self.assertEqual(chinese_only(item['han']),''.join(item['tokens']))
                self.assertGreaterEqual(len(item['tokens']),3)
                self.assertLessEqual(len(item['tokens']),18)
                self.assertEqual(item['tokens'].count(item['fill']['answer']),1)
                self.assertEqual(item['fill']['question'].count('____'),1)
                self.assertEqual(normalize(item['fill']['question'].replace('____',item['fill']['answer'])),normalize(item['han']))
                self.assertEqual(len(item['options']),4)
                self.assertEqual(len({normalize(x) for x in item['options']}),4)
                for kind in ('choose','fill','reorder'):
                    q=prepare_sentence_question(item,kind,rng)
                    self.assertNotIn(q['id'],qids);qids.add(q['id'])
                    self.assertEqual(q['audio_text'],item['han'])
                    self.assertTrue(answer_ok(q,q['answer']))
                    self.assertEqual(q['id'],'LIST-'+kind+'-'+item['id'])
                    if kind=='choose':
                        self.assertEqual(Counter(q['options']),Counter(item['options']))
                        self.assertEqual(sum(answer_ok(q,x) for x in q['options']),1)
                    elif kind=='fill':
                        self.assertEqual(q['answer'],item['fill']['answer'])
                    else:
                        self.assertEqual(Counter(q['tokens']),Counter(item['tokens']))
                        self.assertFalse(answer_ok(q,''.join(q['tokens'])))
                        self.assertTrue(answer_ok(q,item['han']))
        self.assertTrue(all(n>0 for n in counts))
        self.assertEqual(len(ids),sum(counts))
        self.assertEqual(len(qids),3*len(ids))

    def test_voice_preferences(self):
        study={}
        self.assertEqual(speech_preferences(study),{'voice_a':'','voice_b':'','rate':'1.0','gap':'500'})
        update_speech_preferences(study,voice_a='voice-a',voice_b='voice-b',rate='1.25',gap='750')
        self.assertEqual(speech_preferences(study)['rate'],'1.25')
        self.assertEqual(speech_preferences(study)['voice_b'],'voice-b')
        update_speech_preferences(study,gap='100000',rate='nan',voice_a=3)
        self.assertEqual(speech_preferences(study)['gap'],'500')
        self.assertEqual(speech_preferences(study)['rate'],'1.0')
        self.assertEqual(speech_preferences(study)['voice_a'],'')
        choices=voice_options({'voices':[{'name':'a','locale':'zh-CN','network':False},{'name':'b','locale':'zh-TW','network':True}]})
        self.assertEqual(list(choices.values()),['','a','b'])

if __name__=='__main__':unittest.main()
