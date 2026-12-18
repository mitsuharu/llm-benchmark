"""Trusted reference inputs for testing the grader, never sent to candidates."""
GOOD = {
    "maint-01": {
        "keys.py": "def key(user,q): return user,q.strip().casefold()",
        "flight.py": """
import asyncio
class Flight:
    def __init__(self):
        self.tasks = {}
        self.running = set()

    async def join(self,key,factory):
        if key not in self.tasks:
            async def produce():
                try:
                    return await factory()
                finally:
                    if self.tasks.get(key) is asyncio.current_task():
                        del self.tasks[key]
            task = asyncio.create_task(produce())
            self.running.add(task)
            def finished(t):
                self.running.discard(t)
                if not t.cancelled():
                    t.exception()
            task.add_done_callback(finished)
            self.tasks[key] = task
        return await asyncio.shield(self.tasks[key])
""",
        "cache.py": """
from flight import Flight
from keys import key
import asyncio, copy
class Cache:
    def __init__(self):
        self.flight = Flight()
        self.values = {}
    async def get(self,user,q,fetch):
        k = key(user,q)
        if k in self.values:
            return copy.deepcopy(self.values[k])
        async def load():
            data = copy.deepcopy(await fetch(user,q))
            if self.flight.tasks.get(k) is asyncio.current_task():
                self.values[k] = data
            return data
        return copy.deepcopy(await self.flight.join(k,load))
    def invalidate(self,user,q):
        k = key(user,q)
        self.flight.tasks.pop(k,None)
        self.values.pop(k,None)
"""},
    "maint-02": {
        "pricing.py": """
from fractions import Fraction
def valid(n):
    if type(n) is not int or n<0:
        raise ValueError()
    return n

def allocate(rows,discount):
    remaining = valid(discount)
    result = {}
    order = []
    total = 0
    for r in rows:
        if not isinstance(r,dict) or not isinstance(r.get('id'),str):
            raise ValueError()
        i = r['id']
        if i in result or not valid(r.get('qty')):
            raise ValueError()
        w = valid(r.get('price'))*r['qty']
        bound = min(w,valid(r.get('cap',w)))
        result[i] = 0
        if w:
            order.append((Fraction(bound,w),i,w,bound))
            total += w
    order.sort()
    for j,(_,i,w,bound) in enumerate(order):
        if bound*total > remaining*w:
            residue = []
            units = remaining
            for _,i,w,_ in order[j:]:
                result[i],rem = divmod(remaining*w,total)
                units -= result[i]
                residue.append((-rem,i))
            for _,i in sorted(residue)[:units]:
                result[i] += 1
            break
        result[i] = bound
        total -= w
        remaining -= bound
    return result
""",
        "api.py": """
import pricing
def quote(rows,discount=0):
    if not all(isinstance(r,dict) for r in rows):
        raise ValueError()
    if not any('id' in r for r in rows):
        rows = [dict(r,id=str(i)) for i,r in enumerate(rows)]
    d = pricing.allocate(rows,discount)
    return sum(r['price']*r['qty'] for r in rows)-sum(d.values())
""",
        "returns.py": """
import pricing
def refund(rows,discount,before,after):
    d = pricing.allocate(rows,discount)
    if not isinstance(before,dict) or not isinstance(after,dict) or (before.keys()|after.keys())-d.keys():
        raise ValueError()
    total = 0
    for r in rows:
        i = r['id']
        a,b = pricing.valid(before.get(i,0)),pricing.valid(after.get(i,0))
        if not a <= b <= r['qty']:
            raise ValueError()
        q,m = divmod(d[i],r['qty'])
        total += (r['price']-q)*(b-a)-min(b,m)+min(a,m)
    return total
"""},
    "maint-03": {
        "offsets.py": """
def positions(text):
    if not isinstance(text,str):
        raise ValueError()
    result = {0:0}
    n = 0
    for i,c in enumerate(text):
        if 0xd800 <= ord(c) <= 0xdfff:
            raise ValueError()
        n += 1+(ord(c)>65535)
        if text[i:i+2] != '\\r\\n':
            result[n] = i+1
    return result
def check(table,pos):
    if type(pos) is not int or pos not in table:
        raise ValueError()
    return table[pos]
def index(text,pos):
    return check(positions(text),pos)
""",
        "edits.py": """
from offsets import positions,check
def apply(text,changes):
    table = positions(text)
    ops = []
    for change in changes:
        if not isinstance(change,(tuple,list)) or len(change)!=3:
            raise ValueError()
        a,b,v = change
        positions(v)
        ops.append((check(table,a),check(table,b),v))
    cursor = 0
    parts = []
    for a,b,v in sorted(ops,key=lambda x:x[:2]):
        if a < cursor or b < a:
            raise ValueError()
        parts.extend((text[cursor:a],v))
        cursor = b
    return ''.join(parts)+text[cursor:]
""",
        "history.py": """
from edits import apply
from offsets import positions
class Document:
    def __init__(self,text):
        positions(text)
        self.text = text
        self.revision = 0
        self.past,self.future = [],[]
    def commit(self,expected,changes):
        if type(expected) is not int or expected < 0:
            raise ValueError()
        if expected != self.revision:
            raise RuntimeError()
        text = apply(self.text,changes)
        if text != self.text:
            self.past.append(self.text)
            self.future.clear()
            self.text = text
            self.revision += 1
        return self.revision
    def move(self,src,dst):
        if src:
            dst.append(self.text)
            self.text = src.pop()
            self.revision += 1
        return self.revision
    def undo(self):
        return self.move(self.past,self.future)
    def redo(self):
        return self.move(self.future,self.past)
"""}}

