import unittest
from offsets import index
from edits import apply
from history import Document


class Regression(unittest.TestCase):
    def test_units(self):
        s="猫🐈\r\nA\u0301"
        self.assertEqual([index(s,n) for n in (0,1,3,5,6,7)],[0,1,2,4,5,6])
        for n in (2,4,-1,8,True,1.0):
            self.assertRaises(ValueError,index,s,n)

    def test_same_boundary(self):
        ops=[[2,4,"R"],[2,2,"A"],[0,2,"L"],[2,2,"B"],[4,4,"!"],[0,0,"?"]]
        self.assertEqual(apply("abcd",ops),"?LABR!")
        self.assertEqual(ops[0],[2,4,"R"])

    def test_invalid_ops(self):
        for ops in [[(1,3,""),(2,2,"x")],[(1,2,""),(1,3,"!")],[(2,1,"")],
                    [(0,False,"a")],[(0,1,1)],[(0,1)],["012"],[None],[(2,7,"")]]:
            self.assertRaises(ValueError,apply,"abcd",ops)

    def test_unicode(self):
        self.assertEqual(apply("a🐈b\r\nc",[(4,6,"/"),(1,3,"犬")]),"a犬b/c")
        self.assertRaises(ValueError,apply,"🐈",[(1,1,"")])
        self.assertRaises(ValueError,apply,"a\r\n",[(1,2,"")])
        self.assertRaises(ValueError,Document,"\ud800")
        self.assertRaises(ValueError,apply,"",[(0,0,"\udfff")])

    def test_atomic(self):
        d=Document("abc")
        d.commit(0,[(1,2,"X")])
        d.undo()
        self.assertRaises(RuntimeError,d.commit,0,[None])
        self.assertRaises(ValueError,d.commit,2,[(0,0,"x"),(1,9,"")])
        self.assertEqual((d.text,d.revision),("abc",2))
        self.assertEqual(d.redo(),3)
        self.assertEqual(d.text,"aXc")

    def test_branch(self):
        d=Document("a")
        self.assertEqual(d.undo(),0)
        d.commit(0,[(0,1,"b")])
        self.assertRaises(ValueError,d.commit,True,[])
        self.assertRaises(ValueError,d.commit,-1,[])
        d.undo()
        self.assertEqual(d.commit(2,[(0,1,"a")]),2)
        self.assertEqual(d.redo(),3)
        d.undo()
        d.commit(4,[(0,1,"c")])
        self.assertEqual(d.redo(),5)
        self.assertEqual(d.text,"c")

    def test_crlf_join(self):
        d=Document("\rX\n")
        self.assertEqual(d.commit(0,[(1,2,"")]),1)
        self.assertEqual(d.text,"\r\n")
        self.assertRaises(ValueError,d.commit,1,[(1,1,"z")])
        self.assertEqual(d.undo(),2)
        self.assertEqual(d.text,"\rX\n")
        self.assertEqual(d.redo(),3)
        self.assertEqual(d.text,"\r\n")

    def test_history(self):
        d=Document("ab")
        d.commit(0,[(2,2,"!"),(0,0,"?")])
        d.commit(1,[(1,3,"🐈")])
        for op,text in [(d.undo,"?ab!"),(d.undo,"ab"),(d.redo,"?ab!"),(d.redo,"?🐈!")]:
            op()
            self.assertEqual(d.text,text)
        self.assertEqual(d.revision,6)

    def test_large(self):
        s="🐈a"*30000
        ops=[(3*i+2,3*i+3,"b") for i in range(29999,-1,-1)]
        self.assertEqual(apply(s,ops),"🐈b"*30000)
