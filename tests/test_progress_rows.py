import unittest
from progress_rows import result, save_result, aggregate, word_result
class ProgressRowsTests(unittest.TestCase):
    def test_zero_completed(self):
        s={};self.assertEqual(result(s,'best','a'),(0,False));save_result(s,'best','a',0);self.assertEqual(result(s,'best','a'),(0,True))
    def test_best(self):
        s={};save_result(s,'best','a',83);save_result(s,'best','a',50);self.assertEqual(result(s,'best','a'),(83,True))
    def test_aggregate(self):
        self.assertEqual(aggregate({'best':{'a':0}},'best',['a','b']),(50,False))
    def test_legacy_word(self):
        self.assertEqual(word_result({'word_progress':{'a':{'correct':5,'attempts':6}}},'a'),(83,False))