GOOD["maint-04"] = {
"api.py": """from planner import solve
from wire import encode

def duration(cost):
    result = solve(cost,[None]+[(0,120)]*(len(cost)-1),0)
    return result and result[0]

def plan(cost,windows,permits=0):
    return encode(solve(cost,windows,permits))
""",
"wire.py": """def encode(result):
    if result:
        t,n,r,f = result
        return dict(finish=t,count=n,route=list(r),fast=list(f))
""",
"rules.py": """def advance(t,d,window,fast):
    if d is None or (fast and d < 4):
        return None
    t += 1 if fast else d
    if window is None:
        return t
    if t <= window[1]:
        return max(t,window[0])+1
""",
"planner.py": """from rules import advance

def solve(cost,windows,permits):
    n = len(cost)-1
    no_wait = all(w[0] == 0 for w in windows[1:])
    deadlines = [min((windows[i+1][1] for i in range(n) if mask>>i & 1),default=999)
                 for mask in range(1<<n)]
    layer = {((1<<n)-1,0,0,False,0):(1,(),())}
    for step in range(1,n+2):
        nxt = {}
        for (mask,i,k,prev,t),(count,path,used) in layer.items():
            bits = mask<<1 or 1
            while bits:
                bit = bits & -bits
                bits -= bit
                j = bit.bit_length()-1
                remaining = mask ^ (bit>>1)
                if j and windows[j][0]+1 >= deadlines[remaining]:
                    continue
                for fast in (False,True):
                    if fast and (prev or k == permits):
                        continue
                    end = advance(t,cost[i][j],windows[j],fast)
                    if end is None or end >= deadlines[remaining] or (j == 0 and k+fast != permits):
                        continue
                    key = (remaining,j,k+fast,fast,end)
                    pair = path+((j,) if j else ()), used+((step,) if fast else ())
                    old = nxt.get(key)
                    if old:
                        pair = min(pair,old[1:])
                    nxt[key] = ((old[0] if old else 0)+count,*pair)
        if no_wait:
            # With no waiting, a later arrival can never regain lost time.
            earliest = {}
            for state in nxt:
                prefix = state[:-1]
                earliest[prefix] = min(earliest.get(prefix,999),state[-1])
            nxt = {key:value for key,value in nxt.items() if key[-1] == earliest[key[:-1]]}
        layer = nxt
    if layer:
        best = min(key[-1] for key in layer)
        rows = [v for key,v in layer.items() if key[-1] == best]
        return best,sum(v[0] for v in rows),*min(v[1:] for v in rows)
"""}
