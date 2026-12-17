from planner import solve
from wire import encode

def duration(cost):
    return solve(cost)

def plan(cost,windows,permits=0):
    return encode(solve(cost))
