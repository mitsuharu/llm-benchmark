import unittest
from api import duration
from rules import advance

class Legacy(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(duration([[0,3],[4,0]]),8)
        self.assertEqual(duration([[0,2,2],[2,0,2],[2,2,0]]),8)

    def test_return(self):
        self.assertEqual(advance(5,2,None,False),7)
