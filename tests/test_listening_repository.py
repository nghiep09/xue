import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from listening_repository import PACKS, available_levels, load_dialogues, matching_dialogues, read_json
from practice_engine import answer_ok

ASSETS = Path(__file__).resolve().parents[1] / 'assets'

class ListeningRepositoryTests(unittest.TestCase):
    def test_levels_and_single_pack_read(self):
        with patch('listening_repository.read_json', wraps=read_json) as reads:
            self.assertEqual(available_levels(ASSETS), list(PACKS))
            self.assertEqual([p.args[0].name for p in reads.call_args_list], ['listening_dialogues.json'])
        with patch('listening_repository.read_json', wraps=read_json) as reads:
            dialogues=load_dialogues(ASSETS, 'Level 6 · Nâng cao')
            self.assertTrue(dialogues)
            self.assertEqual([p.args[0].name for p in reads.call_args_list], ['listening_dialogues.json','HSK6.json'])
        with patch('listening_repository.read_json', wraps=read_json) as reads:
            dialogues=load_dialogues(ASSETS, 'Level 7–9 · Cao cấp')
            self.assertTrue(dialogues)
            self.assertEqual([p.args[0].name for p in reads.call_args_list], ['listening_dialogues.json','HSK7-9.json'])

    def test_count_and_schema(self):
        data=load_dialogues(ASSETS)
        new=[d for d in data if d['id'].startswith('LISTEN-HSK')]
        self.assertEqual(set(d['level'] for d in new),set(PACKS))
        self.assertTrue(all(3<=len(d['questions'])<=5 for d in new))
        ids=set()
        for d in data:
            self.assertNotIn(d['id'],ids);ids.add(d['id'])
            if d['id'].startswith('LISTEN-HSK'):
                self.assertEqual(len(d['lines']),len(d['translations']))
            for q in d['questions']:
                self.assertNotIn(q['id'],ids);ids.add(q['id'])
                self.assertIn(q['answer'],q['options'])
                self.assertEqual(len(q['options']),len(set(q['options'])))
                self.assertTrue(answer_ok(q,q['answer']))
                # No alternative can normalize to the same answer.
                self.assertEqual(sum(answer_ok(q,opt) for opt in q['options']),1)

    def test_review_retains_saved_question_ids(self):
        dialogues=load_dialogues(ASSETS)
        legacy=next(d for d in dialogues if not d['id'].startswith('LISTEN-HSK'))
        new=next(d for d in dialogues if d['id'].startswith('LISTEN-HSK'))
        wanted={legacy['questions'][0]['id'],new['questions'][0]['id']}
        selected=matching_dialogues(dialogues,wanted)
        self.assertEqual({q['id'] for _,qs in selected for q in qs},wanted)
        self.assertEqual(len(selected),2)

if __name__=='__main__':unittest.main()
