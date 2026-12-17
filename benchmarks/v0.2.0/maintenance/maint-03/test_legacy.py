import unittest
from history import Document
from edits import apply
from offsets import index

class Legacy(unittest.TestCase):
    def test_ascii(self):
        self.assertEqual(index("abc",2),2)
        self.assertEqual(apply("abc",[(1,2,"x")]),"axc")

    def test_revision(self):
        doc = Document("a")
        self.assertEqual(doc.commit(0,[(1,1,"b")]),1)
        with self.assertRaises(RuntimeError):
            doc.commit(0,[])
        self.assertEqual(doc.text,"ab")
