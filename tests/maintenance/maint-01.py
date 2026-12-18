import asyncio
import gc
import unittest
from cache import Cache
from keys import key


class Regression(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.c = Cache()
        self.pending = []

    async def fetch(self, u, q):
        f = asyncio.get_running_loop().create_future()
        self.pending.append((u, q, f))
        return await f

    async def request(self, user="u", q="x"):
        t = asyncio.create_task(self.c.get(user, q, self.fetch))
        for _ in range(8):
            await asyncio.sleep(0)
        return t

    async def test_identity(self):
        self.assertEqual(key("A", " Straße "), ("A", "strasse"))
        a = await self.request("A", " Straße ")
        b = await self.request("A", "STRASSE")
        c = await self.request("a", "strasse")
        self.assertEqual([(u,q) for u,q,_ in self.pending], [("A"," Straße "),("a","strasse")])
        self.pending[0][2].set_result(1)
        self.pending[1][2].set_result(2)
        self.assertEqual(await asyncio.gather(a,b,c), [1,1,2])

    async def test_copies(self):
        a,b = await self.request(),await self.request()
        src = [{"items":[1]}]
        self.pending[0][2].set_result(src)
        x,y = await asyncio.gather(a,b)
        x[0]["items"].clear()
        self.assertEqual(y, [{"items":[1]}])
        src.clear()
        y.clear()
        self.assertEqual(await self.c.get("u","x",self.fetch), [{"items":[1]}])

    async def test_cancel_one(self):
        a,b = await self.request(),await self.request()
        a.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await a
        c = await self.request()
        self.assertEqual(len(self.pending),1)
        self.pending[0][2].set_result(8)
        self.assertEqual(await asyncio.gather(b,c), [8,8])

    async def test_abandoned_success(self):
        a = await self.request()
        a.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await a
        self.pending[0][2].set_result(None)
        for _ in range(8):
            await asyncio.sleep(0)
        async def unexpected(*args):
            self.fail("None not cached")
        self.assertIsNone(await self.c.get("u","x",unexpected))

    async def test_abandoned_failure(self):
        loop = asyncio.get_running_loop()
        errors = []
        loop.set_exception_handler(lambda _, ctx: errors.append(ctx["message"]))
        a = await self.request()
        a.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await a
        self.pending[0][2].set_exception(ValueError("abandoned"))
        for _ in range(8):
            await asyncio.sleep(0)
        del a
        self.pending.clear()
        gc.collect()
        b = await self.request()
        self.pending[0][2].set_result(5)
        self.assertEqual(await b,5)
        gc.collect()
        self.assertFalse(errors)

    async def test_failure_retry(self):
        a,b = await self.request(),await self.request()
        self.pending[0][2].set_exception(LookupError())
        for t in (a,b):
            with self.assertRaises(LookupError):
                await t
        c = await self.request()
        self.pending[1][2].cancel()
        with self.assertRaises(asyncio.CancelledError):
            await c
        d = await self.request()
        self.pending[2][2].set_result(9)
        self.assertEqual(await d,9)

    async def test_old_failure(self):
        a = await self.request()
        self.c.invalidate("u"," X ")
        b = await self.request()
        self.pending[0][2].set_exception(ValueError())
        with self.assertRaises(ValueError):
            await a
        c = await self.request()
        self.assertEqual(len(self.pending),2)
        self.pending[1][2].set_result("new")
        self.assertEqual(await asyncio.gather(b,c), ["new","new"])

    async def test_old_success(self):
        a = await self.request()
        self.c.invalidate("u","x")
        b = await self.request()
        self.c.invalidate("u","x")
        c = await self.request()
        for i,t in ((2,c),(0,a),(1,b)):
            self.pending[i][2].set_result(i)
            self.assertEqual(await t,i)
        self.assertEqual(await self.c.get("u","x",self.fetch),2)

    async def test_isolation(self):
        other = Cache()
        async def read(u,q):
            return [u,q]
        self.assertEqual(await self.c.get("x:y","z",read),["x:y","z"])
        self.assertEqual(await self.c.get("x","y:z",read),["x","y:z"])
        self.assertEqual(await other.get("x","Y:Z",read),["x","Y:Z"])
