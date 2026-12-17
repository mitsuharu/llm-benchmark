from keys import key
from flight import Flight

class Cache:
    def __init__(self):
        self.values = {}
        self.flight = Flight()

    async def get(self, user, q, fetch):
        k = key(user, q)
        if not self.values.get(k):
            self.values[k] = await self.flight.join(k, lambda: fetch(user, q))
        return self.values[k]

    def invalidate(self, user, q):
        self.values.pop(key(user, q), None)
