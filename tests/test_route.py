"""Independent exhaustive oracle for the published route puzzle."""
from itertools import permutations
from pathlib import Path
import unittest


def solve():
    text = (Path(__file__).resolve().parents[1] /
            "benchmarks/v0.2.0/questions/logic-02.md").read_text("utf8")
    table = text.split("\n\n")[1].splitlines()
    costs = {line[0]: dict(zip(table[0].split(), map(int, line.split()[1:])))
             for line in table[1:]}
    candidates = []
    for order in permutations("ABCDEFGH"):
        path = "S" + "".join(order) + "S"
        if path.index("A") > path.index("E") or path.index("C") > path.index("G"):
            continue
        if "BF" in path or "FB" in path:
            continue
        legs = [costs[a][b] for a, b in zip(path, path[1:])]
        for i, cost in enumerate(legs):
            if cost < 4:
                continue
            times = legs.copy()
            times[i] = 1
            d, h = path.index("D"), path.index("H")
            if sum(times[:d])+d-1 <= 18 and sum(times[:h])+h-1 >= 12:
                candidates.append((sum(times)+8, path[1:-1], i+1))
    best, route, leg = min(candidates)
    return dict(time=best, count=sum(t == best for t, _, _ in candidates), route=route, leg=leg)


class Oracle(unittest.TestCase):
    def test_route(self):
        from scripts.grade_v020 import EXPECTED
        self.assertEqual(solve(), EXPECTED["logic-02"])


if __name__ == "__main__":
    print(solve())
