from rules import advance

def solve(cost):
    t = 0
    for i in range(len(cost)):
        t = advance(t,cost[i][(i+1)%len(cost)],None,False)
        if i<len(cost)-1:
            t += 1
    return t
