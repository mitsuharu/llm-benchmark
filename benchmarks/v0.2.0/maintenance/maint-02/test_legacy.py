import unittest
from api import quote
from returns import refund

class Legacy(unittest.TestCase):
    def test_quote(self):
        self.assertEqual(quote([dict(price=25,qty=2)],5),45)
        self.assertEqual(quote([],7),0)

    def test_return(self):
        self.assertEqual(refund([dict(id='x',price=7,qty=3)],0,{'x':1},{'x':3}),14)
