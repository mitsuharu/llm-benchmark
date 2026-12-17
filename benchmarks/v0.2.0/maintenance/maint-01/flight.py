import asyncio

class Flight:
    def __init__(self):
        self.tasks = {}

    async def join(self, key, factory):
        if key not in self.tasks:
            self.tasks[key] = asyncio.create_task(factory())
        try:
            return await self.tasks[key]
        finally:
            self.tasks.pop(key, None)
