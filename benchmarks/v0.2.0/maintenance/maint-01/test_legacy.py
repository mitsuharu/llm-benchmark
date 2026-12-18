import unittest
from cache import Cache
from flight import Flight

class Legacy(unittest.IsolatedAsyncioTestCase):
    async def test_hit(self):
        calls = []
        async def load(u,q):
            calls.append((u,q))
            return [q]
        c = Cache()
        self.assertEqual(await c.get("a","Q",load), ["Q"])
        self.assertEqual(await c.get("a","q",load), ["Q"])
        self.assertEqual(len(calls), 1)

    async def test_join(self):
        async def load():
            return 42
        self.assertEqual(await Flight().join("k",load),42)
